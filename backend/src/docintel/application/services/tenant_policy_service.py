"""Per-tenant feature policy service (Knowledge Base / RAG configuration)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.identity_service import record_audit_event
from docintel.config.settings import Settings
from docintel.domain.exceptions import NotFoundError
from docintel.domain.value_objects.tenant_context import TenantContext
from docintel.infrastructure.database.models.identity import UserTenantAccess
from docintel.infrastructure.database.models.tenancy import Tenant


async def get_tenant_kb_policy(
    db: AsyncSession,
    *,
    tenant_id: str | uuid.UUID,
    settings: Settings,
) -> dict[str, Any]:
    """Return effective Knowledge Base configuration for a tenant."""
    tenant_uuid = uuid.UUID(str(tenant_id))
    tenant = (
        await db.execute(select(Tenant).where(Tenant.id == tenant_uuid))
    ).scalar_one_or_none()
    kb = ((tenant.settings_json or {}).get("knowledge_base") or {}) if tenant else {}
    return {
        "enabled": bool(kb.get("enabled", settings.rag_enabled)),
        "auto_index_on_ingest": bool(kb.get("auto_index_on_ingest", settings.rag_enabled)),
        "llm_provider": str(kb.get("llm_provider") or settings.llm_provider),
        "top_k_default": int(kb.get("top_k_default") or 6),
    }


async def update_tenant_kb_policy(
    db: AsyncSession,
    *,
    context: TenantContext,
    settings: Settings,
    enabled: bool,
    auto_index_on_ingest: bool,
    llm_provider: str | None,
    top_k_default: int,
    correlation_id: str,
) -> dict[str, Any]:
    """Persist per-tenant Knowledge Base settings inside Tenant.settings_json."""
    tenant_uuid = uuid.UUID(context.tenant_id)
    tenant = (
        await db.execute(select(Tenant).where(Tenant.id == tenant_uuid))
    ).scalar_one_or_none()
    if tenant is None:
        raise NotFoundError(code="TENANT_NOT_FOUND", message="Tenant not found.")

    current_settings = dict(tenant.settings_json or {})
    current_settings["knowledge_base"] = {
        "enabled": enabled,
        "auto_index_on_ingest": auto_index_on_ingest,
        "llm_provider": (llm_provider or settings.llm_provider).strip(),
        "top_k_default": max(1, min(top_k_default, 20)),
    }
    tenant.settings_json = current_settings
    tenant.updated_by = context.actor_uuid
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="tenant",
        resource_id=str(tenant_uuid),
        action="knowledge_base_config_updated",
        correlation_id=correlation_id,
        details=current_settings["knowledge_base"],
    )
    await db.commit()
    return current_settings["knowledge_base"]


TENANT_FEATURE_CATALOG: list[dict[str, Any]] = [
    {
        "key": "portal_upload",
        "category": "Intake & Channels",
        "label": "Portal Document Upload",
        "description": "Allow interactive document upload through the web portal.",
        "default": True,
    },
    {
        "key": "api_ingest",
        "category": "Intake & Channels",
        "label": "REST API Ingestion",
        "description": "Allow ERP/MES/SAP/LIMS ingestion via /api/v1/integrations/ingest.",
        "default": True,
    },
    {
        "key": "watched_folders",
        "category": "Intake & Channels",
        "label": "Watched Scanner Folders",
        "description": "Enable background polling of tenant-configured scanner folders.",
        "default": False,
    },
    {
        "key": "webhooks_outbound",
        "category": "Intake & Channels",
        "label": "Outbound Webhooks",
        "description": "Deliver signed completion callbacks to external systems.",
        "default": True,
    },
    {
        "key": "ocr_multilingual",
        "category": "OCR & Extraction",
        "label": "Multilingual OCR",
        "description": "Enable non-Latin script OCR verification (Indic, Arabic, CJK, Cyrillic).",
        "default": True,
    },
    {
        "key": "llm_extraction",
        "category": "OCR & Extraction",
        "label": "LLM Structured Extraction",
        "description": "Use configured LLM providers for schema-driven IDP JSON extraction.",
        "default": True,
    },
    {
        "key": "sha256_dedup",
        "category": "OCR & Extraction",
        "label": "SHA-256 Zero-AI Deduplication",
        "description": "Return saved JSON without re-running OCR/LLM for identical rescans.",
        "default": True,
    },
    {
        "key": "hitl_review_queue",
        "category": "OCR & Extraction",
        "label": "Human-in-the-Loop Review Queue",
        "description": "Route low-confidence or validation-flagged documents for manual review.",
        "default": True,
    },
    {
        "key": "knowledge_base",
        "category": "Knowledge Base & RAG",
        "label": "Knowledge Base Search",
        "description": "Enable hybrid BGE-M3 semantic + full-text search across tenant documents.",
        "default": False,
    },
    {
        "key": "kb_auto_index",
        "category": "Knowledge Base & RAG",
        "label": "Auto-Index on Ingest",
        "description": "Automatically chunk and embed documents into vector store after OCR.",
        "default": False,
    },
    {
        "key": "ai_copilot_chat",
        "category": "Knowledge Base & RAG",
        "label": "AI Copilot Q&A",
        "description": "Allow natural-language Q&A with grounded page citations.",
        "default": False,
    },
    {
        "key": "byos_storage",
        "category": "Storage & Security",
        "label": "Bring Your Own Storage (BYOS)",
        "description": "Allow tenant-owned Google Drive, S3/R2/MinIO, or Azure Blob storage.",
        "default": True,
    },
    {
        "key": "platform_managed_storage",
        "category": "Storage & Security",
        "label": "Platform-Managed Storage",
        "description": "Opt-in to platform-hosted document storage.",
        "default": False,
    },
    {
        "key": "local_ollama_only",
        "category": "Storage & Security",
        "label": "Air-Gapped Local Ollama Only",
        "description": "Restrict all LLM inference to local Ollama (block cloud LLM providers).",
        "default": False,
    },
    {
        "key": "ip_allowlist",
        "category": "Storage & Security",
        "label": "Strict IP Allowlist",
        "description": "Enforce source IP allowlist on API & M2M integration calls.",
        "default": False,
    },
    {
        "key": "audit_logs",
        "category": "Storage & Security",
        "label": "Audit Logs",
        "description": "Allow viewing and exporting tenant audit logs.",
        "default": True,
    },
    {
        "key": "team_management",
        "category": "Team & Governance",
        "label": "Team & Role Management",
        "description": "Allow tenant admin to manage team users and roles within assigned quota.",
        "default": True,
    },
]


def resolve_enabled_feature_keys_from_settings(settings_json: dict[str, Any] | None) -> list[str]:
    """Synchronously compute sorted enabled feature keys from Tenant.settings_json."""
    overrides = (settings_json or {}).get("features") or {}
    return sorted(
        item["key"]
        for item in TENANT_FEATURE_CATALOG
        if bool(overrides.get(item["key"], item["default"]))
    )


async def get_tenant_features(
    db: AsyncSession, *, tenant_id: str | uuid.UUID
) -> list[dict[str, Any]]:
    """Return the full feature flag matrix with current enabled/disabled state for a tenant."""
    tenant_uuid = uuid.UUID(str(tenant_id))
    tenant = (
        await db.execute(select(Tenant).where(Tenant.id == tenant_uuid))
    ).scalar_one_or_none()
    if tenant is None:
        raise NotFoundError(code="TENANT_NOT_FOUND", message="Tenant not found.")
    overrides = (tenant.settings_json or {}).get("features") or {}
    return [
        {
            "key": item["key"],
            "category": item["category"],
            "label": item["label"],
            "description": item["description"],
            "default": item["default"],
            "enabled": bool(overrides.get(item["key"], item["default"])),
        }
        for item in TENANT_FEATURE_CATALOG
    ]


async def update_tenant_features(
    db: AsyncSession,
    *,
    context: TenantContext,
    tenant_id: str | uuid.UUID,
    features: dict[str, bool],
    correlation_id: str,
) -> list[dict[str, Any]]:
    """Update per-tenant feature flags inside Tenant.settings_json['features']."""
    tenant_uuid = uuid.UUID(str(tenant_id))
    tenant = (
        await db.execute(select(Tenant).where(Tenant.id == tenant_uuid))
    ).scalar_one_or_none()
    if tenant is None:
        raise NotFoundError(code="TENANT_NOT_FOUND", message="Tenant not found.")

    valid_keys = {item["key"] for item in TENANT_FEATURE_CATALOG}
    current_settings = dict(tenant.settings_json or {})
    current_features = dict(current_settings.get("features") or {})
    for key, val in features.items():
        if key in valid_keys:
            current_features[key] = bool(val)
    current_settings["features"] = current_features
    tenant.settings_json = current_settings
    tenant.updated_by = context.actor_uuid

    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="tenant_features",
        resource_id=str(tenant_uuid),
        action="features_updated",
        correlation_id=correlation_id,
        details=current_features,
    )
    await db.commit()
    return await get_tenant_features(db, tenant_id=tenant_uuid)


async def get_enabled_feature_keys(
    db: AsyncSession, *, tenant_id: str | uuid.UUID
) -> set[str]:
    """Return the set of feature keys currently enabled for a tenant."""
    flags = await get_tenant_features(db, tenant_id=tenant_id)
    return {f["key"] for f in flags if f["enabled"]}


async def is_feature_enabled(
    db: AsyncSession, *, tenant_id: str | uuid.UUID, feature_key: str
) -> bool:
    """Return True if feature_key is enabled for the given tenant."""
    enabled = await get_enabled_feature_keys(db, tenant_id=tenant_id)
    return feature_key in enabled


async def get_tenant_quotas(
    db: AsyncSession, *, tenant_id: str | uuid.UUID
) -> dict[str, Any]:
    """Return tenant quotas (e.g. max_users) and live usage."""
    tenant_uuid = uuid.UUID(str(tenant_id))
    tenant = (
        await db.execute(select(Tenant).where(Tenant.id == tenant_uuid))
    ).scalar_one_or_none()
    if tenant is None:
        raise NotFoundError(code="TENANT_NOT_FOUND", message="Tenant not found.")
    quotas = (tenant.settings_json or {}).get("quotas") or {}
    raw_max = quotas.get("max_users")
    max_users = int(raw_max) if raw_max is not None else None
    active_users = int(
        (
            await db.execute(
                select(func.count(UserTenantAccess.id)).where(
                    UserTenantAccess.tenant_id == tenant_uuid,
                    UserTenantAccess.is_active.is_(True),
                )
            )
        ).scalar_one()
    )
    remaining = max(0, max_users - active_users) if max_users is not None else None
    return {
        "max_users": max_users,
        "active_users": active_users,
        "remaining_users": remaining,
    }


async def update_tenant_quotas(
    db: AsyncSession,
    *,
    context: TenantContext,
    tenant_id: str | uuid.UUID,
    max_users: int | None,
    correlation_id: str,
) -> dict[str, Any]:
    """Update tenant quota limits inside Tenant.settings_json['quotas']."""
    tenant_uuid = uuid.UUID(str(tenant_id))
    tenant = (
        await db.execute(select(Tenant).where(Tenant.id == tenant_uuid))
    ).scalar_one_or_none()
    if tenant is None:
        raise NotFoundError(code="TENANT_NOT_FOUND", message="Tenant not found.")
    current_settings = dict(tenant.settings_json or {})
    current_quotas = dict(current_settings.get("quotas") or {})
    current_quotas["max_users"] = max_users
    current_settings["quotas"] = current_quotas
    tenant.settings_json = current_settings
    tenant.updated_by = context.actor_uuid
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="tenant_quotas",
        resource_id=str(tenant_uuid),
        action="quotas_updated",
        correlation_id=correlation_id,
        details=current_quotas,
    )
    await db.commit()
    return await get_tenant_quotas(db, tenant_id=tenant_uuid)
