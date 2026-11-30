"""Tenant-scoped document preview-extract, confirm, and retrieval endpoints."""

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.api.schemas import ApiResponse, ok
from docintel.api.v1.identity_schemas import PaginatedResponse
from docintel.core.config import Settings, get_settings
from docintel.core.exceptions import NotFoundError
from docintel.core.security import TenantContext, require_permissions
from docintel.infrastructure.database.models.documents import Document, DocumentPage
from docintel.infrastructure.database.session import get_db_session
from docintel.infrastructure.providers import LocalDocumentStorage
from docintel.modules.documents.service import (
    confirm_document_upload,
    delete_document,
    preview_extract_document,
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


@router.get("", response_model=ApiResponse[PaginatedResponse[DocumentOut]])
async def list_documents(
    request: Request,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    context: TenantContext = Depends(require_permissions("document.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[PaginatedResponse[DocumentOut]]:
    """List tenant-scoped documents."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    stmt = select(Document).where(Document.tenant_id == tenant_uuid)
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
