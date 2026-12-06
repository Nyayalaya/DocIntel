"""REST endpoints for per-tenant configurable document storage profiles."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.storage_profile_service import (
    create_storage_profile,
    delete_storage_profile,
    list_storage_profiles,
    serialize_storage_profile,
    test_storage_profile,
    update_storage_profile,
)
from docintel.config.security import TenantContext, require_permissions
from docintel.config.settings import Settings, get_settings
from docintel.infrastructure.database.session import get_db_session
from docintel.presentation.api.schemas import ApiResponse, ok

router = APIRouter(prefix="/storage-profiles", tags=["Tenant Storage"])

StorageProviderType = Literal["platform_managed", "s3", "azure_blob", "google_drive"]


class StorageProfileCreateIn(BaseModel):
    provider_type: StorageProviderType
    display_name: str = Field(min_length=2, max_length=120)
    manage_by_platform: bool = False
    is_default: bool = True
    config_json: dict[str, Any] = Field(default_factory=dict)
    credentials: dict[str, Any] | None = None


class StorageProfileUpdateIn(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=120)
    manage_by_platform: bool | None = None
    is_default: bool | None = None
    is_active: bool | None = None
    config_json: dict[str, Any] | None = None
    credentials: dict[str, Any] | None = None


class StorageProfileOut(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    provider_type: str
    display_name: str
    manage_by_platform: bool
    is_default: bool
    config_json: dict[str, Any]
    has_credentials: bool
    last_tested_at_utc: datetime | None = None
    last_test_status: str | None = None
    last_test_message: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


@router.get("", response_model=ApiResponse[list[StorageProfileOut]])
async def get_storage_profiles(
    request: Request,
    context: TenantContext = Depends(require_permissions("tenant.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[list[StorageProfileOut]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    rows = await list_storage_profiles(db, context.tenant_id)
    return ok([StorageProfileOut(**serialize_storage_profile(r)) for r in rows], trace_id)


@router.post("", response_model=ApiResponse[StorageProfileOut], status_code=201)
async def create_tenant_storage_profile(
    request: Request,
    body: StorageProfileCreateIn,
    context: TenantContext = Depends(require_permissions("settings.manage")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[StorageProfileOut]:
    trace_id = getattr(request.state, "correlation_id", "-")
    row = await create_storage_profile(
        db,
        context=context,
        settings=settings,
        provider_type=body.provider_type,
        display_name=body.display_name,
        manage_by_platform=body.manage_by_platform,
        is_default=body.is_default,
        config_json=body.config_json,
        credentials=body.credentials,
        correlation_id=trace_id,
    )
    return ok(StorageProfileOut(**serialize_storage_profile(row)), trace_id)


@router.put("/{profile_id}", response_model=ApiResponse[StorageProfileOut])
async def update_tenant_storage_profile(
    request: Request,
    profile_id: uuid.UUID,
    body: StorageProfileUpdateIn,
    context: TenantContext = Depends(require_permissions("settings.manage")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[StorageProfileOut]:
    trace_id = getattr(request.state, "correlation_id", "-")
    row = await update_storage_profile(
        db,
        context=context,
        settings=settings,
        profile_id=profile_id,
        display_name=body.display_name,
        manage_by_platform=body.manage_by_platform,
        is_default=body.is_default,
        is_active=body.is_active,
        config_json=body.config_json,
        credentials=body.credentials,
        correlation_id=trace_id,
    )
    return ok(StorageProfileOut(**serialize_storage_profile(row)), trace_id)


@router.post("/{profile_id}/test", response_model=ApiResponse[dict[str, Any]])
async def test_tenant_storage_profile(
    request: Request,
    profile_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("settings.manage")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, Any]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    result = await test_storage_profile(
        db, context=context, settings=settings, profile_id=profile_id
    )
    return ok(result, trace_id)


@router.delete("/{profile_id}", response_model=ApiResponse[dict[str, str]])
async def delete_tenant_storage_profile(
    request: Request,
    profile_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("settings.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict[str, str]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    await delete_storage_profile(
        db, context=context, profile_id=profile_id, correlation_id=trace_id
    )
    return ok({"deleted": str(profile_id)}, trace_id)
