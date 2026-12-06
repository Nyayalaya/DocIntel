"""Tenant management endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.presentation.api.schemas import ApiResponse, ok
from docintel.presentation.api.v1.identity_schemas import (
    PaginatedResponse,
    StatusUpdate,
    TenantCreate,
    TenantOut,
    TenantUpdate,
    UserDetailOut,
)
from docintel.domain.exceptions import ConflictError, ForbiddenError, NotFoundError
from docintel.config.security import TenantContext, require_permissions
from docintel.infrastructure.database.models import Tenant, User, UserTenantAccess, Workspace
from docintel.infrastructure.database.session import get_db_session
from docintel.application.services.identity_service import record_audit_event

router = APIRouter(prefix="/tenants", tags=["Tenants"])


def _to_tenant_out(t: Tenant) -> TenantOut:
    return TenantOut(
        id=t.id,
        code=t.code,
        name=t.name,
        display_name=t.display_name,
        email=t.email,
        contact_number=t.contact_number,
        settings_json=t.settings_json,
        is_active=t.is_active,
        created_at=t.created_at,
        updated_at=t.updated_at,
        created_by=t.created_by,
        updated_by=t.updated_by,
    )


@router.get("", response_model=ApiResponse[PaginatedResponse[TenantOut]])
async def list_tenants(
    request: Request,
    search: str | None = Query(default=None, max_length=120),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    context: TenantContext = Depends(require_permissions("tenant.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[PaginatedResponse[TenantOut]]:
    """List tenants (all for tenant.manage, or only accessible tenants)."""
    trace_id = getattr(request.state, "correlation_id", "-")
    stmt = select(Tenant)
    if not context.has_permission("tenant.manage"):
        stmt = stmt.where(Tenant.id == uuid.UUID(context.tenant_id))

    if is_active is not None:
        stmt = stmt.where(Tenant.is_active == is_active)
    if search:
        pattern = f"%{search.strip().lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Tenant.code).like(pattern),
                func.lower(Tenant.name).like(pattern),
                func.lower(func.coalesce(Tenant.display_name, "")).like(pattern),
            )
        )

    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    rows = (
        await db.execute(
            stmt.order_by(Tenant.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    return ok(
        PaginatedResponse(
            items=[_to_tenant_out(t) for t in rows],
            total=total,
            page=page,
            page_size=page_size,
        ),
        trace_id,
    )


@router.post("", response_model=ApiResponse[TenantOut], status_code=201)
async def create_tenant(
    request: Request,
    body: TenantCreate,
    context: TenantContext = Depends(require_permissions("tenant.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[TenantOut]:
    """Create a new tenant and its default workspace."""
    trace_id = getattr(request.state, "correlation_id", "-")
    code = body.code.strip().lower()
    existing = (
        await db.execute(select(Tenant).where(func.lower(Tenant.code) == code))
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(code="TENANT_EXISTS", message=f"Tenant code '{code}' already exists.")

    tenant = Tenant(
        code=code,
        name=body.name.strip(),
        display_name=body.display_name.strip() if body.display_name else body.name.strip(),
        email=str(body.email).lower() if body.email else None,
        contact_number=body.contact_number,
        settings_json=body.settings_json,
        is_active=True,
        created_by=context.actor_uuid,
        updated_by=context.actor_uuid,
    )
    db.add(tenant)
    await db.flush()

    default_ws = Workspace(
        tenant_id=tenant.id,
        code="default",
        name="Default Workspace",
        description="Initial default workspace",
        is_default=True,
        is_active=True,
        created_by=context.actor_uuid,
        updated_by=context.actor_uuid,
    )
    db.add(default_ws)
    await record_audit_event(
        db,
        tenant_id=tenant.id,
        actor=context.subject,
        resource_type="tenant",
        resource_id=str(tenant.id),
        action="created",
        correlation_id=trace_id,
    )
    await db.commit()
    await db.refresh(tenant)
    return ok(_to_tenant_out(tenant), trace_id)


@router.get("/{tenant_id}", response_model=ApiResponse[TenantOut])
async def get_tenant(
    request: Request,
    tenant_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("tenant.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[TenantOut]:
    """Retrieve tenant details."""
    trace_id = getattr(request.state, "correlation_id", "-")
    if not context.has_permission("tenant.manage") and str(tenant_id) != context.tenant_id:
        raise ForbiddenError()

    tenant = (await db.execute(select(Tenant).where(Tenant.id == tenant_id))).scalar_one_or_none()
    if tenant is None:
        raise NotFoundError(code="TENANT_NOT_FOUND", message="Tenant not found.")
    return ok(_to_tenant_out(tenant), trace_id)


@router.put("/{tenant_id}", response_model=ApiResponse[TenantOut])
async def update_tenant(
    request: Request,
    tenant_id: uuid.UUID,
    body: TenantUpdate,
    context: TenantContext = Depends(require_permissions("tenant.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[TenantOut]:
    """Update tenant metadata and settings."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant = (await db.execute(select(Tenant).where(Tenant.id == tenant_id))).scalar_one_or_none()
    if tenant is None:
        raise NotFoundError(code="TENANT_NOT_FOUND", message="Tenant not found.")

    tenant.name = body.name.strip()
    tenant.display_name = body.display_name.strip() if body.display_name else None
    tenant.email = str(body.email).lower() if body.email else None
    tenant.contact_number = body.contact_number
    tenant.settings_json = body.settings_json
    tenant.updated_by = context.actor_uuid

    await record_audit_event(
        db,
        tenant_id=tenant.id,
        actor=context.subject,
        resource_type="tenant",
        resource_id=str(tenant.id),
        action="updated",
        correlation_id=trace_id,
    )
    await db.commit()
    await db.refresh(tenant)
    return ok(_to_tenant_out(tenant), trace_id)


