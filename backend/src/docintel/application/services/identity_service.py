"""Application services for authentication, RBAC resolution, multi-tenancy, and auditing."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.config.security.auth import create_access_token
from docintel.config.security.password import (
    generate_secure_token,
    hash_token,
    verify_password,
)
from docintel.config.settings import Settings
from docintel.domain.exceptions import ForbiddenError, UnauthorizedError
from docintel.infrastructure.database.models import (
    AuditEvent,
    AuthActionToken,
    IntegrationCredential,
    Permission,
    RefreshSession,
    Role,
    RolePermission,
    SourceApplication,
    Tenant,
    User,
    UserRoleAssignment,
    UserTenantAccess,
    UserWorkspaceAccess,
    Workspace,
)


async def record_audit_event(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    actor: str,
    resource_type: str,
    resource_id: str,
    action: str,
    correlation_id: str,
    details: dict[str, Any] | None = None,
) -> None:
    """Append an immutable audit event without logging secrets."""
    session.add(
        AuditEvent(
            tenant_id=tenant_id,
            actor=actor,
            resource_type=resource_type,
            resource_id=resource_id,
            action=action,
            details_json=details,
            correlation_id=correlation_id,
        )
    )


async def resolve_user_rbac(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    tenant_id: uuid.UUID,
    workspace_id: uuid.UUID | None,
) -> tuple[list[str], list[str]]:
    """Resolve active role codes and permission codes for a user in a tenant/workspace."""
    ws_filter = (
        or_(
            UserRoleAssignment.workspace_id.is_(None),
            UserRoleAssignment.workspace_id == workspace_id,
        )
        if workspace_id is not None
        else UserRoleAssignment.workspace_id.is_(None)
    )

    roles_stmt = (
        select(Role.id, Role.code)
        .join(UserRoleAssignment, UserRoleAssignment.role_id == Role.id)
        .where(
            UserRoleAssignment.user_id == user_id,
            UserRoleAssignment.tenant_id == tenant_id,
            ws_filter,
            Role.is_active.is_(True),
        )
    )
    role_rows = (await session.execute(roles_stmt)).all()
    if not role_rows:
        return [], []

    role_ids = [r[0] for r in role_rows]
    role_codes = sorted({r[1] for r in role_rows})

    perms_stmt = (
        select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .where(RolePermission.role_id.in_(role_ids))
    )
    perm_codes = sorted(set((await session.execute(perms_stmt)).scalars().all()))
    return role_codes, perm_codes


async def resolve_user_tenants_and_workspaces(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    requested_tenant_id: uuid.UUID | None = None,
    requested_workspace_id: uuid.UUID | None = None,
) -> tuple[Tenant, Workspace | None, list[Tenant], list[Workspace]]:
    """Verify user's tenant & workspace access and return active context + accessible lists."""
    tenants_stmt = (
        select(Tenant, UserTenantAccess.is_default)
        .join(UserTenantAccess, UserTenantAccess.tenant_id == Tenant.id)
        .where(
            UserTenantAccess.user_id == user_id,
            UserTenantAccess.is_active.is_(True),
            Tenant.is_active.is_(True),
        )
        .order_by(UserTenantAccess.is_default.desc(), Tenant.name.asc())
    )
    tenant_rows = (await session.execute(tenants_stmt)).all()
    if not tenant_rows:
        raise ForbiddenError(
            code="TENANT_ACCESS_DENIED",
            message="User does not have access to any active tenant.",
        )

    accessible_tenants = [row[0] for row in tenant_rows]
    if requested_tenant_id is not None:
        active_tenant = next((t for t in accessible_tenants if t.id == requested_tenant_id), None)
        if active_tenant is None:
            raise ForbiddenError(
                code="TENANT_ACCESS_DENIED",
                message="User is not authorized for the requested tenant.",
            )
    else:
        active_tenant = accessible_tenants[0]

    ws_stmt = (
        select(Workspace)
        .join(UserWorkspaceAccess, UserWorkspaceAccess.workspace_id == Workspace.id)
        .where(
            UserWorkspaceAccess.user_id == user_id,
            UserWorkspaceAccess.tenant_id == active_tenant.id,
            UserWorkspaceAccess.is_active.is_(True),
            Workspace.tenant_id == active_tenant.id,
            Workspace.is_active.is_(True),
        )
        .order_by(Workspace.is_default.desc(), Workspace.name.asc())
    )
    accessible_workspaces = list((await session.execute(ws_stmt)).scalars().all())

    active_workspace: Workspace | None = None
    if requested_workspace_id is not None:
        active_workspace = next(
            (w for w in accessible_workspaces if w.id == requested_workspace_id), None
        )
        if active_workspace is None:
            raise ForbiddenError(
                code="WORKSPACE_ACCESS_DENIED",
                message="User is not authorized for the requested workspace.",
            )
    elif accessible_workspaces:
        active_workspace = accessible_workspaces[0]

    return active_tenant, active_workspace, accessible_tenants, accessible_workspaces


