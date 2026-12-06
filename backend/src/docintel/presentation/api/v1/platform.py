"""Platform Admin (Super Admin) endpoints for features, subscription plans, and usage."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.identity_service import record_audit_event
from docintel.application.services.platform import (
    assign_tenant_subscription,
    clone_plan,
    create_feature,
    get_api_usage_summary,
    list_features,
    list_plans,
    seed_platform_catalog,
)
from docintel.config.security import (
    TenantContext,
    generate_secure_token,
    hash_password,
    require_permissions,
)
from docintel.domain.exceptions import NotFoundError
from docintel.infrastructure.database.models.audit import OutboxEvent
from docintel.infrastructure.database.models.platform import Feature, SubscriptionPlan
from docintel.infrastructure.database.models.tenancy import (
    IntegrationCredential,
    SourceApplication,
)
from docintel.infrastructure.database.session import get_db_session
from docintel.presentation.api.schemas import ApiResponse, ok

router = APIRouter(prefix="/platform", tags=["Platform Admin"])


class FeatureCreateIn(BaseModel):
    code: str = Field(min_length=2, max_length=80)
    name: str = Field(min_length=2, max_length=150)
    category: str = Field(min_length=2, max_length=80)
    description: str | None = None
    icon: str | None = None
    route: str | None = None
    parent_id: uuid.UUID | None = None
    default_enabled: bool = False
    default_quota_json: dict[str, Any] | None = None


class FeatureStatusIn(BaseModel):
    status: str = Field(pattern=r"^(active|disabled|retired)$")


class PlanCloneIn(BaseModel):
    new_code: str = Field(min_length=2, max_length=64)
    new_name: str = Field(min_length=2, max_length=150)


class TenantSubscriptionAssignIn(BaseModel):
    plan_id: uuid.UUID
    status: str = Field(default="active", pattern=r"^(trial|active|past_due|suspended)$")
    custom_limits_json: dict[str, Any] | None = None


@router.get("/features", response_model=ApiResponse[list[dict[str, Any]]])
async def get_platform_features(
    request: Request,
    _context: TenantContext = Depends(require_permissions("tenant.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[list[dict[str, Any]]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    rows = await list_features(db)
    if not rows:
        await seed_platform_catalog(db)
        rows = await list_features(db)
    return ok(
        [
            {
                "id": str(f.id),
                "code": f.code,
                "name": f.name,
                "description": f.description,
                "category": f.category,
                "icon": f.icon,
                "route": f.route,
                "parent_id": str(f.parent_id) if f.parent_id else None,
                "status": f.status,
                "is_visible": f.is_visible,
                "default_enabled": f.default_enabled,
                "default_quota_json": f.default_quota_json,
            }
            for f in rows
        ],
        trace_id,
    )


@router.post("/features", response_model=ApiResponse[dict[str, Any]], status_code=201)
async def create_platform_feature(
    request: Request,
    body: FeatureCreateIn,
    context: TenantContext = Depends(require_permissions("tenant.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict[str, Any]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    f = await create_feature(
        db,
        context=context,
        code=body.code,
        name=body.name,
        category=body.category,
        description=body.description,
        icon=body.icon,
        route=body.route,
        parent_id=body.parent_id,
        default_enabled=body.default_enabled,
        default_quota_json=body.default_quota_json,
        correlation_id=trace_id,
    )
    return ok({"id": str(f.id), "code": f.code, "name": f.name, "status": f.status}, trace_id)


@router.patch("/features/{feature_id}/status", response_model=ApiResponse[dict[str, str]])
async def update_platform_feature_status(
    request: Request,
    feature_id: uuid.UUID,
    body: FeatureStatusIn,
    _context: TenantContext = Depends(require_permissions("tenant.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict[str, str]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    row = (await db.execute(select(Feature).where(Feature.id == feature_id))).scalar_one_or_none()
    if row is None:
        raise NotFoundError(code="FEATURE_NOT_FOUND", message="Feature not found.")
    row.status = body.status
    await db.commit()
    return ok({"id": str(row.id), "code": row.code, "status": row.status}, trace_id)


@router.get("/plans", response_model=ApiResponse[list[dict[str, Any]]])
async def get_subscription_plans(
    request: Request,
    _context: TenantContext = Depends(require_permissions("tenant.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[list[dict[str, Any]]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    plans = await list_plans(db)
    if not plans:
        await seed_platform_catalog(db)
        plans = await list_plans(db)
    return ok(plans, trace_id)


@router.post("/plans/{plan_id}/clone", response_model=ApiResponse[dict[str, Any]], status_code=201)
async def clone_subscription_plan(
    request: Request,
    plan_id: uuid.UUID,
    body: PlanCloneIn,
    context: TenantContext = Depends(require_permissions("tenant.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict[str, Any]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    cloned = await clone_plan(
        db,
        context=context,
        plan_id=plan_id,
        new_code=body.new_code,
        new_name=body.new_name,
        correlation_id=trace_id,
    )
    return ok({"id": str(cloned.id), "code": cloned.code, "name": cloned.name}, trace_id)


@router.post("/plans/{plan_id}/retire", response_model=ApiResponse[dict[str, str]])
async def retire_subscription_plan(
    request: Request,
    plan_id: uuid.UUID,
    _context: TenantContext = Depends(require_permissions("tenant.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict[str, str]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    plan = (
        await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.id == plan_id))
    ).scalar_one_or_none()
    if plan is None:
        raise NotFoundError(code="PLAN_NOT_FOUND", message="Subscription plan not found.")
    plan.status = "retired"
    await db.commit()
    return ok({"id": str(plan.id), "status": plan.status}, trace_id)


@router.put("/tenants/{tenant_id}/subscription", response_model=ApiResponse[dict[str, Any]])
async def set_tenant_subscription(
    request: Request,
    tenant_id: uuid.UUID,
    body: TenantSubscriptionAssignIn,
    context: TenantContext = Depends(require_permissions("tenant.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict[str, Any]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    sub = await assign_tenant_subscription(
        db,
        context=context,
        tenant_id=tenant_id,
        plan_id=body.plan_id,
        status=body.status,
        custom_limits_json=body.custom_limits_json,
        correlation_id=trace_id,
    )
    return ok(
        {
            "id": str(sub.id),
            "tenant_id": str(sub.tenant_id),
            "plan_id": str(sub.plan_id),
            "status": sub.status,
        },
        trace_id,
    )


@router.get("/api-usage", response_model=ApiResponse[dict[str, Any]])
async def get_platform_api_usage(
    request: Request,
    tenant_id: uuid.UUID | None = Query(default=None),
    _context: TenantContext = Depends(require_permissions("tenant.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict[str, Any]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    return ok(await get_api_usage_summary(db, tenant_id=tenant_id), trace_id)


class CredentialIpAllowlistIn(BaseModel):
    ip_allowlist: list[str] = Field(default_factory=list)
    rate_limit_rpm: int | None = Field(default=None, ge=1, le=100000)


@router.get("/credentials", response_model=ApiResponse[list[dict[str, Any]]])
async def list_platform_credentials(
    request: Request,
    tenant_id: uuid.UUID | None = Query(default=None),
    _context: TenantContext = Depends(require_permissions("tenant.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[list[dict[str, Any]]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    stmt = select(IntegrationCredential).order_by(IntegrationCredential.created_at.desc())
    if tenant_id is not None:
        stmt = stmt.where(IntegrationCredential.tenant_id == tenant_id)
    rows = (await db.execute(stmt)).scalars().all()
    return ok(
        [
            {
                "id": str(c.id),
                "tenant_id": str(c.tenant_id),
                "source_application_id": str(c.source_application_id),
                "client_id": c.client_id,
                "label": c.label,
                "key_version": c.key_version,
                "status": c.status,
                "ip_allowlist": list(c.ip_allowlist or []),
                "rate_limit_rpm": c.rate_limit_rpm,
                "is_active": c.is_active,
                "last_used_at_utc": c.last_used_at_utc,
            }
            for c in rows
        ],
        trace_id,
    )


@router.post("/credentials/{credential_id}/rotate", response_model=ApiResponse[dict[str, Any]])
async def rotate_api_credential(
    request: Request,
    credential_id: uuid.UUID,
    grace_hours: int = Query(default=24, ge=0, le=168),
    context: TenantContext = Depends(require_permissions("tenant.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict[str, Any]]:
    """Zero-downtime API key rotation: keeps old key valid during grace window."""
    trace_id = getattr(request.state, "correlation_id", "-")
    old = (
        await db.execute(
            select(IntegrationCredential).where(IntegrationCredential.id == credential_id)
        )
    ).scalar_one_or_none()
    if old is None:
        raise NotFoundError(code="CREDENTIAL_NOT_FOUND", message="API credential not found.")
    app = (
        await db.execute(
            select(SourceApplication).where(SourceApplication.id == old.source_application_id)
        )
    ).scalar_one()

    old.status = "rotating"
    old.grace_expires_at_utc = datetime.now(UTC) + timedelta(hours=grace_hours)
    new_client_id = f"di_{app.code}_{generate_secure_token(8)}"
    raw_secret = f"disec_{generate_secure_token(32)}"
    new_cred = IntegrationCredential(
        tenant_id=old.tenant_id,
        source_application_id=old.source_application_id,
        credential_type=old.credential_type,
        client_id=new_client_id,
        secret_hash=hash_password(raw_secret),
        label=f"{old.label or 'key'}-v{old.key_version + 1}",
        key_version=old.key_version + 1,
        status="active",
        ip_allowlist=list(old.ip_allowlist or []),
        rate_limit_rpm=old.rate_limit_rpm,
        is_active=True,
        created_by=context.actor_uuid,
        updated_by=context.actor_uuid,
    )
    db.add(new_cred)
    await db.flush()
    await record_audit_event(
        db,
        tenant_id=old.tenant_id,
        actor=context.subject,
        resource_type="api_credential",
        resource_id=str(new_cred.id),
        action="rotated",
        correlation_id=trace_id,
        details={"previous_id": str(old.id), "key_version": new_cred.key_version},
    )
    await db.commit()
    return ok(
        {
            "id": str(new_cred.id),
            "client_id": new_client_id,
            "client_secret": raw_secret,
            "key_version": new_cred.key_version,
            "grace_expires_at_utc": old.grace_expires_at_utc,
        },
        trace_id,
    )


@router.patch("/credentials/{credential_id}/blacklist", response_model=ApiResponse[dict[str, str]])
async def blacklist_api_credential(
    request: Request,
    credential_id: uuid.UUID,
    blacklisted: bool = Query(default=True),
    context: TenantContext = Depends(require_permissions("tenant.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict[str, str]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    cred = (
        await db.execute(
            select(IntegrationCredential).where(IntegrationCredential.id == credential_id)
        )
    ).scalar_one_or_none()
    if cred is None:
        raise NotFoundError(code="CREDENTIAL_NOT_FOUND", message="API credential not found.")
    cred.status = "blacklisted" if blacklisted else "active"
    cred.is_active = not blacklisted
    cred.revoked_at_utc = datetime.now(UTC) if blacklisted else None
    await record_audit_event(
        db,
        tenant_id=cred.tenant_id,
        actor=context.subject,
        resource_type="api_credential",
        resource_id=str(cred.id),
        action="blacklisted" if blacklisted else "unblacklisted",
        correlation_id=trace_id,
    )
    await db.commit()
    return ok({"id": str(cred.id), "status": cred.status}, trace_id)


@router.put("/credentials/{credential_id}/ip-allowlist", response_model=ApiResponse[dict[str, Any]])
async def update_credential_ip_allowlist(
    request: Request,
    credential_id: uuid.UUID,
    body: CredentialIpAllowlistIn,
    context: TenantContext = Depends(require_permissions("tenant.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict[str, Any]]:
    trace_id = getattr(request.state, "correlation_id", "-")
    cred = (
        await db.execute(
            select(IntegrationCredential).where(IntegrationCredential.id == credential_id)
        )
    ).scalar_one_or_none()
    if cred is None:
        raise NotFoundError(code="CREDENTIAL_NOT_FOUND", message="API credential not found.")
    cred.ip_allowlist = [ip.strip() for ip in body.ip_allowlist if ip.strip()]
    cred.rate_limit_rpm = body.rate_limit_rpm
    await record_audit_event(
        db,
        tenant_id=cred.tenant_id,
        actor=context.subject,
        resource_type="api_credential",
        resource_id=str(cred.id),
        action="ip_allowlist_updated",
        correlation_id=trace_id,
        details={"ip_allowlist": cred.ip_allowlist, "rate_limit_rpm": cred.rate_limit_rpm},
    )
    await db.commit()
    return ok(
        {
            "id": str(cred.id),
            "ip_allowlist": cred.ip_allowlist,
            "rate_limit_rpm": cred.rate_limit_rpm,
        },
        trace_id,
    )


@router.post("/outbox/replay-dlq", response_model=ApiResponse[dict[str, int]])
async def replay_dead_letter_outbox(
    request: Request,
    context: TenantContext = Depends(require_permissions("tenant.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict[str, int]]:
    """Re-queue all dead_letter outbox_events back to pending."""
    trace_id = getattr(request.state, "correlation_id", "-")
    rows = (
        await db.execute(select(OutboxEvent).where(OutboxEvent.status == "dead_letter"))
    ).scalars().all()
    for row in rows:
        row.status = "pending"
        row.attempts = 0
        row.available_at_utc = datetime.now(UTC)
        row.last_error = None
    await record_audit_event(
        db,
        tenant_id=uuid.UUID(context.tenant_id),
        actor=context.subject,
        resource_type="outbox",
        resource_id="dead_letter",
        action="dlq_replayed",
        correlation_id=trace_id,
        details={"replayed_count": len(rows)},
    )
    await db.commit()
    return ok({"replayed": len(rows)}, trace_id)