@router.patch("/{tenant_id}/status", response_model=ApiResponse[TenantOut])
async def update_tenant_status(
    request: Request,
    tenant_id: uuid.UUID,
    body: StatusUpdate,
    context: TenantContext = Depends(require_permissions("tenant.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[TenantOut]:
    """Activate or deactivate a tenant."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant = (await db.execute(select(Tenant).where(Tenant.id == tenant_id))).scalar_one_or_none()
    if tenant is None:
        raise NotFoundError(code="TENANT_NOT_FOUND", message="Tenant not found.")

    tenant.is_active = body.is_active
    tenant.updated_by = context.actor_uuid
    await record_audit_event(
        db,
        tenant_id=tenant.id,
        actor=context.subject,
        resource_type="tenant",
        resource_id=str(tenant.id),
        action="activated" if body.is_active else "deactivated",
        correlation_id=trace_id,
    )
    await db.commit()
    await db.refresh(tenant)
    return ok(_to_tenant_out(tenant), trace_id)


@router.get("/{tenant_id}/users", response_model=ApiResponse[list[UserDetailOut]])
async def list_tenant_users(
    request: Request,
    tenant_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("user.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[list[UserDetailOut]]:
    """List users belonging to a tenant."""
    trace_id = getattr(request.state, "correlation_id", "-")
    if not context.has_permission("tenant.manage") and str(tenant_id) != context.tenant_id:
        raise ForbiddenError()

    stmt = (
        select(User)
        .join(UserTenantAccess, UserTenantAccess.user_id == User.id)
        .where(UserTenantAccess.tenant_id == tenant_id, UserTenantAccess.is_active.is_(True))
        .order_by(User.email.asc())
    )
    users = (await db.execute(stmt)).scalars().all()
    return ok(
        [
            UserDetailOut(
                id=u.id,
                first_name=u.first_name,
                last_name=u.last_name,
                email=u.email,
                is_active=u.is_active,
                email_verified=u.email_verified,
                last_login_at_utc=u.last_login_at_utc,
                created_at=u.created_at,
                updated_at=u.updated_at,
                created_by=u.created_by,
                updated_by=u.updated_by,
            )
            for u in users
        ],
        trace_id,
    )
