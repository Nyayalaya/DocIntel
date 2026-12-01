"""Tenant-scoped document preview-extract, confirm, and retrieval endpoints."""

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.api.schemas import ApiResponse, ok
from docintel.api.v1.identity_schemas import PaginatedResponse
from docintel.core.config import Settings, get_settings
from docintel.core.exceptions import NotFoundError
from docintel.core.security import TenantContext, require_permissions
from docintel.infrastructure.database.models.documents import (
    Document,
    DocumentPage,
    ProcessingJob,
)
from docintel.infrastructure.database.models.extraction import ExtractionResult
from docintel.infrastructure.database.session import get_db_session
from docintel.infrastructure.providers import LocalDocumentStorage
from docintel.modules.documents.service import (
    confirm_document_upload,
    delete_document,
    preview_extract_document,
    process_and_ingest_document,
    re_extract_document,
)

router = APIRouter(prefix="/documents", tags=["Documents"])


class PreviewPageOut(BaseModel):
    page_number: int
    detected_content_type: str
    selected_engine: str
    text: str
    tables: list[dict[str, Any]]
    layout: dict[str, Any] | None = None
    width: float | None = None
    height: float | None = None


class DocumentPreviewExtractOut(BaseModel):
    original_file_name: str
    content_type: str
    file_size: int
    sha256: str
    page_count: int
    pages: list[PreviewPageOut]
    combined_text: str


