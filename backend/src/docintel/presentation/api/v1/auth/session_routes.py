"""Session lifecycle endpoints: login, refresh, logout, context switching, and profile."""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Cookie, Depends, Request, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.identity_service import (
    authenticate_user,
    refresh_user_session,
    resolve_user_rbac,
    resolve_user_tenants_and_workspaces,
)
from docintel.config.security import (
    REFRESH_COOKIE_NAME,
    TenantContext,
    clear_auth_cookies,
    create_access_token,
    get_tenant_context,
    hash_token,
    set_auth_cookies,
)
from docintel.config.security.rate_limit import login_rate_limiter
from docintel.config.settings import Settings, get_settings
from docintel.domain.exceptions import DocIntelError, UnauthorizedError
from docintel.infrastructure.database.models import RefreshSession, User
from docintel.infrastructure.database.session import get_db_session
from docintel.presentation.api.schemas import ApiResponse, ok
from docintel.presentation.api.v1.auth.mappers import to_session_out
from docintel.presentation.api.v1.identity_schemas import (
    AuthSessionOut,
    LoginRequest,
    MessageOut,
    SwitchContextRequest,
)

router = APIRouter()


@router.post("/login", response_model=ApiResponse[AuthSessionOut])
async def login(
    request: Request,
    response: Response,
    body: LoginRequest,
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AuthSessionOut]:
    """Authenticate user credentials, set HttpOnly cookies, and return active session."""
    trace_id = getattr(request.state, "correlation_id", "-")
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"{client_ip}:{body.email.lower()}"
    if not login_rate_limiter.allow(rate_key):
        raise DocIntelError(
            code="RATE_LIMIT_EXCEEDED",
            message="Too many login attempts. Please try again shortly.",
            status_code=429,
        )

    result = await authenticate_user(
        db,
        email=body.email,
        password=body.password,
        tenant_id=body.tenant_id,
        workspace_id=body.workspace_id,
        settings=settings,
        correlation_id=trace_id,
        user_agent=request.headers.get("user-agent"),
        ip_address=client_ip,
    )
    set_auth_cookies(
        response,
        access_token=result["access_token"],
        refresh_token=result["refresh_token"],
        csrf_token=result["csrf_token"],
        settings=settings,
    )
    return ok(to_session_out(result), trace_id)


@router.post("/refresh", response_model=ApiResponse[AuthSessionOut])
async def refresh_session(
    request: Request,
    response: Response,
    refresh_cookie: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AuthSessionOut]:
    """Rotate refresh token cookie and issue fresh access/CSRF cookies."""
    trace_id = getattr(request.state, "correlation_id", "-")
    if not refresh_cookie:
        raise UnauthorizedError("Refresh token cookie is missing.")

    client_ip = request.client.host if request.client else None
    result = await refresh_user_session(
        db,
        raw_refresh_token=refresh_cookie,
        settings=settings,
        user_agent=request.headers.get("user-agent"),
        ip_address=client_ip,
    )
    set_auth_cookies(
        response,
        access_token=result["access_token"],
        refresh_token=result["refresh_token"],
        csrf_token=result["csrf_token"],
        settings=settings,
    )
    return ok(to_session_out(result), trace_id)


@router.post("/logout", response_model=ApiResponse[MessageOut])
async def logout(
    request: Request,
    response: Response,
    refresh_cookie: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[MessageOut]:
    """Revoke active refresh session and clear authentication cookies."""
    trace_id = getattr(request.state, "correlation_id", "-")
    if refresh_cookie:
        row = (
            await db.execute(
                select(RefreshSession).where(
                    RefreshSession.token_hash == hash_token(refresh_cookie)
                )
            )
        ).scalar_one_or_none()
        if row and row.revoked_at_utc is None:
            row.revoked_at_utc = datetime.now(UTC)
            await db.commit()
    clear_auth_cookies(response, settings)
    return ok(MessageOut(message="Signed out successfully."), trace_id)


@router.post("/switch-context", response_model=ApiResponse[AuthSessionOut])
async def switch_context(
    request: Request,
    response: Response,
    body: SwitchContextRequest,
    context: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AuthSessionOut]:
    """Switch active tenant and/or workspace after verifying user access."""
    trace_id = getattr(request.state, "correlation_id", "-")
    user = (
        await db.execute(select(User).where(func.lower(User.email) == context.subject.lower()))
    ).scalar_one_or_none()
    if user is None or not user.is_active:
        raise UnauthorizedError("Authenticated user not found.")

    active_tenant, active_workspace, accessible_tenants, accessible_workspaces = (
        await resolve_user_tenants_and_workspaces(
            db,
            user_id=user.id,
            requested_tenant_id=body.tenant_id,
            requested_workspace_id=body.workspace_id,
        )
    )
    roles, permissions = await resolve_user_rbac(
        db,
        user_id=user.id,
        tenant_id=active_tenant.id,
        workspace_id=active_workspace.id if active_workspace else None,
    )
    access_token = create_access_token(
        subject=user.email,
        tenant_id=str(active_tenant.id),
        actor_id=str(user.id),
        workspace_id=str(active_workspace.id) if active_workspace else None,
        roles=roles,
        permissions=permissions,
        settings=settings,
    )
    secure = settings.auth_cookie_secure or settings.app_env in ("staging", "production")
    response.set_cookie(
        key="docintel_access_token",
        value=access_token,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=settings.auth_access_token_expire_minutes * 60,
        path="/",
    )
    return ok(
        to_session_out(
            {
                "user": user,
                "active_tenant": active_tenant,
                "active_workspace": active_workspace,
                "accessible_tenants": accessible_tenants,
                "accessible_workspaces": accessible_workspaces,
                "roles": roles,
                "permissions": permissions,
                "access_token": access_token,
            }
        ),
        trace_id,
    )


@router.get("/me", response_model=ApiResponse[AuthSessionOut])
async def get_me(
    request: Request,
    context: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[AuthSessionOut]:
    """Return current authenticated user profile, accessible tenants, workspaces, and permissions."""
    trace_id = getattr(request.state, "correlation_id", "-")
    user = (
        await db.execute(select(User).where(func.lower(User.email) == context.subject.lower()))
    ).scalar_one_or_none()
    if user is None or not user.is_active:
        raise UnauthorizedError("Authenticated user not found.")

    req_tenant = uuid.UUID(context.tenant_id)
    req_ws = uuid.UUID(context.workspace_id) if context.workspace_id else None
    active_tenant, active_workspace, accessible_tenants, accessible_workspaces = (
        await resolve_user_tenants_and_workspaces(
            db,
            user_id=user.id,
            requested_tenant_id=req_tenant,
            requested_workspace_id=req_ws,
        )
    )
    roles, permissions = await resolve_user_rbac(
        db,
        user_id=user.id,
        tenant_id=active_tenant.id,
        workspace_id=active_workspace.id if active_workspace else None,
    )
    return ok(
        to_session_out(
            {
                "user": user,
                "active_tenant": active_tenant,
                "active_workspace": active_workspace,
                "accessible_tenants": accessible_tenants,
                "accessible_workspaces": accessible_workspaces,
                "roles": roles,
                "permissions": permissions,
            }
        ),
        trace_id,
    )