async def issue_session_tokens(
    session: AsyncSession,
    *,
    user: User,
    tenant_id: uuid.UUID,
    workspace_id: uuid.UUID | None,
    roles: list[str],
    permissions: list[str],
    settings: Settings,
    token_family_id: uuid.UUID | None = None,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> tuple[str, str, str]:
    """Create access JWT, stateful refresh token, and CSRF token."""
    raw_refresh = generate_secure_token(32)
    csrf_token = generate_secure_token(24)
    family_id = token_family_id or uuid.uuid4()
    expires_at = datetime.now(UTC) + timedelta(days=settings.auth_refresh_token_expire_days)

    session.add(
        RefreshSession(
            user_id=user.id,
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            token_hash=hash_token(raw_refresh),
            token_family_id=family_id,
            user_agent=user_agent[:512] if user_agent else None,
            ip_address=ip_address[:64] if ip_address else None,
            expires_at_utc=expires_at,
        )
    )

    access_token = create_access_token(
        subject=user.email,
        tenant_id=str(tenant_id),
        actor_id=str(user.id),
        workspace_id=str(workspace_id) if workspace_id else None,
        roles=roles,
        permissions=permissions,
        auth_type="jwt",
        settings=settings,
    )
    return access_token, raw_refresh, csrf_token


async def authenticate_user(
    session: AsyncSession,
    *,
    email: str,
    password: str,
    tenant_id: uuid.UUID | None,
    workspace_id: uuid.UUID | None,
    settings: Settings,
    correlation_id: str,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> dict[str, Any]:
    """Authenticate email/password, enforce lockout, and issue session tokens."""
    normalized_email = email.strip().lower()
    user = (
        await session.execute(select(User).where(func.lower(User.email) == normalized_email))
    ).scalar_one_or_none()

    if user is None:
        raise UnauthorizedError("Invalid email or password.")

    now = datetime.now(UTC)
    if user.locked_until_utc and user.locked_until_utc > now:
        raise UnauthorizedError("Account is temporarily locked due to failed login attempts.")

    if not user.is_active:
        raise UnauthorizedError("User account is deactivated.")

    if not verify_password(password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.auth_max_failed_attempts:
            user.locked_until_utc = now + timedelta(minutes=settings.auth_lockout_minutes)
        await session.commit()
        raise UnauthorizedError("Invalid email or password.")

    user.failed_login_attempts = 0
    user.locked_until_utc = None
    user.last_login_at_utc = now

    active_tenant, active_workspace, accessible_tenants, accessible_workspaces = (
        await resolve_user_tenants_and_workspaces(
            session,
            user_id=user.id,
            requested_tenant_id=tenant_id,
            requested_workspace_id=workspace_id,
        )
    )

    roles, permissions = await resolve_user_rbac(
        session,
        user_id=user.id,
        tenant_id=active_tenant.id,
        workspace_id=active_workspace.id if active_workspace else None,
    )

    access_token, refresh_token, csrf_token = await issue_session_tokens(
        session,
        user=user,
        tenant_id=active_tenant.id,
        workspace_id=active_workspace.id if active_workspace else None,
        roles=roles,
        permissions=permissions,
        settings=settings,
        user_agent=user_agent,
        ip_address=ip_address,
    )

    await record_audit_event(
        session,
        tenant_id=active_tenant.id,
        actor=user.email,
        resource_type="auth_session",
        resource_id=str(user.id),
        action="login",
        correlation_id=correlation_id,
    )
    await session.commit()

    return {
        "user": user,
        "active_tenant": active_tenant,
        "active_workspace": active_workspace,
        "accessible_tenants": accessible_tenants,
        "accessible_workspaces": accessible_workspaces,
        "roles": roles,
        "permissions": permissions,
        "access_token": access_token,
        "refresh_token": refresh_token,
        "csrf_token": csrf_token,
    }


async def refresh_user_session(
    session: AsyncSession,
    *,
    raw_refresh_token: str,
    settings: Settings,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> dict[str, Any]:
    """Rotate refresh token; revoke entire token family on reuse detection."""
    token_digest = hash_token(raw_refresh_token)
    existing = (
        await session.execute(select(RefreshSession).where(RefreshSession.token_hash == token_digest))
    ).scalar_one_or_none()

    if existing is None:
        raise UnauthorizedError("Invalid refresh session.")

    now = datetime.now(UTC)
    if existing.revoked_at_utc is not None:
        # Reuse detected -> revoke entire token family
        await session.execute(
            update(RefreshSession)
            .where(
                RefreshSession.token_family_id == existing.token_family_id,
                RefreshSession.revoked_at_utc.is_(None),
            )
            .values(revoked_at_utc=now)
        )
        await session.commit()
        raise UnauthorizedError("Refresh token reuse detected. Session family revoked.")

    if existing.expires_at_utc <= now:
        existing.revoked_at_utc = now
        await session.commit()
        raise UnauthorizedError("Refresh session expired.")

    user = (await session.execute(select(User).where(User.id == existing.user_id))).scalar_one_or_none()
    if user is None or not user.is_active:
        raise UnauthorizedError("User account is inactive or missing.")

    existing.revoked_at_utc = now

    active_tenant, active_workspace, accessible_tenants, accessible_workspaces = (
        await resolve_user_tenants_and_workspaces(
            session,
            user_id=user.id,
            requested_tenant_id=existing.tenant_id,
            requested_workspace_id=existing.workspace_id,
        )
    )
    roles, permissions = await resolve_user_rbac(
        session,
        user_id=user.id,
        tenant_id=active_tenant.id,
        workspace_id=active_workspace.id if active_workspace else None,
    )

    access_token, new_refresh, csrf_token = await issue_session_tokens(
        session,
        user=user,
        tenant_id=active_tenant.id,
        workspace_id=active_workspace.id if active_workspace else None,
        roles=roles,
        permissions=permissions,
        settings=settings,
        token_family_id=existing.token_family_id,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    await session.commit()

    return {
        "user": user,
        "active_tenant": active_tenant,
        "active_workspace": active_workspace,
        "accessible_tenants": accessible_tenants,
        "accessible_workspaces": accessible_workspaces,
        "roles": roles,
        "permissions": permissions,
        "access_token": access_token,
        "refresh_token": new_refresh,
        "csrf_token": csrf_token,
    }


async def revoke_all_user_sessions(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Revoke all active refresh sessions for a user (used on password reset/change)."""
    await session.execute(
        update(RefreshSession)
        .where(RefreshSession.user_id == user_id, RefreshSession.revoked_at_utc.is_(None))
        .values(revoked_at_utc=datetime.now(UTC))
    )


async def create_action_token(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    token_type: str,
    ttl_minutes: int,
    tenant_id: uuid.UUID | None = None,
) -> str:
    """Create a one-time hashed action token (reset, verify, invitation)."""
    raw_token = generate_secure_token(32)
    session.add(
        AuthActionToken(
            user_id=user_id,
            tenant_id=tenant_id,
            token_type=token_type,
            token_hash=hash_token(raw_token),
            expires_at_utc=datetime.now(UTC) + timedelta(minutes=ttl_minutes),
        )
    )
    return raw_token


async def consume_action_token(
    session: AsyncSession,
    *,
    raw_token: str,
    token_type: str,
) -> AuthActionToken:
    """Validate and mark an action token as used."""
    token_row = (
        await session.execute(
            select(AuthActionToken).where(
                AuthActionToken.token_hash == hash_token(raw_token),
                AuthActionToken.token_type == token_type,
            )
        )
    ).scalar_one_or_none()
    now = datetime.now(UTC)
    if (
        token_row is None
        or token_row.used_at_utc is not None
        or token_row.expires_at_utc <= now
    ):
        raise UnauthorizedError("Invalid or expired token.")
    token_row.used_at_utc = now
    return token_row


async def authenticate_source_client(
    session: AsyncSession,
    *,
    client_id: str,
    client_secret: str,
    settings: Settings,
    correlation_id: str,
    ip_address: str | None = None,
) -> tuple[str, SourceApplication, list[str]]:
    """Authenticate a machine-to-machine source application via client_id + client_secret."""
    import ipaddress

    cred = (
        await session.execute(
            select(IntegrationCredential).where(IntegrationCredential.client_id == client_id)
        )
    ).scalar_one_or_none()

    now = datetime.now(UTC)
    if (
        cred is None
        or not cred.is_active
        or cred.status in ("blacklisted", "revoked")
        or (
            cred.status == "rotating"
            and cred.grace_expires_at_utc is not None
            and cred.grace_expires_at_utc <= now
        )
        or cred.revoked_at_utc is not None
        or (cred.expires_at_utc is not None and cred.expires_at_utc <= now)
        or not cred.secret_hash
        or not verify_password(client_secret, cred.secret_hash)
    ):
        raise UnauthorizedError("Invalid or revoked source application credentials.")

    allowlist = list(cred.ip_allowlist or [])
    if allowlist and ip_address:
        allowed = False
        try:
            addr = ipaddress.ip_address(ip_address)
            for entry in allowlist:
                if "/" in entry:
                    if addr in ipaddress.ip_network(entry, strict=False):
                        allowed = True
                        break
                elif addr == ipaddress.ip_address(entry):
                    allowed = True
                    break
        except ValueError:
            allowed = ip_address in allowlist
        if not allowed:
            raise ForbiddenError(
                code="IP_NOT_ALLOWED",
                message="Source IP address is not in the credential allowlist.",
            )

    app_row = (
        await session.execute(
            select(SourceApplication).where(SourceApplication.id == cred.source_application_id)
        )
    ).scalar_one_or_none()
    if app_row is None or not app_row.is_active:
        raise ForbiddenError(
            code="SOURCE_APPLICATION_DENIED",
            message="Source application is inactive.",
        )

    tenant = (
        await session.execute(select(Tenant).where(Tenant.id == app_row.tenant_id))
    ).scalar_one_or_none()
    if tenant is None or not tenant.is_active:
        raise ForbiddenError(
            code="TENANT_ACCESS_DENIED",
            message="Tenant is inactive.",
        )

    cred.last_used_at_utc = now
    operations = list(app_row.allowed_operations or ["document.upload", "document.read"])
    token = create_access_token(
        subject=f"app:{app_row.code}",
        tenant_id=str(app_row.tenant_id),
        actor_id=str(app_row.id),
        source_application_id=str(app_row.id),
        roles=["source_application"],
        permissions=operations,
        auth_type="client_credentials",
        settings=settings,
    )
    await record_audit_event(
        session,
        tenant_id=app_row.tenant_id,
        actor=f"app:{app_row.code}",
        resource_type="source_application",
        resource_id=str(app_row.id),
        action="client_token_issued",
        correlation_id=correlation_id,
    )
    await session.commit()
    return token, app_row, operations
