"""Dynamic role and permission management endpoints."""

import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.identity_service import record_audit_event
from docintel.application.services.tenant_policy_service import get_enabled_feature_keys
from docintel.config.security import TenantContext, require_permissions
from docintel.domain.exceptions import ConflictError, ForbiddenError, NotFoundError
from docintel.infrastructure.database.models import Permission, Role, RolePermission
from docintel.infrastructure.database.session import get_db_session
from docintel.presentation.api.schemas import ApiResponse, ok
from docintel.presentation.api.v1.identity_schemas import (
    PermissionOut,
    RoleCreate,
    RoleOut,
    RolePermissionsAssign,
    RoleUpdate,
)

router = APIRouter(tags=["Roles & Permissions"])


async def _to_role_out(db: AsyncSession, role: Role) -> RoleOut:
    perms = (
        await db.execute(
            select(Permission)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == role.id)
            .order_by(Permission.category.asc(), Permission.code.asc())
        )
    ).scalars().all()
    return RoleOut(
        id=role.id,
        tenant_id=role.tenant_id,
        code=role.code,
        name=role.name,
        description=role.description,
        is_system=role.is_system,
        is_active=role.is_active,
        permissions=[
            PermissionOut(
                id=p.id,
                code=p.code,
                name=p.name,
                category=p.category,
                description=p.description,
            )
            for p in perms
        ],
    )


@router.get("/permissions", response_model=ApiResponse[list[PermissionOut]])
async def list_permissions(
    request: Request,
    context: TenantContext = Depends(require_permissions("role.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[list[PermissionOut]]:
    """List permissions dynamically filtered by features enabled for the caller's tenant."""
    trace_id = getattr(request.state, "correlation_id", "-")
    rows = (
        await db.execute(select(Permission).order_by(Permission.category.asc(), Permission.code.asc()))
    ).scalars().all()
    if not context.has_permission("tenant.manage"):
        enabled_features = await get_enabled_feature_keys(db, tenant_id=context.tenant_id)
        rows = [p for p in rows if p.feature_key is None or p.feature_key in enabled_features]
    return ok(
        [
            PermissionOut(
                id=p.id,
                code=p.code,
                name=p.name,
                category=p.category,
                description=p.description,
            )
            for p in rows
        ],
        trace_id,
    )


@router.get("/roles", response_model=ApiResponse[list[RoleOut]])
async def list_roles(
    request: Request,
    context: TenantContext = Depends(require_permissions("role.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[list[RoleOut]]:
    """List system template roles and tenant-specific roles."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    roles = (
        await db.execute(
            select(Role)
            .where(or_(Role.tenant_id.is_(None), Role.tenant_id == tenant_uuid))
            .order_by(Role.is_system.desc(), Role.name.asc())
        )
    ).scalars().all()
    return ok([await _to_role_out(db, r) for r in roles], trace_id)


@router.post("/roles", response_model=ApiResponse[RoleOut], status_code=201)
async def create_role(
    request: Request,
    body: RoleCreate,
    context: TenantContext = Depends(require_permissions("role.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[RoleOut]:
    """Create a custom role scoped to the authenticated tenant."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    code = body.code.strip().lower()

    existing = (
        await db.execute(
            select(Role).where(
                or_(Role.tenant_id.is_(None), Role.tenant_id == tenant_uuid),
                func.lower(Role.code) == code,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(code="ROLE_EXISTS", message=f"Role code '{code}' already exists.")

    role = Role(
        tenant_id=tenant_uuid,
        code=code,
        name=body.name.strip(),
        description=body.description,
        is_system=False,
        is_active=True,
        created_by=context.actor_uuid,
        updated_by=context.actor_uuid,
    )
    db.add(role)
    await db.flush()

    if body.permission_ids:
        perms = (
            await db.execute(select(Permission).where(Permission.id.in_(body.permission_ids)))
        ).scalars().all()
        if not context.has_permission("tenant.manage"):
            enabled_features = await get_enabled_feature_keys(db, tenant_id=context.tenant_id)
            disallowed = [
                p.code for p in perms if p.feature_key is not None and p.feature_key not in enabled_features
            ]
            if disallowed:
                raise ForbiddenError(
                    code="FEATURE_NOT_ENABLED",
                    message=f"Cannot assign permissions for disabled features: {', '.join(disallowed)}",
                )
        for p in perms:
            db.add(RolePermission(role_id=role.id, permission_id=p.id))

    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="role",
        resource_id=str(role.id),
        action="created",
        correlation_id=trace_id,
    )
    await db.commit()
    await db.refresh(role)
    return ok(await _to_role_out(db, role), trace_id)


@router.put("/roles/{role_id}", response_model=ApiResponse[RoleOut])
async def update_role(
    request: Request,
    role_id: uuid.UUID,
    body: RoleUpdate,
    context: TenantContext = Depends(require_permissions("role.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[RoleOut]:
    """Update a tenant-owned role."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    role = (await db.execute(select(Role).where(Role.id == role_id))).scalar_one_or_none()
    if role is None:
        raise NotFoundError(code="ROLE_NOT_FOUND", message="Role not found.")
    if role.tenant_id is not None and role.tenant_id != tenant_uuid:
        raise ForbiddenError()
    if role.is_system and not context.has_permission("tenant.manage"):
        raise ForbiddenError(code="FORBIDDEN", message="Only platform administrators can modify system roles.")

    role.name = body.name.strip()
    role.description = body.description
    role.is_active = body.is_active
    role.updated_by = context.actor_uuid

    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="role",
        resource_id=str(role.id),
        action="updated",
        correlation_id=trace_id,
    )
    await db.commit()
    await db.refresh(role)
    return ok(await _to_role_out(db, role), trace_id)


@router.put("/roles/{role_id}/permissions", response_model=ApiResponse[RoleOut])
async def assign_role_permissions(
    request: Request,
    role_id: uuid.UUID,
    body: RolePermissionsAssign,
    context: TenantContext = Depends(require_permissions("role.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[RoleOut]:
    """Replace permissions assigned to a role."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    role = (await db.execute(select(Role).where(Role.id == role_id))).scalar_one_or_none()
    if role is None:
        raise NotFoundError(code="ROLE_NOT_FOUND", message="Role not found.")
    if role.tenant_id is not None and role.tenant_id != tenant_uuid:
        raise ForbiddenError()
    if role.is_system and not context.has_permission("tenant.manage"):
        raise ForbiddenError(code="FORBIDDEN", message="Only platform administrators can modify system roles.")

    existing = (
        await db.execute(select(RolePermission).where(RolePermission.role_id == role.id))
    ).scalars().all()
    for row in existing:
        await db.delete(row)

    if body.permission_ids:
        perms = (
            await db.execute(select(Permission).where(Permission.id.in_(body.permission_ids)))
        ).scalars().all()
        if not context.has_permission("tenant.manage"):
            enabled_features = await get_enabled_feature_keys(db, tenant_id=context.tenant_id)
            disallowed = [
                p.code for p in perms if p.feature_key is not None and p.feature_key not in enabled_features
            ]
            if disallowed:
                raise ForbiddenError(
                    code="FEATURE_NOT_ENABLED",
                    message=f"Cannot assign permissions for disabled features: {', '.join(disallowed)}",
                )
        for p in perms:
            db.add(RolePermission(role_id=role.id, permission_id=p.id))

    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="role",
        resource_id=str(role.id),
        action="permissions_updated",
        correlation_id=trace_id,
    )
    await db.commit()
    return ok(await _to_role_out(db, role), trace_id)
