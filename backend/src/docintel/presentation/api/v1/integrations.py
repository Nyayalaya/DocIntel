"""External platform integration endpoints for multi-platform ingestion and response delivery."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.presentation.api.schemas import ok
from docintel.config.settings import Settings, get_settings
from docintel.config.security import TenantContext, require_permissions
from docintel.infrastructure.database.session import get_db_session
from docintel.infrastructure.integrations.platform_adapter import (
    SUPPORTED_PLATFORMS,
    get_platform_connector,
)
from docintel.application.services.document_service import process_and_ingest_document

router = APIRouter(prefix="/integrations", tags=["Platform Integrations"])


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
    context: TenantContext = Depends(require_permissions("document.upload")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> JSONResponse:
    """Accept a document from any external platform and return a platform-formatted response."""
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
