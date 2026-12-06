"""Document listing, summary, retrieval, content streaming, and IDP JSON export routes."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.extraction_service import (
    get_document_extraction,
    save_idp_extraction_result,
)
from docintel.application.services.llm_extractor import run_llm_extraction
from docintel.application.services.merger import merge_docling_and_paddle_output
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
from docintel.infrastructure.storage.registry import resolve_tenant_storage
from docintel.presentation.api.schemas import ApiResponse, ok
from docintel.presentation.api.v1.documents.schemas import (
    DocumentDetailOut,
    DocumentOut,
    DocumentSummaryOut,
    DocumentTypeCountOut,
    to_doc_out,
)
from docintel.presentation.api.v1.identity_schemas import PaginatedResponse

router = APIRouter()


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
            items=[to_doc_out(d) for d in rows],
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
        cutoff = datetime.now(UTC) - timedelta(days=days)
        filters.append(Document.created_at >= cutoff)

    docs_in_scope = select(Document).where(*filters).subquery()

    total_documents = (
        await db.execute(select(func.count()).select_from(docs_in_scope))
    ).scalar_one()

    status_rows = (
        await db.execute(
            select(docs_in_scope.c.status, func.count()).group_by(docs_in_scope.c.status)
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
            select(Document).where(*filters).order_by(Document.created_at.desc()).limit(5)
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
            recent_documents=[to_doc_out(d) for d in recent_rows],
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


@router.get("/{document_id}/idp-json")
async def get_document_idp_json(
    document_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("document.read")),
    db: AsyncSession = Depends(get_db_session),
) -> Response:
    """Return the persisted Enterprise IDP JSON stored for this document (never calls LLM on GET)."""
    row = await get_document_extraction(db, context=context, document_id=document_id)
    return Response(
        content=json.dumps(
            {
                "document_id": str(document_id),
                "schema_version": row.schema_version,
                "validation_status": row.validation_status,
                "review_status": row.review_status,
                "version": row.version,
                "updated_at": row.updated_at.isoformat(),
                "idp_json": row.result_json,
            },
            indent=2,
            ensure_ascii=False,
        ),
        media_type="application/json",
    )


@router.post("/{document_id}/idp-extract")
async def generate_document_idp_json(
    request: Request,
    document_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("document.upload")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Explicitly run LLM extraction on a stored document's pages, save to DB, and return IDP JSON."""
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
    merged = merge_docling_and_paddle_output(
        pages=pages_payload,
        min_confidence=settings.ocr_min_confidence,
    )
    engines_used = ", ".join(
        dict.fromkeys(p.selected_engine for p in pages if p.selected_engine)
    )
    idp_data = await run_llm_extraction(
        merged_payload=merged,
        ocr_engine=engines_used or "Docling-Native",
        settings=settings,
        document_type_hint=doc.document_type_hint,
    )
    row = await save_idp_extraction_result(
        db,
        context=context,
        document_id=doc.id,
        idp_data=idp_data,
        correlation_id=trace_id,
        commit=True,
    )
    return Response(
        content=json.dumps(
            {
                "document_id": str(document_id),
                "schema_version": row.schema_version,
                "validation_status": row.validation_status,
                "review_status": row.review_status,
                "version": row.version,
                "updated_at": row.updated_at.isoformat(),
                "idp_json": row.result_json,
            },
            indent=2,
            ensure_ascii=False,
        ),
        media_type="application/json",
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

    storage, _, _ = await resolve_tenant_storage(
        db,
        tenant_id=tenant_uuid,
        settings=settings,
        storage_profile_id=doc.storage_profile_id,
    )
    content = await storage.get_object(doc.storage_key)
    return Response(content=content, media_type=doc.content_type)
