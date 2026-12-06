"""Solo-friendly in-process async background job runner backed by PostgreSQL ProcessingJob."""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select

from docintel.application.services.extraction_service import save_idp_extraction_result
from docintel.application.services.identity_service import record_audit_event
from docintel.application.services.llm_extractor import run_llm_extraction
from docintel.application.services.markdown_serializer import serialize_pages_to_markdown
from docintel.application.services.ocr_pipeline import run_dual_engine_ingestion
from docintel.config.settings import Settings
from docintel.domain.value_objects.tenant_context import TenantContext
from docintel.infrastructure.database.models.documents import (
    Document,
    DocumentPage,
    ProcessingJob,
    ProcessingStageRun,
)
from docintel.infrastructure.database.session import get_session_factory
from docintel.infrastructure.integrations.platform_adapter import get_platform_connector
from docintel.infrastructure.integrations.webhook_dispatcher import deliver_extraction_callback

logger = logging.getLogger(__name__)

# Hold strong references so asyncio tasks are not garbage-collected mid-execution
_ACTIVE_TASKS: set[asyncio.Task[None]] = set()


async def _run_job(
    *,
    document_id: uuid.UUID,
    job_id: uuid.UUID,
    context: TenantContext,
    settings: Settings,
    filename: str,
    resolved_type: str,
    data: bytes,
    language_hint: str | None,
    document_type_hint: str | None,
    schema_id: uuid.UUID | None,
    callback_url: str | None,
    platform_code: str | None,
    run_idp: bool,
    correlation_id: str,
) -> None:
    factory = get_session_factory(settings)
    tenant_uuid = uuid.UUID(context.tenant_id)
    started_at = datetime.now(UTC)

    async with factory() as db:
        doc_row = (
            await db.execute(
                select(Document).where(Document.id == document_id, Document.tenant_id == tenant_uuid)
            )
        ).scalar_one()
        job = (
            await db.execute(
                select(ProcessingJob).where(
                    ProcessingJob.id == job_id, ProcessingJob.tenant_id == tenant_uuid
                )
            )
        ).scalar_one()

        job.status = "running"
        job.current_stage = "extracting"
        await db.commit()

        pages_data: list[dict[str, Any]] = []
        structured_markdown = ""
        merged_payload: dict[str, Any] | None = None
        ocr_warnings: list[dict[str, Any]] = []
        idp_data: dict[str, Any] | None = None
        mapped_data: dict[str, Any] | None = None
        error_code: str | None = None
        error_message: str | None = None

        try:
            ingestion = await run_dual_engine_ingestion(
                filename=filename,
                resolved_type=resolved_type,
                data=data,
                settings=settings,
                language_hint=language_hint or settings.ocr_languages,
            )
            pages_data = ingestion["pages"]
            ocr_engine_label: str = ingestion["ocr_engine_label"]
            merged_payload = ingestion["merged_payload"]
            structured_markdown, ocr_warnings = serialize_pages_to_markdown(
                pages_data, min_confidence=settings.ocr_min_confidence
            )

            for p in pages_data:
                db.add(
                    DocumentPage(
                        tenant_id=tenant_uuid,
                        document_id=doc_row.id,
                        page_number=int(p.get("page_number", 1)),
                        detected_content_type=str(p.get("detected_content_type", "digital"))[:64],
                        selected_engine=str(p.get("selected_engine", "pymupdf"))[:64],
                        extraction_result={
                            "text": p.get("text", ""),
                            "tables": p.get("tables", []),
                            "layout": p.get("layout"),
                        },
                        processing_status="processed",
                    )
                )
            await db.flush()

            try:
                from docintel.application.services.extraction_service import list_document_types
                from docintel.infrastructure.di import get_document_classifier

                doc_types = await list_document_types(db, context.tenant_id)
                candidate_codes = [dt.code for dt in doc_types if dt.is_active]
                if candidate_codes:
                    cls_res = await get_document_classifier(settings).classify(
                        structured_markdown[:4000], candidate_codes
                    )
                    doc_row.detected_document_type = (
                        cls_res.get("document_type") or document_type_hint
                    )
            except Exception as cls_exc:  # noqa: BLE001
                logger.warning("Document classification skipped for %s: %s", doc_row.id, cls_exc)

            if run_idp:
                idp_data = await run_llm_extraction(
                    merged_payload=merged_payload,
                    ocr_engine=ocr_engine_label,
                    settings=settings,
                    document_type_hint=document_type_hint,
                    language_hint=language_hint or settings.ocr_languages,
                )
                await save_idp_extraction_result(
                    db,
                    context=context,
                    document_id=doc_row.id,
                    idp_data=idp_data,
                    correlation_id=correlation_id,
                    commit=False,
                )

            if schema_id is not None:
                from docintel.application.services.extraction_service import map_and_save_document

                ext_row = await map_and_save_document(
                    db,
                    context=context,
                    document_id=doc_row.id,
                    schema_id=schema_id,
                    save=True,
                    correlation_id=correlation_id,
                )
                mapped_data = ext_row["result_json"]

            try:
                from docintel.application.services.rag.indexing_service import (
                    index_document_chunks,
                )
                from docintel.application.services.tenant_policy_service import (
                    get_tenant_kb_policy,
                )

                kb_policy = await get_tenant_kb_policy(
                    db, tenant_id=tenant_uuid, settings=settings
                )
                if kb_policy["enabled"] and kb_policy["auto_index_on_ingest"]:
                    await index_document_chunks(
                        db, context=context, settings=settings, document_id=doc_row.id
                    )
            except Exception as rag_exc:  # noqa: BLE001
                logger.warning(
                    "Optional RAG indexing skipped for document %s: %s",
                    doc_row.id,
                    rag_exc,
                )

            finished_at = datetime.now(UTC)
            duration_ms = max(0, int((finished_at - started_at).total_seconds() * 1000))
            doc_row.status = "processed"
            job.status = "completed"
            job.current_stage = "completed"
            job.completed_at_utc = finished_at
            db.add(
                ProcessingStageRun(
                    tenant_id=tenant_uuid,
                    job_id=job.id,
                    stage_name="async_idp_pipeline",
                    provider_name=ocr_engine_label,
                    status="completed",
                    duration_ms=duration_ms,
                    started_at_utc=started_at,
                    completed_at_utc=finished_at,
                )
            )
        except Exception as exc:  # noqa: BLE001
            finished_at = datetime.now(UTC)
            duration_ms = max(0, int((finished_at - started_at).total_seconds() * 1000))
            error_code = str(getattr(exc, "code", "PROCESSING_FAILED"))[:64]
            error_message = str(getattr(exc, "message", None) or str(exc) or "Processing failed.")[:500]
            doc_row.status = "failed"
            job.status = "failed"
            job.current_stage = "failed"
            job.completed_at_utc = finished_at
            job.last_error_code = error_code
            job.sanitized_error_message = error_message
            db.add(
                ProcessingStageRun(
                    tenant_id=tenant_uuid,
                    job_id=job.id,
                    stage_name="async_idp_pipeline",
                    provider_name=settings.ocr_provider,
                    status="failed",
                    duration_ms=duration_ms,
                    started_at_utc=started_at,
                    completed_at_utc=finished_at,
                )
            )

        await record_audit_event(
            db,
            tenant_id=tenant_uuid,
            actor=context.subject,
            resource_type="document",
            resource_id=str(doc_row.id),
            action=f"async_process_{doc_row.status}",
            correlation_id=correlation_id,
            details={"job_id": str(job.id), "status": doc_row.status},
        )
        await db.commit()

        if callback_url:
            connector = get_platform_connector(platform_code)
            raw_result = {
                "document_id": str(doc_row.id),
                "job_id": str(job.id),
                "external_document_id": doc_row.external_document_id,
                "status": doc_row.status,
                "job_status": job.status,
                "page_count": len(pages_data),
                "duration_ms": duration_ms,
                "structured_markdown": structured_markdown,
                "ocr_warnings": ocr_warnings,
                "idp_data": idp_data,
                "mapped_data": mapped_data,
                "error_code": error_code,
                "error_message": error_message,
            }
            formatted = await connector.map_outbound_result(raw_result)
            formatted["event_type"] = (
                "document.processing.completed"
                if doc_row.status == "processed"
                else "document.processing.failed"
            )
            formatted["correlation_id"] = correlation_id
            delivery = await deliver_extraction_callback(
                callback_url=callback_url,
                payload=formatted,
                signing_secret=settings.webhook_signing_secret,
                correlation_id=correlation_id,
                timeout_seconds=settings.webhook_timeout_seconds,
                max_retries=settings.webhook_max_retries,
                allow_private_urls=settings.webhook_allow_private_urls,
            )
            await record_audit_event(
                db,
                tenant_id=tenant_uuid,
                actor=context.subject,
                resource_type="document",
                resource_id=str(doc_row.id),
                action="webhook_delivered" if delivery["delivered"] else "webhook_failed",
                correlation_id=correlation_id,
                details=delivery,
            )
            await db.commit()


def enqueue_document_processing_job(**kwargs: Any) -> None:
    """Schedule background document processing in the current event loop (solo-monolith friendly)."""
    task = asyncio.create_task(_run_job(**kwargs))
    _ACTIVE_TASKS.add(task)
    task.add_done_callback(_ACTIVE_TASKS.discard)
