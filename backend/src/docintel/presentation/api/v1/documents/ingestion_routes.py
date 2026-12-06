"""Document ingestion, processing, job polling, re-extraction, delivery, and deletion routes."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.document_service import (
    confirm_document_upload,
    delete_document,
    preview_extract_document,
    process_and_ingest_document,
    re_extract_document,
)
from docintel.application.services.markdown_serializer import serialize_pages_to_markdown
from docintel.config.security import TenantContext, require_permissions
from docintel.config.settings import Settings, get_settings
from docintel.domain.exceptions import NotFoundError
from docintel.infrastructure.database.models.documents import (
    Document,
    DocumentPage,
    ProcessingJob,
)
from docintel.infrastructure.database.models.extraction import ExtractionResult
from docintel.infrastructure.database.session import get_db_session
from docintel.infrastructure.integrations.webhook_dispatcher import deliver_extraction_callback
from docintel.presentation.api.schemas import ApiResponse, ok
from docintel.presentation.api.v1.documents.schemas import (
    DeliverCallbackRequest,
    DocumentDetailOut,
    DocumentOut,
    DocumentPreviewExtractOut,
    DocumentProcessOut,
    ReExtractDocumentRequest,
    to_doc_out,
)

router = APIRouter()


@router.post("/preview-extract", response_model=ApiResponse[DocumentPreviewExtractOut])
async def preview_extract(
    request: Request,
    file: UploadFile = File(...),
    language_hint: str | None = Form(default=None),
    document_type_hint: str | None = Form(default=None),
    run_idp: bool = Form(default=False),
    _context: TenantContext = Depends(require_permissions("document.upload")),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[DocumentPreviewExtractOut]:
    """Extract text, tables, layout, Markdown, and optional IDP JSON for preview before persisting."""
    trace_id = getattr(request.state, "correlation_id", "-")
    data = await file.read()
    result = await preview_extract_document(
        filename=file.filename or "upload.pdf",
        content_type=file.content_type or "application/octet-stream",
        data=data,
        settings=settings,
        language_hint=language_hint,
        document_type_hint=document_type_hint,
        run_idp=run_idp,
    )
    return ok(DocumentPreviewExtractOut(**result), trace_id)


@router.post("/confirm", response_model=ApiResponse[DocumentOut], status_code=201)
async def confirm_upload(
    request: Request,
    file: UploadFile = File(...),
    extracted_pages_json: str | None = Form(default=None),
    idp_data_json: str | None = Form(default=None),
    document_type_hint: str | None = Form(default=None),
    external_document_id: str | None = Form(default=None),
    context: TenantContext = Depends(require_permissions("document.upload")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[DocumentOut]:
    """Confirm reviewed extraction and persist Document, DocumentPages, IDP JSON, and ProcessingJob."""
    trace_id = getattr(request.state, "correlation_id", "-")
    data = await file.read()
    doc = await confirm_document_upload(
        db,
        context=context,
        settings=settings,
        filename=file.filename or "upload.pdf",
        content_type=file.content_type or "application/octet-stream",
        data=data,
        extracted_pages_json=extracted_pages_json,
        idp_data_json=idp_data_json,
        document_type_hint=document_type_hint,
        external_document_id=external_document_id,
        correlation_id=trace_id,
    )
    return ok(to_doc_out(doc), trace_id)


@router.post("/process", response_model=ApiResponse[DocumentProcessOut], status_code=201)
async def process_portal_document(
    request: Request,
    file: UploadFile = File(...),
    document_type_hint: str | None = Form(default=None),
    language_hint: str | None = Form(default=None),
    external_document_id: str | None = Form(default=None),
    schema_id: uuid.UUID | None = Form(default=None),
    callback_url: str | None = Form(default=None),
    run_idp: bool = Form(default=True),
    async_mode: bool = Form(default=False),
    context: TenantContext = Depends(require_permissions("document.upload")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[DocumentProcessOut]:
    """Upload a document from an external system, run IDP extraction, and return data."""
    trace_id = getattr(request.state, "correlation_id", "-")
    data = await file.read()
    result = await process_and_ingest_document(
        db,
        context=context,
        settings=settings,
        filename=file.filename or "upload.pdf",
        content_type=file.content_type or "application/octet-stream",
        data=data,
        language_hint=language_hint,
        document_type_hint=document_type_hint,
        external_document_id=external_document_id,
        schema_id=schema_id,
        callback_url=callback_url,
        run_idp=run_idp,
        async_mode=async_mode,
        correlation_id=trace_id,
    )
    return ok(DocumentProcessOut(**result), trace_id)


@router.get("/jobs/{job_id}", response_model=ApiResponse[dict[str, Any]])
async def get_processing_job_status(
    request: Request,
    job_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("document.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict[str, Any]]:
    """Poll status for a background/async document processing job."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    job = (
        await db.execute(
            select(ProcessingJob).where(
                ProcessingJob.id == job_id,
                ProcessingJob.tenant_id == tenant_uuid,
            )
        )
    ).scalar_one_or_none()
    if job is None:
        raise NotFoundError(code="JOB_NOT_FOUND", message="Processing job not found.")
    return ok(
        {
            "job_id": str(job.id),
            "document_id": str(job.document_id),
            "status": job.status,
            "current_stage": job.current_stage,
            "attempt_count": job.attempt_count,
            "started_at": job.started_at_utc.isoformat() if job.started_at_utc else None,
            "completed_at": job.completed_at_utc.isoformat() if job.completed_at_utc else None,
            "error_code": job.last_error_code,
            "error_message": job.sanitized_error_message,
        },
        trace_id,
    )


