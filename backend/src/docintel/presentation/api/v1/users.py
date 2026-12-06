"""Tenant-scoped user management and invitation endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.identity_service import create_action_token, record_audit_event
from docintel.application.services.tenant_policy_service import get_tenant_quotas
from docintel.config.security import (
    TenantContext,
    generate_secure_token,
    hash_password,
    require_permissions,
)
from docintel.domain.exceptions import ConflictError, ForbiddenError, NotFoundError
from docintel.infrastructure.database.models import (
    Role,
    User,
    UserRoleAssignment,
    UserTenantAccess,
    UserWorkspaceAccess,
    Workspace,
)
from docintel.infrastructure.database.session import get_db_session
from docintel.presentation.api.schemas import ApiResponse, ok
from docintel.presentation.api.v1.identity_schemas import (
    MessageOut,
    PaginatedResponse,
    StatusUpdate,
    UserCreate,
    UserDetailOut,
    UserInviteRequest,
    UserRolesAssign,
    UserUpdate,
    UserWorkspacesAssign,
)

router = APIRouter(prefix="/users", tags=["Users"])


async def _build_user_detail(
    db: AsyncSession, user: User, tenant_id: uuid.UUID
) -> UserDetailOut:
    role_rows = (
        await db.execute(
            select(Role.id, Role.code)
            .join(UserRoleAssignment, UserRoleAssignment.role_id == Role.id)
            .where(
                UserRoleAssignment.tenant_id == tenant_id,
                UserRoleAssignment.user_id == user.id,
            )
        )
    ).all()
    ws_ids = list(
        (
            await db.execute(
                select(UserWorkspaceAccess.workspace_id).where(
                    UserWorkspaceAccess.tenant_id == tenant_id,
                    UserWorkspaceAccess.user_id == user.id,
                    UserWorkspaceAccess.is_active.is_(True),
                )
            )
        ).scalars().all()
    )
    return UserDetailOut(
        id=user.id,
        first_name=user.first_name,
        last_name=user.last_name,
        email=user.email,
        is_active=user.is_active,
        email_verified=user.email_verified,
        last_login_at_utc=user.last_login_at_utc,
        created_at=user.created_at,
        updated_at=user.updated_at,
        created_by=user.created_by,
        updated_by=user.updated_by,
        roles=sorted({r[1] for r in role_rows}),
        role_ids=list({r[0] for r in role_rows}),
        workspace_ids=ws_ids,
    )


async def _assign_roles_and_workspaces(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    role_ids: list[uuid.UUID],
    workspace_ids: list[uuid.UUID],
) -> None:
    if role_ids:
        valid_roles = (
            await db.execute(
                select(Role.id).where(
                    Role.id.in_(role_ids),
                    or_(Role.tenant_id.is_(None), Role.tenant_id == tenant_id),
                    Role.is_active.is_(True),
                )
            )
        ).scalars().all()
        for rid in valid_roles:
            db.add(
                UserRoleAssignment(
                    tenant_id=tenant_id,
                    user_id=user_id,
                    role_id=rid,
                    workspace_id=None,
                )
            )

    if workspace_ids:
        valid_ws = (
            await db.execute(
                select(Workspace.id).where(
                    Workspace.id.in_(workspace_ids),
                    Workspace.tenant_id == tenant_id,
                    Workspace.is_active.is_(True),
                )
            )
        ).scalars().all()
        for wid in valid_ws:
            db.add(
                UserWorkspaceAccess(
                    tenant_id=tenant_id,
                    user_id=user_id,
                    workspace_id=wid,
                    is_active=True,
                )
            )


@router.get("", response_model=ApiResponse[PaginatedResponse[UserDetailOut]])
async def list_users(
    request: Request,
    search: str | None = Query(default=None, max_length=120),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    context: TenantContext = Depends(require_permissions("user.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[PaginatedResponse[UserDetailOut]]:
    """List users belonging to the authenticated tenant."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    stmt = (
        select(User)
        .join(UserTenantAccess, UserTenantAccess.user_id == User.id)
        .where(UserTenantAccess.tenant_id == tenant_uuid)
    )
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)
    if search:
        pattern = f"%{search.strip().lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(User.email).like(pattern),
                func.lower(User.first_name).like(pattern),
                func.lower(User.last_name).like(pattern),
            )
        )

    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    users = (
        await db.execute(
            stmt.order_by(User.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    items = [await _build_user_detail(db, u, tenant_uuid) for u in users]
    return ok(
        PaginatedResponse(items=items, total=total, page=page, page_size=page_size),
        trace_id,
    )


@router.post("", response_model=ApiResponse[UserDetailOut], status_code=201)
async def create_user(
    request: Request,
    body: UserCreate,
    context: TenantContext = Depends(require_permissions("user.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[UserDetailOut]:
    """Create a new user (or grant tenant access if already registered)."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    detail = await create_user_for_tenant(
        db, tenant_uuid=tenant_uuid, body=body, context=context, trace_id=trace_id
    )
    return ok(detail, trace_id)


async def create_user_for_tenant(
    db: AsyncSession,
    *,
    tenant_uuid: uuid.UUID,
    body: UserCreate,
    context: TenantContext,
    trace_id: str,
) -> UserDetailOut:
    """Shared helper to create a user and assign tenant, role, and workspace access."""
    if not context.has_permission("tenant.manage"):
        quotas = await get_tenant_quotas(db, tenant_id=tenant_uuid)
        if quotas["remaining_users"] is not None and quotas["remaining_users"] <= 0:
            raise ForbiddenError(
                code="USER_QUOTA_EXCEEDED",
                message=f"User limit ({quotas['max_users']}) reached for this tenant.",
            )
    email = str(body.email).strip().lower()

    existing = (
        await db.execute(select(User).where(func.lower(User.email) == email))
    ).scalar_one_or_none()
    if existing is not None:
        has_access = (
            await db.execute(
                select(UserTenantAccess).where(
                    UserTenantAccess.user_id == existing.id,
                    UserTenantAccess.tenant_id == tenant_uuid,
                )
            )
        ).scalar_one_or_none()
        if has_access is not None:
            raise ConflictError(code="USER_EXISTS", message="User already belongs to this tenant.")
        user = existing
    else:
        user = User(
            first_name=body.first_name.strip(),
            last_name=body.last_name.strip(),
            email=email,
            password_hash=hash_password(body.password),
            is_active=True,
            email_verified=False,
            created_by=context.actor_uuid,
            updated_by=context.actor_uuid,
        )
        db.add(user)
        await db.flush()

    db.add(
        UserTenantAccess(
            user_id=user.id,
            tenant_id=tenant_uuid,
            is_active=True,
            is_default=existing is None,
        )
    )

    workspace_ids = list(body.workspace_ids)
    if not workspace_ids:
        default_ws_id = (
            await db.execute(
                select(Workspace.id).where(
                    Workspace.tenant_id == tenant_uuid,
                    Workspace.is_default.is_(True),
                    Workspace.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        if default_ws_id is not None:
            workspace_ids = [default_ws_id]

    await _assign_roles_and_workspaces(
        db,
        tenant_id=tenant_uuid,
        user_id=user.id,
        role_ids=body.role_ids,
        workspace_ids=workspace_ids,
    )
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="user",
        resource_id=str(user.id),
        action="created",
        correlation_id=trace_id,
    )
    await db.commit()
    await db.refresh(user)
    return await _build_user_detail(db, user, tenant_uuid)


@router.post("/invitations", response_model=ApiResponse[UserDetailOut], status_code=201)
async def invite_user(
    request: Request,
    body: UserInviteRequest,
    context: TenantContext = Depends(require_permissions("user.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[UserDetailOut]:
    """Invite a user to the authenticated tenant with a one-time invitation token."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    email = str(body.email).strip().lower()

    user = (
        await db.execute(select(User).where(func.lower(User.email) == email))
    ).scalar_one_or_none()
    if user is None:
        user = User(
            first_name=body.first_name.strip(),
            last_name=body.last_name.strip(),
            email=email,
            password_hash=hash_password(generate_secure_token(24)),
            is_active=False,
            email_verified=False,
            created_by=context.actor_uuid,
            updated_by=context.actor_uuid,
        )
        db.add(user)
        await db.flush()

    existing_access = (
        await db.execute(
            select(UserTenantAccess).where(
                UserTenantAccess.user_id == user.id,
                UserTenantAccess.tenant_id == tenant_uuid,
            )
        )
    ).scalar_one_or_none()
    if existing_access is None:
        db.add(
            UserTenantAccess(
                user_id=user.id,
                tenant_id=tenant_uuid,
                is_active=True,
                is_default=False,
            )
        )
    else:
        existing_access.is_active = True

    await _assign_roles_and_workspaces(
        db,
        tenant_id=tenant_uuid,
        user_id=user.id,
        role_ids=body.role_ids,
        workspace_ids=body.workspace_ids,
    )
    await create_action_token(
        db,
        user_id=user.id,
        tenant_id=tenant_uuid,
        token_type="invitation",
        ttl_minutes=7 * 24 * 60,
    )
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="user",
        resource_id=str(user.id),
        action="invited",
        correlation_id=trace_id,
    )
    await db.commit()
    await db.refresh(user)
    return ok(await _build_user_detail(db, user, tenant_uuid), trace_id)


@router.get("/{user_id}", response_model=ApiResponse[UserDetailOut])
async def get_user(
    request: Request,
    user_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("user.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[UserDetailOut]:
    """Get tenant-scoped user details."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    user = (
        await db.execute(
            select(User)
            .join(UserTenantAccess, UserTenantAccess.user_id == User.id)
            .where(User.id == user_id, UserTenantAccess.tenant_id == tenant_uuid)
        )
    ).scalar_one_or_none()
    if user is None:
        raise NotFoundError(code="USER_NOT_FOUND", message="User not found in this tenant.")
    return ok(await _build_user_detail(db, user, tenant_uuid), trace_id)


@router.put("/{user_id}", response_model=ApiResponse[UserDetailOut])
async def update_user(
    request: Request,
    user_id: uuid.UUID,
    body: UserUpdate,
    context: TenantContext = Depends(require_permissions("user.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[UserDetailOut]:
    """Update user profile within the tenant."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    user = (
        await db.execute(
            select(User)
            .join(UserTenantAccess, UserTenantAccess.user_id == User.id)
            .where(User.id == user_id, UserTenantAccess.tenant_id == tenant_uuid)
        )
    ).scalar_one_or_none()
    if user is None:
        raise NotFoundError(code="USER_NOT_FOUND", message="User not found in this tenant.")

    user.first_name = body.first_name.strip()
    user.last_name = body.last_name.strip()
    user.updated_by = context.actor_uuid
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="user",
        resource_id=str(user.id),
        action="updated",
        correlation_id=trace_id,
    )
    await db.commit()
    await db.refresh(user)
    return ok(await _build_user_detail(db, user, tenant_uuid), trace_id)


@router.patch("/{user_id}/status", response_model=ApiResponse[UserDetailOut])
async def update_user_status(
    request: Request,
    user_id: uuid.UUID,
    body: StatusUpdate,
    context: TenantContext = Depends(require_permissions("user.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[UserDetailOut]:
    """Activate or deactivate user's access in the authenticated tenant."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    access = (
        await db.execute(
            select(UserTenantAccess).where(
                UserTenantAccess.user_id == user_id,
                UserTenantAccess.tenant_id == tenant_uuid,
            )
        )
    ).scalar_one_or_none()
    if access is None:
        raise NotFoundError(code="USER_NOT_FOUND", message="User not found in this tenant.")

    access.is_active = body.is_active
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one()
    user.is_active = body.is_active
    user.updated_by = context.actor_uuid
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="user",
        resource_id=str(user.id),
        action="activated" if body.is_active else "deactivated",
        correlation_id=trace_id,
    )
    await db.commit()
    await db.refresh(user)
    return ok(await _build_user_detail(db, user, tenant_uuid), trace_id)


@router.put("/{user_id}/roles", response_model=ApiResponse[MessageOut])
async def assign_user_roles(
    request: Request,
    user_id: uuid.UUID,
    body: UserRolesAssign,
    context: TenantContext = Depends(require_permissions("user.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[MessageOut]:
    """Replace role assignments for a user in the authenticated tenant."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    access = (
        await db.execute(
            select(UserTenantAccess).where(
                UserTenantAccess.user_id == user_id,
                UserTenantAccess.tenant_id == tenant_uuid,
            )
        )
    ).scalar_one_or_none()
    if access is None:
        raise NotFoundError(code="USER_NOT_FOUND", message="User not found in this tenant.")

    existing = (
        await db.execute(
            select(UserRoleAssignment).where(
                UserRoleAssignment.tenant_id == tenant_uuid,
                UserRoleAssignment.user_id == user_id,
                UserRoleAssignment.workspace_id == body.workspace_id,
            )
        )
    ).scalars().all()
    for row in existing:
        await db.delete(row)

    valid_roles = (
        await db.execute(
            select(Role.id).where(
                Role.id.in_(body.role_ids),
                or_(Role.tenant_id.is_(None), Role.tenant_id == tenant_uuid),
                Role.is_active.is_(True),
            )
        )
    ).scalars().all()
    for rid in valid_roles:
        db.add(
            UserRoleAssignment(
                tenant_id=tenant_uuid,
                user_id=user_id,
                role_id=rid,
                workspace_id=body.workspace_id,
            )
        )
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="user",
        resource_id=str(user_id),
        action="roles_updated",
        correlation_id=trace_id,
    )
    await db.commit()
    return ok(MessageOut(message="User roles updated."), trace_id)


@router.put("/{user_id}/workspaces", response_model=ApiResponse[MessageOut])
async def assign_user_workspaces(
    request: Request,
    user_id: uuid.UUID,
    body: UserWorkspacesAssign,
    context: TenantContext = Depends(require_permissions("user.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[MessageOut]:
    """Replace workspace access for a user in the authenticated tenant."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    access = (
        await db.execute(
            select(UserTenantAccess).where(
                UserTenantAccess.user_id == user_id,
                UserTenantAccess.tenant_id == tenant_uuid,
            )
        )
    ).scalar_one_or_none()
    if access is None:
        raise NotFoundError(code="USER_NOT_FOUND", message="User not found in this tenant.")

    valid_ws = set(
        (
            await db.execute(
                select(Workspace.id).where(
                    Workspace.id.in_(body.workspace_ids),
                    Workspace.tenant_id == tenant_uuid,
                    Workspace.is_active.is_(True),
                )
            )
        ).scalars().all()
    )
    existing = (
        await db.execute(
            select(UserWorkspaceAccess).where(
                UserWorkspaceAccess.tenant_id == tenant_uuid,
                UserWorkspaceAccess.user_id == user_id,
            )
        )
    ).scalars().all()
    by_ws = {r.workspace_id: r for r in existing}
    for wid, row in by_ws.items():
        row.is_active = wid in valid_ws
    for wid in valid_ws:
        if wid not in by_ws:
            db.add(
                UserWorkspaceAccess(
                    tenant_id=tenant_uuid,
                    user_id=user_id,
                    workspace_id=wid,
                    is_active=True,
                )
            )
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="user",
        resource_id=str(user_id),
        action="workspaces_updated",
        correlation_id=trace_id,
    )
    await db.commit()
    return ok(MessageOut(message="User workspace access updated."), trace_id)
