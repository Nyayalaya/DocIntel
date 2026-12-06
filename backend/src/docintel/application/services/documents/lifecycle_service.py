"""Document lifecycle persistence: confirm upload, re-extract, and delete."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.documents.preview_service import preview_extract_document
from docintel.application.services.documents.validation import validate_upload_file
from docintel.application.services.extraction_service import save_idp_extraction_result
from docintel.application.services.identity_service import record_audit_event
from docintel.config.settings import Settings
from docintel.domain.exceptions import NotFoundError, ValidationDomainError
from docintel.domain.value_objects.tenant_context import TenantContext
from docintel.infrastructure.database.models.documents import (
    Document,
    DocumentPage,
    ProcessingJob,
    ProcessingStageRun,
)
from docintel.infrastructure.di import get_document_storage


async def confirm_document_upload(
    db: AsyncSession,
    *,
    context: TenantContext,
    settings: Settings,
    filename: str,
    content_type: str,
    data: bytes,
    extracted_pages_json: str | None,
    idp_data_json: str | None = None,
    document_type_hint: str | None,
    external_document_id: str | None,
    correlation_id: str,
) -> Document:
    """Persist validated document file, Document, DocumentPages, ProcessingJob, and AuditEvent."""
    resolved_type = validate_upload_file(
        filename=filename,
        content_type=content_type,
        data=data,
        max_upload_mb=settings.max_upload_mb,
    )
    sha256 = hashlib.sha256(data).hexdigest()

    pages_data: list[dict[str, Any]]
    if extracted_pages_json:
        try:
            parsed = json.loads(extracted_pages_json)
            if not isinstance(parsed, list):
                raise TypeError("extracted_pages_json must be a JSON array.")
            pages_data = parsed
        except (ValueError, TypeError) as exc:
            raise ValidationDomainError(
                code="VALIDATION_FAILED",
                message="Invalid extracted_pages_json payload.",
            ) from exc
    else:
        preview = await preview_extract_document(
            filename=filename, content_type=resolved_type, data=data, settings=settings
        )
        pages_data = preview["pages"]

    tenant_uuid = uuid.UUID(context.tenant_id)
    workspace_uuid = uuid.UUID(context.workspace_id) if context.workspace_id else None
    source_app_uuid = (
        uuid.UUID(context.source_application_id) if context.source_application_id else None
    )

    ext = Path(filename).suffix.lower() or ".bin"
    storage_key = f"{tenant_uuid}/{uuid.uuid4()}{ext}"
    storage = get_document_storage(settings)
    await storage.put_object(storage_key, data, resolved_type)

    now = datetime.now(UTC)
    doc_row = Document(
        tenant_id=tenant_uuid,
        workspace_id=workspace_uuid,
        source_application_id=source_app_uuid,
        external_document_id=external_document_id,
        original_file_name=Path(filename).name[:512],
        storage_key=storage_key,
        content_type=resolved_type,
        file_size=len(data),
        sha256=sha256,
        document_type_hint=document_type_hint,
        status="processed",
        submitted_by=context.subject,
        correlation_id=correlation_id,
        created_by=context.actor_uuid,
        updated_by=context.actor_uuid,
    )
    db.add(doc_row)
    await db.flush()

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

    job = ProcessingJob(
        tenant_id=tenant_uuid,
        document_id=doc_row.id,
        status="completed",
        current_stage="confirmed",
        attempt_count=1,
        started_at_utc=now,
        completed_at_utc=now,
    )
    db.add(job)
    await db.flush()

    db.add(
        ProcessingStageRun(
            tenant_id=tenant_uuid,
            job_id=job.id,
            stage_name="preview_extract_and_confirm",
            provider_name="pymupdf+pdfplumber+opencv+rapidocr",
            status="completed",
            duration_ms=0,
            started_at_utc=now,
            completed_at_utc=now,
        )
    )

    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="document",
        resource_id=str(doc_row.id),
        action="confirmed_upload",
        correlation_id=correlation_id,
        details={"file_name": doc_row.original_file_name, "page_count": len(pages_data)},
    )

    if idp_data_json:
        try:
            candidate = json.loads(idp_data_json)
        except (ValueError, TypeError) as exc:
            raise ValidationDomainError(
                code="VALIDATION_FAILED",
                message="Invalid idp_data_json payload.",
            ) from exc
        if isinstance(candidate, dict):
            await save_idp_extraction_result(
                db,
                context=context,
                document_id=doc_row.id,
                idp_data=candidate,
                correlation_id=correlation_id,
                commit=False,
            )

    await db.commit()
    await db.refresh(doc_row)
    return doc_row


async def delete_document(
    db: AsyncSession,
    *,
    context: TenantContext,
    settings: Settings,
    document_id: uuid.UUID,
    correlation_id: str = "-",
) -> None:
    """Delete a tenant-scoped document, its cascaded DB records, and stored file."""
    tenant_uuid = uuid.UUID(context.tenant_id)
    doc = (
        await db.execute(
            select(Document).where(Document.id == document_id, Document.tenant_id == tenant_uuid)
        )
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError(code="DOCUMENT_NOT_FOUND", message="Document not found.")

    storage_key = doc.storage_key
    file_name = doc.original_file_name
    await db.delete(doc)
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="document",
        resource_id=str(document_id),
        action="deleted",
        correlation_id=correlation_id,
        details={"file_name": file_name},
    )
    await db.commit()

    storage = get_document_storage(settings)
    await storage.delete_object(storage_key)


async def re_extract_document(
    db: AsyncSession,
    *,
    context: TenantContext,
    settings: Settings,
    document_id: uuid.UUID,
    language_hint: str | None = None,
    document_type_hint: str | None = None,
    original_file_name: str | None = None,
    correlation_id: str = "-",
) -> tuple[Document, list[DocumentPage]]:
    """Re-run OCR/extraction on a stored document with updated language or metadata."""
    tenant_uuid = uuid.UUID(context.tenant_id)
    doc = (
        await db.execute(
            select(Document).where(Document.id == document_id, Document.tenant_id == tenant_uuid)
        )
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError(code="DOCUMENT_NOT_FOUND", message="Document not found.")

    storage = get_document_storage(settings)
    raw_bytes = await storage.get_object(doc.storage_key)

    extracted = await preview_extract_document(
        filename=original_file_name or doc.original_file_name,
        content_type=doc.content_type,
        data=raw_bytes,
        settings=settings,
        language_hint=language_hint,
    )

    if original_file_name and original_file_name.strip():
        doc.original_file_name = original_file_name.strip()
    if document_type_hint is not None:
        doc.document_type_hint = document_type_hint.strip() or None
    doc.updated_by = context.actor_uuid

    await db.execute(
        delete(DocumentPage).where(
            DocumentPage.document_id == doc.id,
            DocumentPage.tenant_id == tenant_uuid,
        )
    )
    await db.flush()

    new_pages: list[DocumentPage] = []
    for p in extracted.get("pages") or []:
        page_row = DocumentPage(
            tenant_id=tenant_uuid,
            document_id=doc.id,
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
        db.add(page_row)
        new_pages.append(page_row)

    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="document",
        resource_id=str(doc.id),
        action="re_extracted",
        correlation_id=correlation_id,
        details={"language_hint": language_hint, "page_count": len(new_pages)},
    )
    await db.commit()
    await db.refresh(doc)
    return doc, new_pages
