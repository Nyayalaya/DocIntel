"""Application service for per-tenant configurable document storage profiles."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.identity_service import record_audit_event
from docintel.config.settings import Settings
from docintel.domain.exceptions import NotFoundError, ValidationDomainError
from docintel.domain.value_objects.tenant_context import TenantContext
from docintel.infrastructure.database.models.tenancy import TenantStorageConfig
from docintel.infrastructure.storage.crypto import decrypt_credentials, encrypt_credentials
from docintel.infrastructure.storage.registry import StorageProviderRegistry


def _validate_provider_config(provider_type: str, config_json: dict[str, Any]) -> None:
    ptype = provider_type.strip().lower()
    if ptype not in StorageProviderRegistry.supported_providers():
        raise ValidationDomainError(
            code="UNSUPPORTED_STORAGE_PROVIDER",
            message=f"Unsupported storage provider '{provider_type}'.",
        )
    if ptype == "s3" and not str(config_json.get("bucket") or "").strip():
        raise ValidationDomainError(
            code="INVALID_STORAGE_CONFIG",
            message="S3/R2/MinIO storage requires 'bucket' in config.",
        )
    if ptype == "azure_blob" and not (
        str(config_json.get("account_name") or "").strip()
        and str(config_json.get("container_name") or "").strip()
    ):
        raise ValidationDomainError(
            code="INVALID_STORAGE_CONFIG",
            message="Azure Blob storage requires 'account_name' and 'container_name'.",
        )


def serialize_storage_profile(row: TenantStorageConfig) -> dict[str, Any]:
    """Serialize profile without ever exposing decrypted or raw credentials."""
    return {
        "id": row.id,
        "tenant_id": row.tenant_id,
        "provider_type": row.provider_type,
        "display_name": row.display_name,
        "manage_by_platform": row.manage_by_platform,
        "is_default": row.is_default,
        "config_json": row.config_json or {},
        "has_credentials": bool(row.encrypted_credentials),
        "last_tested_at_utc": row.last_tested_at_utc,
        "last_test_status": row.last_test_status,
        "last_test_message": row.last_test_message,
        "is_active": row.is_active,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


async def list_storage_profiles(
    db: AsyncSession, tenant_id: str | uuid.UUID
) -> list[TenantStorageConfig]:
    tenant_uuid = uuid.UUID(str(tenant_id))
    rows = (
        await db.execute(
            select(TenantStorageConfig)
            .where(TenantStorageConfig.tenant_id == tenant_uuid)
            .order_by(TenantStorageConfig.is_default.desc(), TenantStorageConfig.created_at.desc())
        )
    ).scalars().all()
    return list(rows)


async def create_storage_profile(
    db: AsyncSession,
    *,
    context: TenantContext,
    settings: Settings,
    provider_type: str,
    display_name: str,
    manage_by_platform: bool,
    is_default: bool,
    config_json: dict[str, Any],
    credentials: dict[str, Any] | None,
    correlation_id: str,
) -> TenantStorageConfig:
    ptype = "platform_managed" if manage_by_platform else provider_type.strip().lower()
    _validate_provider_config(ptype, config_json)
    tenant_uuid = uuid.UUID(context.tenant_id)

    if is_default:
        await db.execute(
            update(TenantStorageConfig)
            .where(TenantStorageConfig.tenant_id == tenant_uuid)
            .values(is_default=False)
        )

    encrypted = (
        encrypt_credentials(credentials, settings.storage_master_key)
        if credentials and any(v for v in credentials.values())
        else None
    )
    row = TenantStorageConfig(
        tenant_id=tenant_uuid,
        provider_type=ptype,
        display_name=display_name.strip(),
        manage_by_platform=manage_by_platform,
        is_default=is_default,
        config_json=config_json,
        encrypted_credentials=encrypted,
        created_by=context.actor_uuid,
        updated_by=context.actor_uuid,
    )
    db.add(row)
    await db.flush()
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="tenant_storage_config",
        resource_id=str(row.id),
        action="storage_profile_created",
        correlation_id=correlation_id,
        details={"provider_type": ptype, "is_default": is_default},
    )
    await db.commit()
    await db.refresh(row)
    return row


async def update_storage_profile(
    db: AsyncSession,
    *,
    context: TenantContext,
    settings: Settings,
    profile_id: uuid.UUID,
    display_name: str | None = None,
    manage_by_platform: bool | None = None,
    is_default: bool | None = None,
    is_active: bool | None = None,
    config_json: dict[str, Any] | None = None,
    credentials: dict[str, Any] | None = None,
    correlation_id: str = "-",
) -> TenantStorageConfig:
    tenant_uuid = uuid.UUID(context.tenant_id)
    row = (
        await db.execute(
            select(TenantStorageConfig).where(
                TenantStorageConfig.id == profile_id,
                TenantStorageConfig.tenant_id == tenant_uuid,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError(
            code="STORAGE_PROFILE_NOT_FOUND", message="Storage profile not found."
        )

    if manage_by_platform is not None:
        row.manage_by_platform = manage_by_platform
        if manage_by_platform:
            row.provider_type = "platform_managed"
    if display_name is not None:
        row.display_name = display_name.strip()
    if config_json is not None:
        _validate_provider_config(row.provider_type, config_json)
        row.config_json = config_json
    if credentials and any(v for v in credentials.values()):
        row.encrypted_credentials = encrypt_credentials(credentials, settings.storage_master_key)
    if is_active is not None:
        row.is_active = is_active
    if is_default:
        await db.execute(
            update(TenantStorageConfig)
            .where(
                TenantStorageConfig.tenant_id == tenant_uuid,
                TenantStorageConfig.id != row.id,
            )
            .values(is_default=False)
        )
        row.is_default = True
    elif is_default is False:
        row.is_default = False

    row.updated_by = context.actor_uuid
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="tenant_storage_config",
        resource_id=str(row.id),
        action="storage_profile_updated",
        correlation_id=correlation_id,
        details={"provider_type": row.provider_type, "is_default": row.is_default},
    )
    await db.commit()
    await db.refresh(row)
    return row


async def test_storage_profile(
    db: AsyncSession,
    *,
    context: TenantContext,
    settings: Settings,
    profile_id: uuid.UUID,
) -> dict[str, Any]:
    tenant_uuid = uuid.UUID(context.tenant_id)
    row = (
        await db.execute(
            select(TenantStorageConfig).where(
                TenantStorageConfig.id == profile_id,
                TenantStorageConfig.tenant_id == tenant_uuid,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError(
            code="STORAGE_PROFILE_NOT_FOUND", message="Storage profile not found."
        )

    creds = decrypt_credentials(row.encrypted_credentials, settings.storage_master_key)
    adapter = StorageProviderRegistry.build(
        row.provider_type, row.config_json or {}, creds, settings
    )
    result = await adapter.health_check()
    row.last_tested_at_utc = datetime.now(UTC)
    row.last_test_status = "healthy" if result.get("ok") else "failed"
    row.last_test_message = str(result.get("message") or "")[:500]
    await db.commit()
    return result


async def delete_storage_profile(
    db: AsyncSession,
    *,
    context: TenantContext,
    profile_id: uuid.UUID,
    correlation_id: str,
) -> None:
    tenant_uuid = uuid.UUID(context.tenant_id)
    row = (
        await db.execute(
            select(TenantStorageConfig).where(
                TenantStorageConfig.id == profile_id,
                TenantStorageConfig.tenant_id == tenant_uuid,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError(
            code="STORAGE_PROFILE_NOT_FOUND", message="Storage profile not found."
        )
    await db.delete(row)
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="tenant_storage_config",
        resource_id=str(profile_id),
        action="storage_profile_deleted",
        correlation_id=correlation_id,
    )
    await db.commit()