@router.post("/{document_id}/deliver", response_model=ApiResponse[dict[str, Any]])
async def deliver_document_to_callback(
    request: Request,
    document_id: uuid.UUID,
    body: DeliverCallbackRequest,
    context: TenantContext = Depends(require_permissions("document.read")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, Any]]:
    """Push a stored document's extracted pages and latest extraction JSON to a callback URL."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    doc = (
        await db.execute(
            select(Document).where(Document.id == document_id, Document.tenant_id == tenant_uuid)
        )
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError(code="DOCUMENT_NOT_FOUND", message="Document not found.")

    pages = (
        await db.execute(
            select(DocumentPage)
            .where(DocumentPage.document_id == doc.id, DocumentPage.tenant_id == tenant_uuid)
            .order_by(DocumentPage.page_number.asc())
        )
    ).scalars().all()
    pages_payload = [
        {
            "page_number": p.page_number,
            "detected_content_type": p.detected_content_type,
            "selected_engine": p.selected_engine,
            "text": (p.extraction_result or {}).get("text", ""),
            "tables": (p.extraction_result or {}).get("tables", []),
        }
        for p in pages
    ]
    structured_markdown, ocr_warnings = serialize_pages_to_markdown(
        pages_payload, min_confidence=settings.ocr_min_confidence
    )
    latest_ext = (
        await db.execute(
            select(ExtractionResult)
            .where(
                ExtractionResult.document_id == doc.id,
                ExtractionResult.tenant_id == tenant_uuid,
            )
            .order_by(ExtractionResult.version.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    payload = {
        "event_type": "document.processing.completed",
        "document_id": str(doc.id),
        "external_document_id": doc.external_document_id,
        "correlation_id": trace_id,
        "status": doc.status,
        "page_count": len(pages_payload),
        "structured_markdown": structured_markdown,
        "ocr_warnings": ocr_warnings,
        "extracted_data": latest_ext.result_json if latest_ext else None,
    }
    delivery = await deliver_extraction_callback(
        callback_url=body.callback_url,
        payload=payload,
        signing_secret=settings.webhook_signing_secret,
        correlation_id=trace_id,
        timeout_seconds=settings.webhook_timeout_seconds,
        max_retries=settings.webhook_max_retries,
        allow_private_urls=settings.webhook_allow_private_urls,
    )
    return ok(delivery, trace_id)


@router.post("/{document_id}/re-extract", response_model=ApiResponse[DocumentDetailOut])
async def re_extract_document_endpoint(
    request: Request,
    document_id: uuid.UUID,
    payload: ReExtractDocumentRequest,
    context: TenantContext = Depends(require_permissions("document.upload")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[DocumentDetailOut]:
    """Re-run OCR/extraction on a stored document with updated language or metadata."""
    trace_id = getattr(request.state, "correlation_id", "-")
    doc, pages = await re_extract_document(
        db,
        context=context,
        settings=settings,
        document_id=document_id,
        language_hint=payload.language_hint,
        document_type_hint=payload.document_type_hint,
        original_file_name=payload.original_file_name,
        correlation_id=trace_id,
    )
    return ok(
        DocumentDetailOut(
            **to_doc_out(doc).model_dump(),
            pages=[
                {
                    "page_number": p.page_number,
                    "detected_content_type": p.detected_content_type,
                    "selected_engine": p.selected_engine,
                    "extraction_result": p.extraction_result,
                }
                for p in pages
            ],
        ),
        trace_id,
    )


@router.delete("/{document_id}", response_model=ApiResponse[dict[str, str]])
async def delete_document_endpoint(
    request: Request,
    document_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("document.upload")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, str]]:
    """Delete a tenant-scoped document and its stored file."""
    trace_id = getattr(request.state, "correlation_id", "-")
    await delete_document(
        db,
        context=context,
        settings=settings,
        document_id=document_id,
        correlation_id=trace_id,
    )
    return ok({"deleted_id": str(document_id)}, trace_id)
