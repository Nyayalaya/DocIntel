"""External system ingestion orchestration (sync and async modes + webhook callback)."""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.documents.preview_service import preview_extract_document
from docintel.application.services.documents.validation import validate_upload_file
from docintel.application.services.extraction_service import (
    map_and_save_document,
    save_idp_extraction_result,
)
from docintel.application.services.identity_service import record_audit_event
from docintel.config.settings import Settings
from docintel.domain.value_objects.tenant_context import TenantContext
from docintel.infrastructure.database.models.documents import (
    Document,
    DocumentPage,
    ProcessingJob,
    ProcessingStageRun,
)
from docintel.infrastructure.database.models.extraction import ExtractionResult
from docintel.infrastructure.integrations.webhook_dispatcher import (
    deliver_extraction_callback,
    validate_callback_url,
)
from docintel.infrastructure.storage.registry import resolve_tenant_storage


async def process_and_ingest_document(
    db: AsyncSession,
    *,
    context: TenantContext,
    settings: Settings,
    filename: str,
    content_type: str,
    data: bytes,
    language_hint: str | None = None,
    document_type_hint: str | None = None,
    external_document_id: str | None = None,
    schema_id: uuid.UUID | None = None,
    callback_url: str | None = None,
    platform_code: str | None = None,
    run_idp: bool = True,
    async_mode: bool = False,
    correlation_id: str,
) -> dict[str, Any]:
    """Store an uploaded document, run IDP pipeline (sync or async), optionally deliver callback."""
    resolved_type = validate_upload_file(
        filename=filename,
        content_type=content_type,
        data=data,
        max_upload_mb=settings.max_upload_mb,
    )
    validated_callback = (
        validate_callback_url(
            callback_url, allow_private_urls=settings.webhook_allow_private_urls
        )
        if callback_url and callback_url.strip()
        else None
    )
    sha256 = hashlib.sha256(data).hexdigest()
    tenant_uuid = uuid.UUID(context.tenant_id)
    workspace_uuid = uuid.UUID(context.workspace_id) if context.workspace_id else None
    source_app_uuid = (
        uuid.UUID(context.source_application_id) if context.source_application_id else None
    )

    # Zero-AI SHA-256 deduplication: if this exact document was already processed, return saved JSON
    existing_doc = (
        await db.execute(
            select(Document)
            .where(
                Document.tenant_id == tenant_uuid,
                Document.sha256 == sha256,
                Document.status == "processed",
            )
            .order_by(Document.created_at.desc())
        )
    ).scalars().first()
    if existing_doc is not None:
        existing_ext = (
            await db.execute(
                select(ExtractionResult)
                .where(
                    ExtractionResult.document_id == existing_doc.id,
                    ExtractionResult.tenant_id == tenant_uuid,
                )
                .order_by(ExtractionResult.version.desc())
            )
        ).scalars().first()
        existing_job = (
            await db.execute(
                select(ProcessingJob)
                .where(
                    ProcessingJob.document_id == existing_doc.id,
                    ProcessingJob.tenant_id == tenant_uuid,
                )
                .order_by(ProcessingJob.started_at_utc.desc())
            )
        ).scalars().first()
        return {
            "document_id": str(existing_doc.id),
            "job_id": str(existing_job.id) if existing_job else None,
            "external_document_id": existing_doc.external_document_id or external_document_id,
            "status": existing_doc.status,
            "job_status": existing_job.status if existing_job else "completed",
            "deduplicated": True,
            "data_exposed_status": existing_doc.data_exposed_status,
            "idp_data": existing_ext.result_json if existing_ext else None,
            "mapped_data": existing_ext.result_json if (existing_ext and schema_id) else None,
        }

    ext = Path(filename).suffix.lower() or ".bin"
    storage_key = f"{tenant_uuid}/{uuid.uuid4()}{ext}"
    storage, storage_provider, storage_profile_id = await resolve_tenant_storage(
        db, tenant_id=tenant_uuid, settings=settings
    )
    stored_key = await storage.put_object(storage_key, data, resolved_type)

    started_at = datetime.now(UTC)
    doc_row = Document(
        tenant_id=tenant_uuid,
        workspace_id=workspace_uuid,
        source_application_id=source_app_uuid,
        external_document_id=external_document_id,
        original_file_name=Path(filename).name[:512],
        storage_provider=storage_provider,
        storage_profile_id=storage_profile_id,
        storage_key=stored_key,
        content_type=resolved_type,
        file_size=len(data),
        sha256=sha256,
        document_type_hint=document_type_hint,
        status="processing",
        submitted_by=context.subject,
        correlation_id=correlation_id,
        created_by=context.actor_uuid,
        updated_by=context.actor_uuid,
    )
    db.add(doc_row)
    await db.flush()

    job = ProcessingJob(
        tenant_id=tenant_uuid,
        document_id=doc_row.id,
        status="queued" if async_mode else "running",
        current_stage="queued" if async_mode else "extracting",
        attempt_count=1,
        started_at_utc=started_at,
    )
    db.add(job)
    await db.flush()

    if async_mode:
        doc_row.status = "queued"
        await record_audit_event(
            db,
            tenant_id=tenant_uuid,
            actor=context.subject,
            resource_type="document",
            resource_id=str(doc_row.id),
            action="queued_async_processing",
            correlation_id=correlation_id,
            details={"file_name": doc_row.original_file_name, "job_id": str(job.id)},
        )
        await db.commit()
        from docintel.infrastructure.workers.job_runner import enqueue_document_processing_job

        enqueue_document_processing_job(
            document_id=doc_row.id,
            job_id=job.id,
            context=context,
            settings=settings,
            filename=filename,
            resolved_type=resolved_type,
            data=data,
            language_hint=language_hint,
            document_type_hint=document_type_hint,
            schema_id=schema_id,
            callback_url=validated_callback,
            platform_code=platform_code,
            run_idp=run_idp,
            correlation_id=correlation_id,
        )
        return {
            "document_id": doc_row.id,
            "job_id": job.id,
            "external_document_id": doc_row.external_document_id,
            "status": doc_row.status,
            "job_status": job.status,
            "duration_ms": 0,
            "page_count": 0,
            "combined_text": "",
            "structured_markdown": "",
            "merged_payload": None,
            "ocr_warnings": [],
            "pages": [],
            "idp_data": None,
            "mapped_data": None,
            "callback_delivery": None,
            "error_code": None,
            "error_message": None,
        }

    pages_data: list[dict[str, Any]] = []
    combined_text = ""
    structured_markdown = ""
    merged_payload: dict[str, Any] | None = None
    ocr_warnings: list[dict[str, Any]] = []
    idp_data: dict[str, Any] | None = None
    mapped_data: dict[str, Any] | None = None
    callback_delivery: dict[str, Any] | None = None
    error_code: str | None = None
    error_message: str | None = None

    try:
        preview = await preview_extract_document(
            filename=filename,
            content_type=resolved_type,
            data=data,
            settings=settings,
            language_hint=language_hint,
            document_type_hint=document_type_hint,
            run_idp=run_idp,
        )
        pages_data = preview["pages"]
        combined_text = preview["combined_text"]
        structured_markdown = preview["structured_markdown"]
        merged_payload = preview["merged_payload"]
        ocr_warnings = preview["ocr_warnings"]
        idp_data = preview["idp_data"]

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

        if idp_data is not None:
            await save_idp_extraction_result(
                db,
                context=context,
                document_id=doc_row.id,
                idp_data=idp_data,
                correlation_id=correlation_id,
                commit=False,
            )

        if schema_id is not None:
            ext_row = await map_and_save_document(
                db,
                context=context,
                document_id=doc_row.id,
                schema_id=schema_id,
                save=True,
                correlation_id=correlation_id,
            )
            mapped_data = ext_row["result_json"]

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
                stage_name="portal_upload_and_process",
                provider_name=settings.ocr_provider,
                status="completed",
                duration_ms=duration_ms,
                started_at_utc=started_at,
                completed_at_utc=finished_at,
            )
        )
    except Exception as exc:
        finished_at = datetime.now(UTC)
        duration_ms = max(0, int((finished_at - started_at).total_seconds() * 1000))
        error_code = getattr(exc, "code", "PROCESSING_FAILED")
        error_message = str(getattr(exc, "message", None) or str(exc) or "Processing failed.")[:500]
        doc_row.status = "failed"
        job.status = "failed"
        job.current_stage = "failed"
        job.completed_at_utc = finished_at
        job.last_error_code = str(error_code)[:64]
        job.sanitized_error_message = error_message
        db.add(
            ProcessingStageRun(
                tenant_id=tenant_uuid,
                job_id=job.id,
                stage_name="portal_upload_and_process",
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
        action=f"portal_process_{doc_row.status}",
        correlation_id=correlation_id,
        details={"file_name": doc_row.original_file_name, "job_id": str(job.id)},
    )
    await db.commit()

    if validated_callback:
        callback_payload = {
            "event_type": "document.processing.completed" if doc_row.status == "processed" else "document.processing.failed",
            "document_id": str(doc_row.id),
            "job_id": str(job.id),
            "external_document_id": doc_row.external_document_id,
            "correlation_id": correlation_id,
            "status": doc_row.status,
            "page_count": len(pages_data),
            "structured_markdown": structured_markdown,
            "idp_data": idp_data,
            "mapped_data": mapped_data,
            "error_code": error_code,
            "error_message": error_message,
        }
        callback_delivery = await deliver_extraction_callback(
            callback_url=validated_callback,
            payload=callback_payload,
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
            action="webhook_delivered" if callback_delivery["delivered"] else "webhook_failed",
            correlation_id=correlation_id,
            details=callback_delivery,
        )
        await db.commit()

    return {
        "document_id": doc_row.id,
        "job_id": job.id,
        "external_document_id": doc_row.external_document_id,
        "status": doc_row.status,
        "job_status": job.status,
        "duration_ms": duration_ms,
        "page_count": len(pages_data),
        "combined_text": combined_text,
        "structured_markdown": structured_markdown,
        "merged_payload": merged_payload,
        "ocr_warnings": ocr_warnings,
        "pages": pages_data,
        "idp_data": idp_data,
        "mapped_data": mapped_data,
        "callback_delivery": callback_delivery,
        "error_code": error_code,
        "error_message": error_message,
    }
