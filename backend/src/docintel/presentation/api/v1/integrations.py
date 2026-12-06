"""External platform integration endpoints for multi-platform ingestion and response delivery."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.document_service import process_and_ingest_document
from docintel.application.services.extraction.result_service import mark_document_exposed
from docintel.config.security import TenantContext, require_access, require_permissions
from docintel.config.settings import Settings, get_settings
from docintel.domain.exceptions import ForbiddenError, NotFoundError
from docintel.infrastructure.database.models.documents import Document, ProcessingJob
from docintel.infrastructure.database.models.extraction import ExtractionResult
from docintel.infrastructure.database.models.tenancy import SourceApplication
from docintel.infrastructure.database.session import get_db_session
from docintel.infrastructure.integrations.platform_adapter import (
    SUPPORTED_PLATFORMS,
    get_platform_connector,
)
from docintel.presentation.api.schemas import ok

router = APIRouter(prefix="/integrations", tags=["Platform Integrations"])


async def _enforce_source_app_operation(
    db: AsyncSession, context: TenantContext, operation: str
) -> None:
    """Verify M2M source application is active and permitted to perform the requested operation."""
    if not context.source_application_id:
        return
    app = (
        await db.execute(
            select(SourceApplication).where(
                SourceApplication.id == uuid.UUID(context.source_application_id),
                SourceApplication.tenant_id == uuid.UUID(context.tenant_id),
            )
        )
    ).scalar_one_or_none()
    if app is None or not app.is_active:
        raise ForbiddenError(
            code="SOURCE_APP_INACTIVE",
            message="Registered source application is inactive or missing.",
        )
    allowed = list(app.allowed_operations or [])
    if allowed and operation not in allowed and "*" not in allowed:
        raise ForbiddenError(
            code="API_OPERATION_NOT_ALLOWED",
            message=f"Source application '{app.code}' is not authorized for '{operation}'.",
        )


@router.get("/platforms")
async def list_supported_platforms(
    request: Request,
    _context: TenantContext = Depends(require_permissions("document.read")),
) -> Any:
    """List supported external platform integration profiles."""
    trace_id = getattr(request.state, "correlation_id", "-")
    return ok(list(SUPPORTED_PLATFORMS), trace_id)


@router.post("/ingest")
async def ingest_from_external_platform(
    request: Request,
    file: UploadFile = File(...),
    platform_code: str = Form(default="generic_rest"),
    external_document_id: str | None = Form(default=None),
    document_type_hint: str | None = Form(default=None),
    language_hint: str | None = Form(default=None),
    schema_id: uuid.UUID | None = Form(default=None),
    callback_url: str | None = Form(default=None),
    run_idp: bool = Form(default=True),
    async_mode: bool = Form(default=False),
    context: TenantContext = Depends(require_access("document.upload", feature="api_ingest")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> JSONResponse:
    """Accept a document from any external platform and return a platform-formatted response."""
    await _enforce_source_app_operation(db, context, "document.upload")
    trace_id = getattr(request.state, "correlation_id", "-")
    data = await file.read()
    raw_result = await process_and_ingest_document(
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
        platform_code=platform_code,
        run_idp=run_idp,
        async_mode=async_mode,
        correlation_id=trace_id,
    )
    connector = get_platform_connector(platform_code)
    formatted = await connector.map_outbound_result(raw_result)
    http_status = status.HTTP_202_ACCEPTED if async_mode else status.HTTP_201_CREATED
    return JSONResponse(
        status_code=http_status,
        content=ok(formatted, trace_id).model_dump(mode="json"),
    )


def _compute_duration_ms(job: ProcessingJob | None) -> int | None:
    if job is None or job.started_at_utc is None or job.completed_at_utc is None:
        return None
    return max(0, int((job.completed_at_utc - job.started_at_utc).total_seconds() * 1000))


@router.get("/documents")
async def list_integration_documents(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    context: TenantContext = Depends(require_access("document.read", feature="api_ingest")),
    db: AsyncSession = Depends(get_db_session),
) -> Any:
    """List tenant documents with processing timestamps, duration, and exposure status (zero AI)."""
    await _enforce_source_app_operation(db, context, "document.read")
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    docs = (
        await db.execute(
            select(Document)
            .where(Document.tenant_id == tenant_uuid)
            .order_by(Document.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()

    items: list[dict[str, Any]] = []
    for doc in docs:
        job = (
            await db.execute(
                select(ProcessingJob)
                .where(ProcessingJob.document_id == doc.id, ProcessingJob.tenant_id == tenant_uuid)
                .order_by(ProcessingJob.started_at_utc.desc())
            )
        ).scalars().first()
        items.append(
            {
                "document_id": str(doc.id),
                "external_document_id": doc.external_document_id,
                "original_file_name": doc.original_file_name,
                "document_type": doc.detected_document_type or doc.document_type_hint,
                "status": doc.status,
                "processing_status": job.status if job else doc.status,
                "started_at_utc": job.started_at_utc if job else None,
                "completed_at_utc": job.completed_at_utc if job else None,
                "duration_ms": _compute_duration_ms(job),
                "data_exposed_status": doc.data_exposed_status,
                "first_exposed_at_utc": doc.first_exposed_at_utc,
                "last_exposed_at_utc": doc.last_exposed_at_utc,
            }
        )
    return ok(items, trace_id)


@router.get("/documents/{document_id}")
async def get_integration_document_result(
    request: Request,
    document_id: uuid.UUID,
    context: TenantContext = Depends(require_access("document.read", feature="api_ingest")),
    db: AsyncSession = Depends(get_db_session),
) -> Any:
    """Fetch saved extraction JSON & processing telemetry for MES/ERP (zero AI on repeated reads)."""
    await _enforce_source_app_operation(db, context, "document.read")
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    doc = (
        await db.execute(
            select(Document).where(Document.id == document_id, Document.tenant_id == tenant_uuid)
        )
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError(code="DOCUMENT_NOT_FOUND", message="Document not found.")

    job = (
        await db.execute(
            select(ProcessingJob)
            .where(ProcessingJob.document_id == doc.id, ProcessingJob.tenant_id == tenant_uuid)
            .order_by(ProcessingJob.started_at_utc.desc())
        )
    ).scalars().first()
    ext = (
        await db.execute(
            select(ExtractionResult)
            .where(
                ExtractionResult.document_id == doc.id,
                ExtractionResult.tenant_id == tenant_uuid,
            )
            .order_by(ExtractionResult.version.desc())
        )
    ).scalars().first()

    if ext is not None:
        doc = await mark_document_exposed(db, tenant_id=tenant_uuid, document_id=doc.id)

    return ok(
        {
            "document_id": str(doc.id),
            "external_document_id": doc.external_document_id,
            "original_file_name": doc.original_file_name,
            "document_type": doc.detected_document_type or doc.document_type_hint,
            "status": doc.status,
            "processing_status": job.status if job else doc.status,
            "started_at_utc": job.started_at_utc if job else None,
            "completed_at_utc": job.completed_at_utc if job else None,
            "duration_ms": _compute_duration_ms(job),
            "data_exposed_status": doc.data_exposed_status,
            "first_exposed_at_utc": doc.first_exposed_at_utc,
            "last_exposed_at_utc": doc.last_exposed_at_utc,
            "extraction_json": ext.result_json if ext else None,
            "validation_status": ext.validation_status if ext else None,
        },
        trace_id,
    )