class DocumentOut(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    workspace_id: uuid.UUID | None = None
    original_file_name: str
    content_type: str
    file_size: int
    sha256: str
    document_type_hint: str | None = None
    status: str
    submitted_by: str
    created_at: datetime
    updated_at: datetime
    created_by: uuid.UUID | None = None
    updated_by: uuid.UUID | None = None


class DocumentDetailOut(DocumentOut):
    pages: list[dict[str, Any]]


class DocumentTypeCountOut(BaseModel):
    document_type: str
    count: int
    pct: int


class DocumentSummaryOut(BaseModel):
    total_documents: int
    processed_documents: int
    processing_in_progress: int
    pending_review: int
    failed_processing: int
    avg_processing_seconds: float | None = None
    type_breakdown: list[DocumentTypeCountOut]
    recent_documents: list[DocumentOut]


class DocumentProcessOut(BaseModel):
    document_id: uuid.UUID
    job_id: uuid.UUID
    external_document_id: str | None = None
    status: str
    job_status: str
    duration_ms: int
    page_count: int
    combined_text: str
    pages: list[dict[str, Any]]
    mapped_data: dict[str, Any] | None = None
    error_code: str | None = None
    error_message: str | None = None


def _to_doc_out(doc: Document) -> DocumentOut:
    return DocumentOut(
        id=doc.id,
        tenant_id=doc.tenant_id,
        workspace_id=doc.workspace_id,
        original_file_name=doc.original_file_name,
        content_type=doc.content_type,
        file_size=doc.file_size,
        sha256=doc.sha256,
        document_type_hint=doc.document_type_hint,
        status=doc.status,
        submitted_by=doc.submitted_by,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
        created_by=doc.created_by,
        updated_by=doc.updated_by,
    )


@router.post("/preview-extract", response_model=ApiResponse[DocumentPreviewExtractOut])
async def preview_extract(
    request: Request,
    file: UploadFile = File(...),
    language_hint: str | None = Form(default=None),
    _context: TenantContext = Depends(require_permissions("document.upload")),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[DocumentPreviewExtractOut]:
    """Extract text, tables, and layout for preview before persisting to database."""
    trace_id = getattr(request.state, "correlation_id", "-")
    data = await file.read()
    result = await preview_extract_document(
        filename=file.filename or "upload.pdf",
        content_type=file.content_type or "application/octet-stream",
        data=data,
        settings=settings,
        language_hint=language_hint,
    )
    return ok(DocumentPreviewExtractOut(**result), trace_id)


@router.post("/confirm", response_model=ApiResponse[DocumentOut], status_code=201)
async def confirm_upload(
    request: Request,
    file: UploadFile = File(...),
    extracted_pages_json: str | None = Form(default=None),
    document_type_hint: str | None = Form(default=None),
    external_document_id: str | None = Form(default=None),
    context: TenantContext = Depends(require_permissions("document.upload")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[DocumentOut]:
    """Confirm reviewed extraction and persist Document, DocumentPages, and ProcessingJob."""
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
        document_type_hint=document_type_hint,
        external_document_id=external_document_id,
        correlation_id=trace_id,
    )
    return ok(_to_doc_out(doc), trace_id)


@router.post("/process", response_model=ApiResponse[DocumentProcessOut], status_code=201)
async def process_portal_document(
    request: Request,
    file: UploadFile = File(...),
    document_type_hint: str | None = Form(default=None),
    language_hint: str | None = Form(default=None),
    external_document_id: str | None = Form(default=None),
    schema_id: uuid.UUID | None = Form(default=None),
    context: TenantContext = Depends(require_permissions("document.upload")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[DocumentProcessOut]:
    """Upload a document from an external portal, run ProcessingJob, and return processed/failed + extracted data."""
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
        correlation_id=trace_id,
    )
    return ok(DocumentProcessOut(**result), trace_id)


@router.get("", response_model=ApiResponse[PaginatedResponse[DocumentOut]])
async def list_documents(
    request: Request,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    q: str | None = Query(default=None, description="Search file name, type hint, or extracted page text"),
    context: TenantContext = Depends(require_permissions("document.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[PaginatedResponse[DocumentOut]]:
    """List tenant-scoped documents, optionally querying over metadata and extracted text."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    stmt = select(Document).where(Document.tenant_id == tenant_uuid)
    search_term = (q or "").strip()
    if search_term:
        pattern = f"%{search_term}%"
        page_text_match = exists(
            select(1).where(
                DocumentPage.document_id == Document.id,
                DocumentPage.tenant_id == tenant_uuid,
                DocumentPage.extraction_result["text"].astext.ilike(pattern),
            )
        )
        stmt = stmt.where(
            or_(
                Document.original_file_name.ilike(pattern),
                Document.document_type_hint.ilike(pattern),
                Document.detected_document_type.ilike(pattern),
                page_text_match,
            )
        )
    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    rows = (
        await db.execute(
            stmt.order_by(Document.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return ok(
        PaginatedResponse(
            items=[_to_doc_out(d) for d in rows],
            total=total,
            page=page,
            page_size=page_size,
        ),
        trace_id,
    )


@router.get("/summary", response_model=ApiResponse[DocumentSummaryOut])
async def get_documents_summary(
    request: Request,
    date_range: Literal["7d", "30d", "90d", "all"] = Query(default="30d"),
    context: TenantContext = Depends(require_permissions("document.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[DocumentSummaryOut]:
    """Return live tenant-scoped document metrics and recent documents for the dashboard."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    filters = [Document.tenant_id == tenant_uuid]
    if date_range != "all":
        days = {"7d": 7, "30d": 30, "90d": 90}[date_range]
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        filters.append(Document.created_at >= cutoff)

    docs_in_scope = select(Document).where(*filters).subquery()

    total_documents = (
        await db.execute(select(func.count()).select_from(docs_in_scope))
    ).scalar_one()

    status_rows = (
        await db.execute(
            select(docs_in_scope.c.status, func.count())
            .group_by(docs_in_scope.c.status)
        )
    ).all()
    status_counts = {str(status).lower(): int(cnt) for status, cnt in status_rows}

    processed_documents = sum(
        status_counts.get(s, 0) for s in ("processed", "completed", "approved")
    )
    processing_in_progress = sum(
        status_counts.get(s, 0) for s in ("uploaded", "queued", "processing")
    )
    failed_processing = status_counts.get("failed", 0)

    pending_extractions = (
        await db.execute(
            select(func.count(func.distinct(ExtractionResult.document_id)))
            .join(docs_in_scope, ExtractionResult.document_id == docs_in_scope.c.id)
            .where(
                ExtractionResult.tenant_id == tenant_uuid,
                ExtractionResult.review_status == "pending",
            )
        )
    ).scalar_one()
    pending_review = int(pending_extractions) + sum(
        status_counts.get(s, 0) for s in ("review_required", "pending_review")
    )

    avg_seconds_raw = (
        await db.execute(
            select(
                func.avg(
                    func.extract(
                        "epoch",
                        ProcessingJob.completed_at_utc - ProcessingJob.started_at_utc,
                    )
                )
            )
            .join(docs_in_scope, ProcessingJob.document_id == docs_in_scope.c.id)
            .where(
                ProcessingJob.tenant_id == tenant_uuid,
                ProcessingJob.started_at_utc.is_not(None),
                ProcessingJob.completed_at_utc.is_not(None),
            )
        )
    ).scalar_one_or_none()
    avg_processing_seconds = (
        round(float(avg_seconds_raw), 2) if avg_seconds_raw is not None else None
    )

    type_expr = func.coalesce(
        docs_in_scope.c.detected_document_type,
        docs_in_scope.c.document_type_hint,
        "Unclassified",
    )
    type_rows = (
        await db.execute(
            select(type_expr.label("doc_type"), func.count().label("cnt"))
            .group_by(type_expr)
            .order_by(func.count().desc())
            .limit(8)
        )
    ).all()
    type_breakdown = [
        DocumentTypeCountOut(
            document_type=str(doc_type),
            count=int(cnt),
            pct=round(int(cnt) * 100 / total_documents) if total_documents else 0,
        )
        for doc_type, cnt in type_rows
    ]

    recent_rows = (
        await db.execute(
            select(Document)
            .where(*filters)
            .order_by(Document.created_at.desc())
            .limit(5)
        )
    ).scalars().all()

    return ok(
        DocumentSummaryOut(
            total_documents=int(total_documents),
            processed_documents=int(processed_documents),
            processing_in_progress=int(processing_in_progress),
            pending_review=int(pending_review),
            failed_processing=int(failed_processing),
            avg_processing_seconds=avg_processing_seconds,
            type_breakdown=type_breakdown,
            recent_documents=[_to_doc_out(d) for d in recent_rows],
        ),
        trace_id,
    )


@router.get("/{document_id}", response_model=ApiResponse[DocumentDetailOut])
async def get_document(
    request: Request,
    document_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("document.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[DocumentDetailOut]:
    """Get a single tenant-scoped document and its extracted pages."""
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

    return ok(
        DocumentDetailOut(
            **_to_doc_out(doc).model_dump(),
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


@router.get("/{document_id}/raw-export")
async def raw_export_document(
    document_id: uuid.UUID,
    pretty: bool = Query(default=True),
    context: TenantContext = Depends(require_permissions("document.read")),
    db: AsyncSession = Depends(get_db_session),
) -> Response:
    """Expose raw extracted text, tables, and page metadata as JSON without schema mapping."""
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

    page_items = [
        {
            "page_number": p.page_number,
            "detected_content_type": p.detected_content_type,
            "selected_engine": p.selected_engine,
            "text": (p.extraction_result or {}).get("text", ""),
            "tables": (p.extraction_result or {}).get("tables", []),
        }
        for p in pages
    ]
    combined_text = "\n\n".join(
        item["text"] for item in page_items if isinstance(item["text"], str) and item["text"].strip()
    )
    payload = {
        "document_id": str(doc.id),
        "original_file_name": doc.original_file_name,
        "content_type": doc.content_type,
        "document_type_hint": doc.document_type_hint,
        "status": doc.status,
        "page_count": len(page_items),
        "combined_text": combined_text,
        "pages": page_items,
    }
    body = json.dumps(payload, indent=2 if pretty else None, ensure_ascii=False)
    return Response(content=body, media_type="application/json")


@router.get("/{document_id}/content")
async def get_document_content(
    document_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("document.read")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Stream original document bytes for authorized tenant viewing."""
    tenant_uuid = uuid.UUID(context.tenant_id)
    doc = (
        await db.execute(
            select(Document).where(Document.id == document_id, Document.tenant_id == tenant_uuid)
        )
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError(code="DOCUMENT_NOT_FOUND", message="Document not found.")

    storage = LocalDocumentStorage(settings.document_storage_path)
    content = await storage.get_object(doc.storage_key)
    return Response(content=content, media_type=doc.content_type)


class ReExtractDocumentRequest(BaseModel):
    language_hint: str | None = None
    document_type_hint: str | None = None
    original_file_name: str | None = None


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
            **_to_doc_out(doc).model_dump(),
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
