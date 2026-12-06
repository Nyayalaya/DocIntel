"""Tenant management endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.identity_service import record_audit_event
from docintel.application.services.tenant_policy_service import (
    get_tenant_features,
    get_tenant_kb_policy,
    get_tenant_quotas,
    update_tenant_features,
    update_tenant_kb_policy,
    update_tenant_quotas,
)
from docintel.config.security import TenantContext, hash_password, require_permissions
from docintel.config.settings import Settings, get_settings
from docintel.domain.exceptions import ConflictError, ForbiddenError, NotFoundError
from docintel.infrastructure.database.models import (
    Role,
    Tenant,
    User,
    UserRoleAssignment,
    UserTenantAccess,
    UserWorkspaceAccess,
    Workspace,
)
from docintel.infrastructure.database.session import get_db_session
from docintel.presentation.api.schemas import ApiResponse, ok
from docintel.presentation.api.v1.identity_schemas import (
    PaginatedResponse,
    StatusUpdate,
    TenantCreate,
    TenantOut,
    TenantUpdate,
    UserCreate,
    UserDetailOut,
    WorkspaceOut,
)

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


async def _provision_or_update_tenant_owner(
    db: AsyncSession,
    *,
    tenant: Tenant,
    default_workspace_id: uuid.UUID | None,
    owner_name: str | None,
    owner_password: str | None,
    actor_uuid: uuid.UUID | None,
) -> None:
    """Create or update the Tenant Owner login account with tenant_admin permissions."""
    if not (tenant.email and owner_password):
        return
    email = tenant.email.strip().lower()
    existing_user = (
        await db.execute(select(User).where(func.lower(User.email) == email))
    ).scalar_one_or_none()
    if existing_user is not None:
        existing_user.password_hash = hash_password(owner_password)
        existing_user.is_active = True
        existing_user.updated_by = actor_uuid
        user = existing_user
    else:
        parts = (owner_name or tenant.name).strip().split(None, 1)
        first_name = parts[0][:100] if parts else "Tenant"
        last_name = parts[1][:100] if len(parts) > 1 else "Admin"
        user = User(
            first_name=first_name,
            last_name=last_name,
            email=email,
            password_hash=hash_password(owner_password),
            is_active=True,
            email_verified=True,
            created_by=actor_uuid,
            updated_by=actor_uuid,
        )
        db.add(user)
        await db.flush()

    has_tenant = (
        await db.execute(
            select(UserTenantAccess).where(
                UserTenantAccess.user_id == user.id,
                UserTenantAccess.tenant_id == tenant.id,
            )
        )
    ).scalar_one_or_none()
    if has_tenant is None:
        db.add(
            UserTenantAccess(
                user_id=user.id,
                tenant_id=tenant.id,
                is_active=True,
                is_default=True,
            )
        )

    if default_workspace_id is not None:
        has_ws = (
            await db.execute(
                select(UserWorkspaceAccess).where(
                    UserWorkspaceAccess.user_id == user.id,
                    UserWorkspaceAccess.workspace_id == default_workspace_id,
                )
            )
        ).scalar_one_or_none()
        if has_ws is None:
            db.add(
                UserWorkspaceAccess(
                    tenant_id=tenant.id,
                    user_id=user.id,
                    workspace_id=default_workspace_id,
                    is_active=True,
                )
            )

    tenant_admin_role = (
        await db.execute(select(Role).where(Role.code == "tenant_admin", Role.is_active.is_(True)))
    ).scalar_one_or_none()
    if tenant_admin_role is not None:
        has_role = (
            await db.execute(
                select(UserRoleAssignment).where(
                    UserRoleAssignment.tenant_id == tenant.id,
                    UserRoleAssignment.user_id == user.id,
                    UserRoleAssignment.role_id == tenant_admin_role.id,
                )
            )
        ).scalar_one_or_none()
        if has_role is None:
            db.add(
                UserRoleAssignment(
                    tenant_id=tenant.id,
                    user_id=user.id,
                    role_id=tenant_admin_role.id,
                    workspace_id=None,
                )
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

    settings_payload = dict(body.settings_json or {})
    if body.owner_name:
        settings_payload["owner_name"] = body.owner_name.strip()

    tenant = Tenant(
        code=code,
        name=body.name.strip(),
        display_name=body.display_name.strip() if body.display_name else body.name.strip(),
        email=str(body.email).lower() if body.email else None,
        contact_number=body.contact_number,
        settings_json=settings_payload or None,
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
    await db.flush()
    await _provision_or_update_tenant_owner(
        db,
        tenant=tenant,
        default_workspace_id=default_ws.id,
        owner_name=body.owner_name or str(settings_payload.get("owner_name") or ""),
        owner_password=body.owner_password,
        actor_uuid=context.actor_uuid,
    )
    if context.actor_uuid is not None:
        db.add(
            UserTenantAccess(
                user_id=context.actor_uuid,
                tenant_id=tenant.id,
                is_active=True,
                is_default=False,
            )
        )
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

    settings_payload = dict(body.settings_json if body.settings_json is not None else (tenant.settings_json or {}))
    if body.owner_name is not None:
        settings_payload["owner_name"] = body.owner_name.strip() or None

    tenant.name = body.name.strip()
    tenant.display_name = body.display_name.strip() if body.display_name else None
    tenant.email = str(body.email).lower() if body.email else None
    tenant.contact_number = body.contact_number
    tenant.settings_json = settings_payload or None
    tenant.updated_by = context.actor_uuid

    if body.owner_password:
        default_ws_id = (
            await db.execute(
                select(Workspace.id).where(
                    Workspace.tenant_id == tenant.id, Workspace.is_default.is_(True)
                )
            )
        ).scalar_one_or_none()
        await _provision_or_update_tenant_owner(
            db,
            tenant=tenant,
            default_workspace_id=default_ws_id,
            owner_name=body.owner_name or str(settings_payload.get("owner_name") or ""),
            owner_password=body.owner_password,
            actor_uuid=context.actor_uuid,
        )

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


@router.delete("/{tenant_id}", response_model=ApiResponse[dict[str, str]])
async def delete_tenant(
    request: Request,
    tenant_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("tenant.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict[str, str]]:
    """Delete a tenant and its cascading records from the database."""
    trace_id = getattr(request.state, "correlation_id", "-")
    if str(tenant_id) == context.tenant_id:
        raise ForbiddenError(message="Cannot delete the currently active tenant.")
    tenant = (await db.execute(select(Tenant).where(Tenant.id == tenant_id))).scalar_one_or_none()
    if tenant is None:
        raise NotFoundError(code="TENANT_NOT_FOUND", message="Tenant not found.")
    await db.delete(tenant)
    await db.commit()
    return ok({"deleted": str(tenant_id)}, trace_id)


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


@router.post("/{tenant_id}/users", response_model=ApiResponse[UserDetailOut], status_code=201)
async def create_tenant_user(
    request: Request,
    tenant_id: uuid.UUID,
    body: UserCreate,
    context: TenantContext = Depends(require_permissions("user.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[UserDetailOut]:
    """Create a user directly inside a specific tenant (used by Admin Tenants popup)."""
    from docintel.presentation.api.v1.users import create_user_for_tenant

    trace_id = getattr(request.state, "correlation_id", "-")
    if not context.has_permission("tenant.manage") and str(tenant_id) != context.tenant_id:
        raise ForbiddenError()
    detail = await create_user_for_tenant(
        db, tenant_uuid=tenant_id, body=body, context=context, trace_id=trace_id
    )
    return ok(detail, trace_id)


@router.get("/{tenant_id}/workspaces", response_model=ApiResponse[list[WorkspaceOut]])
async def list_tenant_workspaces(
    request: Request,
    tenant_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("workspace.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[list[WorkspaceOut]]:
    """List workspaces belonging to a specific tenant."""
    trace_id = getattr(request.state, "correlation_id", "-")
    if not context.has_permission("tenant.manage") and str(tenant_id) != context.tenant_id:
        raise ForbiddenError()
    rows = (
        await db.execute(
            select(Workspace)
            .where(Workspace.tenant_id == tenant_id, Workspace.is_active.is_(True))
            .order_by(Workspace.is_default.desc(), Workspace.name.asc())
        )
    ).scalars().all()
    if not rows:
        default_ws = Workspace(
            tenant_id=tenant_id,
            code="default",
            name="Default Workspace",
            description="Initial default workspace",
            is_default=True,
            is_active=True,
            created_by=context.actor_uuid,
            updated_by=context.actor_uuid,
        )
        db.add(default_ws)
        await db.commit()
        await db.refresh(default_ws)
        rows = [default_ws]
    return ok(
        [
            WorkspaceOut(
                id=w.id,
                tenant_id=w.tenant_id,
                code=w.code,
                name=w.name,
                description=w.description,
                is_default=w.is_default,
                settings_json=w.settings_json,
                is_active=w.is_active,
                created_at=w.created_at,
                updated_at=w.updated_at,
                created_by=w.created_by,
                updated_by=w.updated_by,
            )
            for w in rows
        ],
        trace_id,
    )


class TenantKbConfigIn(BaseModel):
    enabled: bool = True
    auto_index_on_ingest: bool = True
    llm_provider: str | None = None
    top_k_default: int = Field(default=6, ge=1, le=20)


@router.get("/me/knowledge-base-config", response_model=ApiResponse[dict])
async def get_my_kb_config(
    request: Request,
    context: TenantContext = Depends(require_permissions("document.read")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict]:
    """Get Knowledge Base / RAG configuration for the authenticated tenant."""
    trace_id = getattr(request.state, "correlation_id", "-")
    cfg = await get_tenant_kb_policy(db, tenant_id=context.tenant_id, settings=settings)
    return ok(cfg, trace_id)


@router.put("/me/knowledge-base-config", response_model=ApiResponse[dict])
async def update_my_kb_config(
    request: Request,
    body: TenantKbConfigIn,
    context: TenantContext = Depends(require_permissions("settings.manage")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict]:
    """Update Knowledge Base / RAG configuration for the authenticated tenant."""
    trace_id = getattr(request.state, "correlation_id", "-")
    cfg = await update_tenant_kb_policy(
        db,
        context=context,
        settings=settings,
        enabled=body.enabled,
        auto_index_on_ingest=body.auto_index_on_ingest,
        llm_provider=body.llm_provider,
        top_k_default=body.top_k_default,
        correlation_id=trace_id,
    )
    return ok(cfg, trace_id)


@router.get("/{tenant_id}/knowledge-base-config", response_model=ApiResponse[dict])
async def get_tenant_kb_config_by_id(
    request: Request,
    tenant_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("tenant.read")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict]:
    """Get Knowledge Base config for a specific tenant (admin or own tenant)."""
    trace_id = getattr(request.state, "correlation_id", "-")
    if not context.has_permission("tenant.manage") and str(tenant_id) != context.tenant_id:
        raise ForbiddenError()
    cfg = await get_tenant_kb_policy(db, tenant_id=tenant_id, settings=settings)
    return ok(cfg, trace_id)


@router.put("/{tenant_id}/knowledge-base-config", response_model=ApiResponse[dict])
async def update_tenant_kb_config_by_id(
    request: Request,
    tenant_id: uuid.UUID,
    body: TenantKbConfigIn,
    context: TenantContext = Depends(require_permissions("settings.manage")),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict]:
    """Update Knowledge Base config for a specific tenant."""
    trace_id = getattr(request.state, "correlation_id", "-")
    if not context.has_permission("tenant.manage") and str(tenant_id) != context.tenant_id:
        raise ForbiddenError()
    scoped_ctx = TenantContext(
        subject=context.subject,
        tenant_id=str(tenant_id),
        workspace_id=context.workspace_id,
        roles=context.roles,
        permissions=context.permissions,
    )
    cfg = await update_tenant_kb_policy(
        db,
        context=scoped_ctx,
        settings=settings,
        enabled=body.enabled,
        auto_index_on_ingest=body.auto_index_on_ingest,
        llm_provider=body.llm_provider,
        top_k_default=body.top_k_default,
        correlation_id=trace_id,
    )
    return ok(cfg, trace_id)


class TenantFeaturesUpdateIn(BaseModel):
    features: dict[str, bool]


@router.get("/{tenant_id}/features", response_model=ApiResponse[list[dict]])
async def get_tenant_feature_flags(
    request: Request,
    tenant_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("tenant.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[list[dict]]:
    """Get feature flag matrix for a tenant."""
    trace_id = getattr(request.state, "correlation_id", "-")
    if not context.has_permission("tenant.manage") and str(tenant_id) != context.tenant_id:
        raise ForbiddenError()
    rows = await get_tenant_features(db, tenant_id=tenant_id)
    return ok(rows, trace_id)


@router.put("/{tenant_id}/features", response_model=ApiResponse[list[dict]])
async def update_tenant_feature_flags(
    request: Request,
    tenant_id: uuid.UUID,
    body: TenantFeaturesUpdateIn,
    context: TenantContext = Depends(require_permissions("tenant.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[list[dict]]:
    """Enable or disable platform features for a specific tenant (Platform Admin only)."""
    trace_id = getattr(request.state, "correlation_id", "-")
    rows = await update_tenant_features(
        db,
        context=context,
        tenant_id=tenant_id,
        features=body.features,
        correlation_id=trace_id,
    )
    return ok(rows, trace_id)


class TenantQuotasUpdateIn(BaseModel):
    max_users: int | None = Field(default=None, ge=1, le=100000)


@router.get("/me/quotas", response_model=ApiResponse[dict])
async def get_my_tenant_quotas(
    request: Request,
    context: TenantContext = Depends(require_permissions("document.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict]:
    """Get active tenant quotas and current usage."""
    trace_id = getattr(request.state, "correlation_id", "-")
    return ok(await get_tenant_quotas(db, tenant_id=context.tenant_id), trace_id)


@router.get("/{tenant_id}/quotas", response_model=ApiResponse[dict])
async def get_tenant_quotas_by_id(
    request: Request,
    tenant_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("tenant.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict]:
    """Get quotas and usage for a specific tenant."""
    trace_id = getattr(request.state, "correlation_id", "-")
    if not context.has_permission("tenant.manage") and str(tenant_id) != context.tenant_id:
        raise ForbiddenError()
    return ok(await get_tenant_quotas(db, tenant_id=tenant_id), trace_id)


@router.put("/{tenant_id}/quotas", response_model=ApiResponse[dict])
async def update_tenant_quotas_by_id(
    request: Request,
    tenant_id: uuid.UUID,
    body: TenantQuotasUpdateIn,
    context: TenantContext = Depends(require_permissions("tenant.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict]:
    """Set tenant quota limits (Platform Admin only)."""
    trace_id = getattr(request.state, "correlation_id", "-")
    res = await update_tenant_quotas(
        db,
        context=context,
        tenant_id=tenant_id,
        max_users=body.max_users,
        correlation_id=trace_id,
    )
    return ok(res, trace_id)
