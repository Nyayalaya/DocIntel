"""Tenant-scoped workspace management endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.presentation.api.schemas import ApiResponse, ok
from docintel.presentation.api.v1.identity_schemas import (
    MessageOut,
    PaginatedResponse,
    StatusUpdate,
    UserDetailOut,
    WorkspaceCreate,
    WorkspaceOut,
    WorkspaceUpdate,
    WorkspaceUsersAssign,
)
from docintel.domain.exceptions import ConflictError, NotFoundError
from docintel.config.security import TenantContext, require_permissions
from docintel.infrastructure.database.models import (
    User,
    UserTenantAccess,
    UserWorkspaceAccess,
    Workspace,
)
from docintel.infrastructure.database.session import get_db_session
from docintel.application.services.identity_service import record_audit_event

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


def _to_ws_out(w: Workspace) -> WorkspaceOut:
    return WorkspaceOut(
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


@router.get("", response_model=ApiResponse[PaginatedResponse[WorkspaceOut]])
async def list_workspaces(
    request: Request,
    search: str | None = Query(default=None, max_length=120),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    context: TenantContext = Depends(require_permissions("workspace.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[PaginatedResponse[WorkspaceOut]]:
    """List workspaces within the authenticated tenant."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    stmt = select(Workspace).where(Workspace.tenant_id == tenant_uuid)

    if is_active is not None:
        stmt = stmt.where(Workspace.is_active == is_active)
    if search:
        pattern = f"%{search.strip().lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Workspace.code).like(pattern),
                func.lower(Workspace.name).like(pattern),
            )
        )

    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    rows = (
        await db.execute(
            stmt.order_by(Workspace.is_default.desc(), Workspace.name.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    return ok(
        PaginatedResponse(
            items=[_to_ws_out(w) for w in rows],
            total=total,
            page=page,
            page_size=page_size,
        ),
        trace_id,
    )


@router.post("", response_model=ApiResponse[WorkspaceOut], status_code=201)
async def create_workspace(
    request: Request,
    body: WorkspaceCreate,
    context: TenantContext = Depends(require_permissions("workspace.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[WorkspaceOut]:
    """Create a workspace within the authenticated tenant."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    code = body.code.strip().lower()

    existing = (
        await db.execute(
            select(Workspace).where(
                Workspace.tenant_id == tenant_uuid,
                func.lower(Workspace.code) == code,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(
            code="WORKSPACE_EXISTS", message=f"Workspace code '{code}' already exists in tenant."
        )

    if body.is_default:
        await db.execute(
            update(Workspace).where(Workspace.tenant_id == tenant_uuid).values(is_default=False)
        )

    ws = Workspace(
        tenant_id=tenant_uuid,
        code=code,
        name=body.name.strip(),
        description=body.description,
        is_default=body.is_default,
        settings_json=body.settings_json,
        is_active=True,
        created_by=context.actor_uuid,
        updated_by=context.actor_uuid,
    )
    db.add(ws)
    await db.flush()
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="workspace",
        resource_id=str(ws.id),
        action="created",
        correlation_id=trace_id,
    )
    await db.commit()
    await db.refresh(ws)
    return ok(_to_ws_out(ws), trace_id)


@router.get("/{workspace_id}", response_model=ApiResponse[WorkspaceOut])
async def get_workspace(
    request: Request,
    workspace_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("workspace.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[WorkspaceOut]:
    """Retrieve a tenant-scoped workspace."""
    trace_id = getattr(request.state, "correlation_id", "-")
    ws = (
        await db.execute(
            select(Workspace).where(
                Workspace.id == workspace_id,
                Workspace.tenant_id == uuid.UUID(context.tenant_id),
            )
        )
    ).scalar_one_or_none()
    if ws is None:
        raise NotFoundError(code="WORKSPACE_NOT_FOUND", message="Workspace not found.")
    return ok(_to_ws_out(ws), trace_id)


@router.put("/{workspace_id}", response_model=ApiResponse[WorkspaceOut])
async def update_workspace(
    request: Request,
    workspace_id: uuid.UUID,
    body: WorkspaceUpdate,
    context: TenantContext = Depends(require_permissions("workspace.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[WorkspaceOut]:
    """Update a tenant-scoped workspace."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    ws = (
        await db.execute(
            select(Workspace).where(
                Workspace.id == workspace_id,
                Workspace.tenant_id == tenant_uuid,
            )
        )
    ).scalar_one_or_none()
    if ws is None:
        raise NotFoundError(code="WORKSPACE_NOT_FOUND", message="Workspace not found.")

    if body.is_default and not ws.is_default:
        await db.execute(
            update(Workspace).where(Workspace.tenant_id == tenant_uuid).values(is_default=False)
        )

    ws.name = body.name.strip()
    ws.description = body.description
    ws.is_default = body.is_default
    ws.settings_json = body.settings_json
    ws.updated_by = context.actor_uuid

    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="workspace",
        resource_id=str(ws.id),
        action="updated",
        correlation_id=trace_id,
    )
    await db.commit()
    await db.refresh(ws)
    return ok(_to_ws_out(ws), trace_id)


@router.patch("/{workspace_id}/status", response_model=ApiResponse[WorkspaceOut])
async def update_workspace_status(
    request: Request,
    workspace_id: uuid.UUID,
    body: StatusUpdate,
    context: TenantContext = Depends(require_permissions("workspace.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[WorkspaceOut]:
    """Activate or deactivate a tenant-scoped workspace."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    ws = (
        await db.execute(
            select(Workspace).where(
                Workspace.id == workspace_id,
                Workspace.tenant_id == tenant_uuid,
            )
        )
    ).scalar_one_or_none()
    if ws is None:
        raise NotFoundError(code="WORKSPACE_NOT_FOUND", message="Workspace not found.")

    ws.is_active = body.is_active
    ws.updated_by = context.actor_uuid
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="workspace",
        resource_id=str(ws.id),
        action="activated" if body.is_active else "deactivated",
        correlation_id=trace_id,
    )
    await db.commit()
    await db.refresh(ws)
    return ok(_to_ws_out(ws), trace_id)


@router.get("/{workspace_id}/users", response_model=ApiResponse[list[UserDetailOut]])
async def list_workspace_users(
    request: Request,
    workspace_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("workspace.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[list[UserDetailOut]]:
    """List users granted access to this workspace."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    ws = (
        await db.execute(
            select(Workspace).where(Workspace.id == workspace_id, Workspace.tenant_id == tenant_uuid)
        )
    ).scalar_one_or_none()
    if ws is None:
        raise NotFoundError(code="WORKSPACE_NOT_FOUND", message="Workspace not found.")

    users = (
        await db.execute(
            select(User)
            .join(UserWorkspaceAccess, UserWorkspaceAccess.user_id == User.id)
            .where(
                UserWorkspaceAccess.tenant_id == tenant_uuid,
                UserWorkspaceAccess.workspace_id == workspace_id,
                UserWorkspaceAccess.is_active.is_(True),
            )
            .order_by(User.email.asc())
        )
    ).scalars().all()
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


@router.put("/{workspace_id}/users", response_model=ApiResponse[MessageOut])
async def set_workspace_users(
    request: Request,
    workspace_id: uuid.UUID,
    body: WorkspaceUsersAssign,
    context: TenantContext = Depends(require_permissions("workspace.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[MessageOut]:
    """Replace workspace user access list with authorized tenant users."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    ws = (
        await db.execute(
            select(Workspace).where(Workspace.id == workspace_id, Workspace.tenant_id == tenant_uuid)
        )
    ).scalar_one_or_none()
    if ws is None:
        raise NotFoundError(code="WORKSPACE_NOT_FOUND", message="Workspace not found.")

    valid_user_ids = set(
        (
            await db.execute(
                select(UserTenantAccess.user_id).where(
                    UserTenantAccess.tenant_id == tenant_uuid,
                    UserTenantAccess.user_id.in_(body.user_ids),
                    UserTenantAccess.is_active.is_(True),
                )
            )
        ).scalars().all()
    )

    existing_rows = (
        await db.execute(
            select(UserWorkspaceAccess).where(
                UserWorkspaceAccess.tenant_id == tenant_uuid,
                UserWorkspaceAccess.workspace_id == workspace_id,
            )
        )
    ).scalars().all()
    existing_by_user = {r.user_id: r for r in existing_rows}

    for uid, row in existing_by_user.items():
        row.is_active = uid in valid_user_ids

    for uid in valid_user_ids:
        if uid not in existing_by_user:
            db.add(
                UserWorkspaceAccess(
                    tenant_id=tenant_uuid,
                    user_id=uid,
                    workspace_id=workspace_id,
                    is_active=True,
                )
            )

    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="workspace",
        resource_id=str(workspace_id),
        action="users_updated",
        correlation_id=trace_id,
    )
    await db.commit()
    return ok(MessageOut(message="Workspace user access updated."), trace_id)
