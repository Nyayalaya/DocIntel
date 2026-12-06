"""Pydantic request/response schemas and mappers for Document endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from docintel.infrastructure.database.models.documents import Document


class PreviewPageOut(BaseModel):
    page_number: int
    detected_content_type: str
    selected_engine: str
    text: str
    blocks: list[dict[str, Any]] = []
    tables: list[dict[str, Any]]
    layout: dict[str, Any] | None = None
    low_confidence_spans: list[dict[str, Any]] = []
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
    structured_markdown: str = ""
    merged_payload: dict[str, Any] | None = None
    ocr_engine: str = ""
    ocr_warnings: list[dict[str, Any]] = []
    idp_data: dict[str, Any] | None = None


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
    structured_markdown: str = ""
    merged_payload: dict[str, Any] | None = None
    ocr_warnings: list[dict[str, Any]] = []
    pages: list[dict[str, Any]]
    idp_data: dict[str, Any] | None = None
    mapped_data: dict[str, Any] | None = None
    callback_delivery: dict[str, Any] | None = None
    error_code: str | None = None
    error_message: str | None = None


class DeliverCallbackRequest(BaseModel):
    callback_url: str


class ReExtractDocumentRequest(BaseModel):
    language_hint: str | None = None
    document_type_hint: str | None = None
    original_file_name: str | None = None


def to_doc_out(doc: Document) -> DocumentOut:
    """Convert Document ORM model to DocumentOut DTO."""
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
