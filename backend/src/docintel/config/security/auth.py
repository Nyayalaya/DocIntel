"""JWT authentication, HttpOnly cookie/Bearer extraction, and RBAC permission dependencies."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from fastapi import Cookie, Depends, Header, Request, Response
from jwt import InvalidTokenError

from docintel.config.settings import Settings, get_settings
from docintel.domain.exceptions import ForbiddenError, UnauthorizedError
from docintel.domain.value_objects.tenant_context import TenantContext

ACCESS_COOKIE_NAME = "docintel_access_token"
REFRESH_COOKIE_NAME = "docintel_refresh_token"
CSRF_COOKIE_NAME = "docintel_csrf_token"
_STATE_CHANGING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def create_access_token(
    *,
    subject: str,
    tenant_id: str,
    actor_id: str | None = None,
    workspace_id: str | None = None,
    source_application_id: str | None = None,
    roles: list[str] | None = None,
    permissions: list[str] | None = None,
    auth_type: str = "jwt",
    settings: Settings | None = None,
) -> str:
    """Issue a signed JWT for authenticated sessions or source-application clients."""
    cfg = settings or get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": subject,
        "tenant_id": tenant_id,
        "actor_id": actor_id,
        "workspace_id": workspace_id,
        "source_application_id": source_application_id,
        "roles": roles or [],
        "permissions": permissions or [],
        "auth_type": auth_type,
        "iss": cfg.auth_issuer,
        "aud": cfg.auth_audience,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=cfg.auth_access_token_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, cfg.auth_secret_key, algorithm=cfg.auth_algorithm)


def decode_access_token(token: str, settings: Settings) -> TenantContext:
    """Validate JWT signature, issuer, audience, and expiry, returning TenantContext."""
    try:
        payload = jwt.decode(
            token,
            settings.auth_secret_key,
            algorithms=[settings.auth_algorithm],
            audience=settings.auth_audience,
            issuer=settings.auth_issuer,
            options={"require": ["exp", "iss", "aud", "sub", "tenant_id"]},
        )
    except InvalidTokenError as exc:
        raise UnauthorizedError("Invalid or expired authentication token.") from exc

    tenant_id = payload.get("tenant_id")
    subject = payload.get("sub")
    if not tenant_id or not subject:
        raise UnauthorizedError("Token missing required tenant or subject claims.")

    return TenantContext(
        tenant_id=str(tenant_id),
        subject=str(subject),
        actor_id=payload.get("actor_id"),
        workspace_id=payload.get("workspace_id"),
        source_application_id=payload.get("source_application_id"),
        roles=tuple(payload.get("roles") or ()),
        permissions=tuple(payload.get("permissions") or ()),
        auth_type=str(payload.get("auth_type") or "jwt"),
    )


def set_auth_cookies(
    response: Response,
    *,
    access_token: str,
    refresh_token: str,
    csrf_token: str,
    settings: Settings,
) -> None:
    """Set HttpOnly access/refresh cookies and readable double-submit CSRF cookie."""
    secure = settings.auth_cookie_secure or settings.app_env in ("staging", "production")
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=settings.auth_access_token_expire_minutes * 60,
        path="/",
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=settings.auth_refresh_token_expire_days * 86400,
        path=f"{settings.api_v1_prefix}/auth",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=secure,
        samesite="lax",
        max_age=settings.auth_refresh_token_expire_days * 86400,
        path="/",
    )


def clear_auth_cookies(response: Response, settings: Settings) -> None:
    """Clear authentication and CSRF cookies on logout."""
    response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(key=REFRESH_COOKIE_NAME, path=f"{settings.api_v1_prefix}/auth")
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/")


async def get_tenant_context(
    request: Request,
    authorization: str | None = Header(default=None),
    cookie_token: str | None = Cookie(default=None, alias=ACCESS_COOKIE_NAME),
    csrf_cookie: str | None = Cookie(default=None, alias=CSRF_COOKIE_NAME),
    csrf_header: str | None = Header(default=None, alias="X-CSRF-Token"),
    settings: Settings = Depends(get_settings),
) -> TenantContext:
    """Resolve TenantContext from Bearer token or HttpOnly session cookie (with CSRF check)."""
    raw_token: str | None = None
    if authorization:
        parts = authorization.split(" ", 1)
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
            raise UnauthorizedError("Invalid Authorization header format.")
        raw_token = parts[1].strip()
    elif cookie_token:
        if request.method in _STATE_CHANGING_METHODS and (
            not csrf_cookie or not csrf_header or csrf_cookie != csrf_header
        ):
            raise ForbiddenError(code="CSRF_INVALID", message="Invalid or missing CSRF token.")
        raw_token = cookie_token

    if not raw_token:
        raise UnauthorizedError("Authentication credentials were not provided.")

    return decode_access_token(raw_token, settings)


def require_permissions(*required: str) -> Callable[[TenantContext], TenantContext]:
    """FastAPI dependency enforcing RBAC permissions on an endpoint."""

    async def _checker(context: TenantContext = Depends(get_tenant_context)) -> TenantContext:
        missing = [perm for perm in required if not context.has_permission(perm)]
        if missing:
            raise ForbiddenError(
                code="FORBIDDEN",
                message=f"Missing required permission(s): {', '.join(missing)}",
            )
        return context

    return _checker


def require_access(
    *required: str,
    feature: str | None = None,
) -> Callable[..., Any]:
    """FastAPI dependency enforcing Level-1 tenant feature enablement + Level-3 RBAC permissions."""
    from sqlalchemy.ext.asyncio import AsyncSession

    from docintel.application.services.tenant_policy_service import is_feature_enabled
    from docintel.infrastructure.database.session import get_db_session

    async def _checker(
        context: TenantContext = Depends(get_tenant_context),
        db: AsyncSession = Depends(get_db_session),
    ) -> TenantContext:
        missing = [perm for perm in required if not context.has_permission(perm)]
        if missing:
            raise ForbiddenError(
                code="FORBIDDEN",
                message=f"Missing required permission(s): {', '.join(missing)}",
            )
        if feature is not None:
            enabled = await is_feature_enabled(
                db, tenant_id=context.tenant_id, feature_key=feature
            )
            if not enabled:
                raise ForbiddenError(
                    code="FEATURE_NOT_ENABLED",
                    message=f"Feature '{feature}' is disabled for this tenant.",
                )
        return context

    return _checker
