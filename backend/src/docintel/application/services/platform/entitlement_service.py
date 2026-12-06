"""Hierarchical feature entitlement, subscription plan, and API usage services."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.identity_service import record_audit_event
from docintel.domain.exceptions import ConflictError, NotFoundError
from docintel.domain.value_objects.tenant_context import TenantContext
from docintel.infrastructure.database.models.platform import (
    ApiUsageEvent,
    Feature,
    PlanFeature,
    SubscriptionPlan,
    TenantSubscription,
)
from docintel.infrastructure.database.models.tenancy import Tenant


async def evaluate_feature_hierarchy(
    db: AsyncSession,
    *,
    tenant_id: str | uuid.UUID,
    feature_code: str,
) -> bool:
    """Evaluate Parent -> Child -> Sub-Feature entitlement + Subscription Plan + Tenant override."""
    tenant_uuid = uuid.UUID(str(tenant_id))
    all_features = {
        f.code: f for f in (await db.execute(select(Feature))).scalars().all()
    }
    by_id = {f.id: f for f in all_features.values()}
    target = all_features.get(feature_code)
    if target is None:
        return False

    # Walk parent chain: if any ancestor is globally disabled, deny immediately
    cursor: Feature | None = target
    chain_codes: list[str] = []
    while cursor is not None:
        if cursor.status != "active":
            return False
        chain_codes.append(cursor.code)
        cursor = by_id.get(cursor.parent_id) if cursor.parent_id else None

    tenant = (await db.execute(select(Tenant).where(Tenant.id == tenant_uuid))).scalar_one_or_none()
    if tenant is None or not tenant.is_active:
        return False
    overrides = (tenant.settings_json or {}).get("features") or {}

    sub = (
        await db.execute(
            select(TenantSubscription).where(TenantSubscription.tenant_id == tenant_uuid)
        )
    ).scalar_one_or_none()
    if sub is not None and sub.status == "suspended":
        return False

    plan_enabled_codes: set[str] | None = None
    if sub is not None:
        pf_rows = (
            await db.execute(
                select(Feature.code)
                .join(PlanFeature, PlanFeature.feature_id == Feature.id)
                .where(PlanFeature.plan_id == sub.plan_id, PlanFeature.is_enabled.is_(True))
            )
        ).scalars().all()
        plan_enabled_codes = set(pf_rows)

    for code in chain_codes:
        if code in overrides:
            if not bool(overrides[code]):
                return False
        elif plan_enabled_codes is not None:
            if code not in plan_enabled_codes:
                return False
        elif not all_features[code].default_enabled:
            return False
    return True


async def list_features(db: AsyncSession) -> list[Feature]:
    rows = (
        await db.execute(select(Feature).order_by(Feature.sort_order.asc(), Feature.code.asc()))
    ).scalars().all()
    return list(rows)


async def create_feature(
    db: AsyncSession,
    *,
    context: TenantContext,
    code: str,
    name: str,
    category: str,
    description: str | None = None,
    icon: str | None = None,
    route: str | None = None,
    parent_id: uuid.UUID | None = None,
    default_enabled: bool = False,
    default_quota_json: dict[str, Any] | None = None,
    correlation_id: str = "-",
) -> Feature:
    clean_code = code.strip().lower()
    existing = (
        await db.execute(select(Feature).where(Feature.code == clean_code))
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(code="FEATURE_EXISTS", message=f"Feature '{clean_code}' already exists.")
    row = Feature(
        code=clean_code,
        name=name.strip(),
        category=category.strip(),
        description=description,
        icon=icon,
        route=route,
        parent_id=parent_id,
        default_enabled=default_enabled,
        default_quota_json=default_quota_json,
    )
    db.add(row)
    await db.flush()
    await record_audit_event(
        db,
        tenant_id=uuid.UUID(context.tenant_id),
        actor=context.subject,
        resource_type="feature",
        resource_id=str(row.id),
        action="created",
        correlation_id=correlation_id,
        details={"code": clean_code},
    )
    await db.commit()
    await db.refresh(row)
    return row


async def list_plans(db: AsyncSession) -> list[dict[str, Any]]:
    plans = (
        await db.execute(select(SubscriptionPlan).order_by(SubscriptionPlan.tier_order.asc()))
    ).scalars().all()
    out: list[dict[str, Any]] = []
    for p in plans:
        f_codes = list(
            (
                await db.execute(
                    select(Feature.code)
                    .join(PlanFeature, PlanFeature.feature_id == Feature.id)
                    .where(PlanFeature.plan_id == p.id, PlanFeature.is_enabled.is_(True))
                )
            ).scalars().all()
        )
        out.append(
            {
                "id": p.id,
                "code": p.code,
                "name": p.name,
                "description": p.description,
                "tier_order": p.tier_order,
                "status": p.status,
                "limits_json": p.limits_json or {},
                "security_policy_json": p.security_policy_json or {},
                "enabled_features": f_codes,
            }
        )
    return out


async def clone_plan(
    db: AsyncSession,
    *,
    context: TenantContext,
    plan_id: uuid.UUID,
    new_code: str,
    new_name: str,
    correlation_id: str = "-",
) -> SubscriptionPlan:
    src = (
        await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.id == plan_id))
    ).scalar_one_or_none()
    if src is None:
        raise NotFoundError(code="PLAN_NOT_FOUND", message="Subscription plan not found.")
    cloned = SubscriptionPlan(
        code=new_code.strip().lower(),
        name=new_name.strip(),
        description=src.description,
        tier_order=src.tier_order + 1,
        status="active",
        limits_json=dict(src.limits_json or {}),
        security_policy_json=dict(src.security_policy_json or {}),
    )
    db.add(cloned)
    await db.flush()
    src_pfs = (
        await db.execute(select(PlanFeature).where(PlanFeature.plan_id == src.id))
    ).scalars().all()
    for pf in src_pfs:
        db.add(
            PlanFeature(
                plan_id=cloned.id,
                feature_id=pf.feature_id,
                is_enabled=pf.is_enabled,
                quota_override_json=pf.quota_override_json,
            )
        )
    await record_audit_event(
        db,
        tenant_id=uuid.UUID(context.tenant_id),
        actor=context.subject,
        resource_type="subscription_plan",
        resource_id=str(cloned.id),
        action="cloned",
        correlation_id=correlation_id,
        details={"source_plan_id": str(src.id), "new_code": cloned.code},
    )
    await db.commit()
    await db.refresh(cloned)
    return cloned


async def assign_tenant_subscription(
    db: AsyncSession,
    *,
    context: TenantContext,
    tenant_id: uuid.UUID,
    plan_id: uuid.UUID,
    status: str = "active",
    custom_limits_json: dict[str, Any] | None = None,
    correlation_id: str = "-",
) -> TenantSubscription:
    plan = (
        await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.id == plan_id))
    ).scalar_one_or_none()
    if plan is None:
        raise NotFoundError(code="PLAN_NOT_FOUND", message="Subscription plan not found.")
    sub = (
        await db.execute(
            select(TenantSubscription).where(TenantSubscription.tenant_id == tenant_id)
        )
    ).scalar_one_or_none()
    if sub is None:
        sub = TenantSubscription(
            tenant_id=tenant_id,
            plan_id=plan.id,
            status=status,
            custom_limits_json=custom_limits_json,
        )
        db.add(sub)
    else:
        sub.plan_id = plan.id
        sub.status = status
        sub.custom_limits_json = custom_limits_json
    await record_audit_event(
        db,
        tenant_id=tenant_id,
        actor=context.subject,
        resource_type="tenant_subscription",
        resource_id=str(tenant_id),
        action="subscription_updated",
        correlation_id=correlation_id,
        details={"plan_code": plan.code, "status": status},
    )
    await db.commit()
    await db.refresh(sub)
    return sub


async def get_api_usage_summary(
    db: AsyncSession, *, tenant_id: uuid.UUID | None = None
) -> dict[str, Any]:
    """Aggregate API request counts, error counts, avg latency, and bytes consumed."""
    stmt = select(
        func.count(ApiUsageEvent.id),
        func.coalesce(func.avg(ApiUsageEvent.latency_ms), 0),
        func.coalesce(func.sum(ApiUsageEvent.bytes_in + ApiUsageEvent.bytes_out), 0),
        func.coalesce(func.sum(ApiUsageEvent.tokens_used), 0),
    )
    err_stmt = select(func.count(ApiUsageEvent.id)).where(ApiUsageEvent.status_code >= 400)
    if tenant_id is not None:
        stmt = stmt.where(ApiUsageEvent.tenant_id == tenant_id)
        err_stmt = err_stmt.where(ApiUsageEvent.tenant_id == tenant_id)
    row = (await db.execute(stmt)).one()
    errors = int((await db.execute(err_stmt)).scalar_one() or 0)
    total = int(row[0] or 0)
    return {
        "total_requests": total,
        "error_count": errors,
        "success_rate": round(((total - errors) / total) * 100, 2) if total else 100.0,
        "avg_latency_ms": round(float(row[1] or 0.0), 2),
        "total_bytes": int(row[2] or 0),
        "total_tokens": int(row[3] or 0),
    }
