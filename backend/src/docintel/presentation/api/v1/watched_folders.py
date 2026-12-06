"""REST endpoints for tenant-configured watched folders (scanner auto-ingestion)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.watched_folder_service import (
    create_watched_folder,
    delete_watched_folder,
    list_watched_folders,
    scan_watched_folder_once,
)
from docintel.config.security import TenantContext, require_access
from docintel.config.settings import Settings, get_settings
from docintel.domain.exceptions import ForbiddenError, NotFoundError
from docintel.infrastructure.database.models.tenancy import WatchedFolder
from docintel.infrastructure.database.session import get_db_session
from docintel.presentation.api.schemas import ApiResponse, ok

router = APIRouter(prefix="/watched-folders", tags=["Watched Folders"])


def _effective_context(context: TenantContext, tenant_id: uuid.UUID | None) -> TenantContext:
    if tenant_id is None or str(tenant_id) == context.tenant_id:
        return context
    if not context.has_permission("tenant.manage"):
        raise ForbiddenError()
    return TenantContext(
        subject=context.subject,
        tenant_id=str(tenant_id),
        workspace_id=None,
        roles=context.roles,
        permissions=context.permissions,
    )


class WatchedFolderCreateIn(BaseModel):
    display_name: str = Field(min_length=2, max_length=120)
    folder_path: str = Field(min_length=1, max_length=512)
    processed_folder_path: str | None = None
    file_patterns: list[str] = Field(
        default_factory=lambda: ["*.pdf", "*.png", "*.jpg", "*.jpeg", "*.tiff"]
    )
    workspace_id: uuid.UUID | None = None
    source_application_id: uuid.UUID | None = None
    document_type_hint: str | None = None
    schema_id: uuid.UUID | None = None
    callback_url: str | None = None
    platform_code: str | None = None
    poll_interval_seconds: int = Field(default=15, ge=5, le=3600)


class WatchedFolderOut(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    workspace_id: uuid.UUID | None = None
    source_application_id: uuid.UUID | None = None
    display_name: str
    folder_path: str
    processed_folder_path: str | None = None
    file_patterns: list[str]
    document_type_hint: str | None = None
    schema_id: uuid.UUID | None = None
    callback_url: str | None = None
    platform_code: str | None = None
    poll_interval_seconds: int
    is_active: bool
    last_polled_at_utc: datetime | None = None
    last_error: str | None = None
    created_at: datetime


def _to_out(row: WatchedFolder) -> WatchedFolderOut:
    return WatchedFolderOut(
        id=row.id,
        tenant_id=row.tenant_id,
        workspace_id=row.workspace_id,
        source_application_id=row.source_application_id,
        display_name=row.display_name,
        folder_path=row.folder_path,
        processed_folder_path=row.processed_folder_path,
        file_patterns=list(row.file_patterns or []),
        document_type_hint=row.document_type_hint,
        schema_id=row.schema_id,
        callback_url=row.callback_url,
        platform_code=row.platform_code,
        poll_interval_seconds=row.poll_interval_seconds,
        is_active=row.is_active,
        last_polled_at_utc=row.last_polled_at_utc,
        last_error=row.last_error,
        created_at=row.created_at,
    )


@router.get("", response_model=ApiResponse[list[WatchedFolderOut]])
async def get_watched_folders(
    request: Request,
    tenant_id: uuid.UUID | None = Query(default=None),
    context: TenantContext = Depends(require_access("integration.read", feature="watched_folders")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[list[WatchedFolderOut]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    eff = _effective_context(context, tenant_id)
    rows = await list_watched_folders(db, eff.tenant_id)
    return ok([_to_out(r) for r in rows], trace_id)


@router.post("", response_model=ApiResponse[WatchedFolderOut], status_code=201)
async def create_tenant_watched_folder(
    request: Request,
    body: WatchedFolderCreateIn,
    tenant_id: uuid.UUID | None = Query(default=None),
    context: TenantContext = Depends(require_access("integration.manage", feature="watched_folders")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[WatchedFolderOut]:
    trace_id = getattr(request.state, "correlation_id", "-")
    eff = _effective_context(context, tenant_id)
    row = await create_watched_folder(
        db,
        context=eff,
        display_name=body.display_name,
        folder_path=body.folder_path,
        processed_folder_path=body.processed_folder_path,
        file_patterns=body.file_patterns,
        workspace_id=body.workspace_id,
        source_application_id=body.source_application_id,
        document_type_hint=body.document_type_hint,
        schema_id=body.schema_id,
        callback_url=body.callback_url,
        platform_code=body.platform_code,
        poll_interval_seconds=body.poll_interval_seconds,
        correlation_id=trace_id,
    )
    return ok(_to_out(row), trace_id)


@router.post("/{folder_id}/scan", response_model=ApiResponse[dict[str, Any]])
async def trigger_watched_folder_scan(
    request: Request,
    folder_id: uuid.UUID,
    tenant_id: uuid.UUID | None = Query(default=None),
    context: TenantContext = Depends(require_access("document.process", feature="watched_folders")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, Any]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    eff = _effective_context(context, tenant_id)
    tenant_uuid = uuid.UUID(eff.tenant_id)
    folder = (
        await db.execute(
            select(WatchedFolder).where(
                WatchedFolder.id == folder_id, WatchedFolder.tenant_id == tenant_uuid
            )
        )
    ).scalar_one_or_none()
    if folder is None:
        raise NotFoundError(code="WATCHED_FOLDER_NOT_FOUND", message="Watched folder not found.")
    res = await scan_watched_folder_once(db, folder=folder, settings=settings)
    return ok(res, trace_id)


@router.delete("/{folder_id}", response_model=ApiResponse[dict[str, str]])
async def remove_watched_folder(
    request: Request,
    folder_id: uuid.UUID,
    tenant_id: uuid.UUID | None = Query(default=None),
    context: TenantContext = Depends(require_access("integration.manage", feature="watched_folders")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict[str, str]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    eff = _effective_context(context, tenant_id)
    await delete_watched_folder(db, context=eff, folder_id=folder_id, correlation_id=trace_id)
    return ok({"deleted": str(folder_id)}, trace_id)
