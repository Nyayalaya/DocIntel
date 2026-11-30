"""Authentication, session management, password recovery, and M2M client token endpoints."""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Cookie, Depends, Request, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.api.schemas import ApiResponse, ok
from docintel.api.v1.identity_schemas import (
    AcceptInvitationRequest,
    AuthSessionOut,
    ChangePasswordRequest,
    ClientTokenOut,
    ClientTokenRequest,
    ForgotPasswordRequest,
    LoginRequest,
    MessageOut,
    ResetPasswordRequest,
    SwitchContextRequest,
    TenantSummary,
    UserProfileOut,
    VerifyEmailRequest,
    WorkspaceSummary,
)
from docintel.core.config import Settings, get_settings
from docintel.core.exceptions import DocIntelError, UnauthorizedError
from docintel.core.security import (
    REFRESH_COOKIE_NAME,
    TenantContext,
    clear_auth_cookies,
    create_access_token,
    get_tenant_context,
    hash_password,
    hash_token,
    set_auth_cookies,
    verify_password,
)
from docintel.core.security.rate_limit import forgot_password_rate_limiter, login_rate_limiter
from docintel.infrastructure.database.models import RefreshSession, User
from docintel.infrastructure.database.session import get_db_session
from docintel.modules.identity.service import (
    authenticate_source_client,
    authenticate_user,
    consume_action_token,
    create_action_token,
    record_audit_event,
    refresh_user_session,
    resolve_user_rbac,
    resolve_user_tenants_and_workspaces,
    revoke_all_user_sessions,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _to_session_out(result: dict) -> AuthSessionOut:
    user: User = result["user"]
    active_tenant = result["active_tenant"]
    active_ws = result["active_workspace"]
    return AuthSessionOut(
        user=UserProfileOut(
            id=user.id,
            first_name=user.first_name,
            last_name=user.last_name,
            email=user.email,
            is_active=user.is_active,
            email_verified=user.email_verified,
            last_login_at_utc=user.last_login_at_utc,
        ),
        tenant_id=active_tenant.id,
        workspace_id=active_ws.id if active_ws else None,
        roles=result["roles"],
        permissions=result["permissions"],
        tenants=[
            TenantSummary(
                id=t.id,
                code=t.code,
                name=t.name,
                display_name=t.display_name,
                is_active=t.is_active,
            )
            for t in result["accessible_tenants"]
        ],
        workspaces=[
            WorkspaceSummary(
                id=w.id,
                tenant_id=w.tenant_id,
                code=w.code,
                name=w.name,
                is_default=w.is_default,
                is_active=w.is_active,
            )
            for w in result["accessible_workspaces"]
        ],
        csrf_token=result.get("csrf_token"),
        access_token=result.get("access_token"),
    )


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
    return ok(_to_session_out(result), trace_id)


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
    return ok(_to_session_out(result), trace_id)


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
        _to_session_out(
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
        _to_session_out(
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


@router.post("/forgot-password", response_model=ApiResponse[MessageOut])
async def forgot_password(
    request: Request,
    body: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[MessageOut]:
    """Initiate password reset without revealing whether the email exists."""
    trace_id = getattr(request.state, "correlation_id", "-")
    client_ip = request.client.host if request.client else "unknown"
    if not forgot_password_rate_limiter.allow(f"{client_ip}:{body.email.lower()}"):
        raise DocIntelError(
            code="RATE_LIMIT_EXCEEDED",
            message="Too many password reset requests. Please try again later.",
            status_code=429,
        )

    user = (
        await db.execute(select(User).where(func.lower(User.email) == body.email.strip().lower()))
    ).scalar_one_or_none()
    if user is not None and user.is_active:
        await create_action_token(
            db,
            user_id=user.id,
            token_type="password_reset",
            ttl_minutes=30,
        )
        await db.commit()

    return ok(
        MessageOut(
            message="If an account with that email exists, password reset instructions have been issued."
        ),
        trace_id,
    )


@router.post("/reset-password", response_model=ApiResponse[MessageOut])
async def reset_password(
    request: Request,
    body: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[MessageOut]:
    """Reset password using a valid one-time token and revoke active sessions."""
    trace_id = getattr(request.state, "correlation_id", "-")
    token_row = await consume_action_token(
        db, raw_token=body.token, token_type="password_reset"
    )
    user = (await db.execute(select(User).where(User.id == token_row.user_id))).scalar_one()
    user.password_hash = hash_password(body.new_password)
    user.failed_login_attempts = 0
    user.locked_until_utc = None
    await revoke_all_user_sessions(db, user.id)
    await db.commit()
    return ok(MessageOut(message="Password has been reset successfully."), trace_id)


@router.post("/change-password", response_model=ApiResponse[MessageOut])
async def change_password(
    request: Request,
    body: ChangePasswordRequest,
    context: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[MessageOut]:
    """Change password for the currently authenticated user."""
    trace_id = getattr(request.state, "correlation_id", "-")
    user = (
        await db.execute(select(User).where(func.lower(User.email) == context.subject.lower()))
    ).scalar_one_or_none()
    if user is None or not verify_password(body.current_password, user.password_hash):
        raise UnauthorizedError("Current password is incorrect.")

    user.password_hash = hash_password(body.new_password)
    await revoke_all_user_sessions(db, user.id)
    await record_audit_event(
        db,
        tenant_id=uuid.UUID(context.tenant_id),
        actor=context.subject,
        resource_type="user",
        resource_id=str(user.id),
        action="password_changed",
        correlation_id=trace_id,
    )
    await db.commit()
    return ok(MessageOut(message="Password changed successfully."), trace_id)


@router.post("/verify-email", response_model=ApiResponse[MessageOut])
async def verify_email(
    request: Request,
    body: VerifyEmailRequest,
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[MessageOut]:
    """Verify a user's email address with a one-time token."""
    trace_id = getattr(request.state, "correlation_id", "-")
    token_row = await consume_action_token(
        db, raw_token=body.token, token_type="email_verify"
    )
    user = (await db.execute(select(User).where(User.id == token_row.user_id))).scalar_one()
    user.email_verified = True
    await db.commit()
    return ok(MessageOut(message="Email verified successfully."), trace_id)


@router.post("/accept-invitation", response_model=ApiResponse[MessageOut])
async def accept_invitation(
    request: Request,
    body: AcceptInvitationRequest,
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[MessageOut]:
    """Accept a user invitation, set password, and activate account."""
    trace_id = getattr(request.state, "correlation_id", "-")
    token_row = await consume_action_token(
        db, raw_token=body.token, token_type="invitation"
    )
    user = (await db.execute(select(User).where(User.id == token_row.user_id))).scalar_one()
    if body.first_name:
        user.first_name = body.first_name.strip()
    if body.last_name:
        user.last_name = body.last_name.strip()
    user.password_hash = hash_password(body.new_password)
    user.email_verified = True
    user.is_active = True
    await db.commit()
    return ok(MessageOut(message="Invitation accepted. You may now sign in."), trace_id)


@router.post("/client-token", response_model=ApiResponse[ClientTokenOut])
async def issue_client_token(
    request: Request,
    body: ClientTokenRequest,
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[ClientTokenOut]:
    """Authenticate a registered source application via client_id and client_secret."""
    trace_id = getattr(request.state, "correlation_id", "-")
    token, app_row, scopes = await authenticate_source_client(
        db,
        client_id=body.client_id,
        client_secret=body.client_secret,
        settings=settings,
        correlation_id=trace_id,
    )
    return ok(
        ClientTokenOut(
            access_token=token,
            tenant_id=app_row.tenant_id,
            source_application_id=app_row.id,
            scopes=scopes,
        ),
        trace_id,
    )
