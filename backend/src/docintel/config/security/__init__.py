"""Security exports for JWT auth, RBAC, password hashing, and rate limiting."""

from docintel.config.security.auth import (
    ACCESS_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    clear_auth_cookies,
    create_access_token,
    decode_access_token,
    get_tenant_context,
    require_access,
    require_permissions,
    set_auth_cookies,
)
from docintel.config.security.password import (
    generate_secure_token,
    hash_password,
    hash_token,
    verify_password,
)
from docintel.config.security.rate_limit import (
    SlidingWindowRateLimiter,
    forgot_password_rate_limiter,
    login_rate_limiter,
)
from docintel.domain.value_objects.tenant_context import TenantContext

__all__ = [
    "ACCESS_COOKIE_NAME",
    "CSRF_COOKIE_NAME",
    "REFRESH_COOKIE_NAME",
    "SlidingWindowRateLimiter",
    "TenantContext",
    "clear_auth_cookies",
    "create_access_token",
    "decode_access_token",
    "forgot_password_rate_limiter",
    "generate_secure_token",
    "get_tenant_context",
    "hash_password",
    "hash_token",
    "require_access",
    "require_permissions",
    "login_rate_limiter",
    "require_access",
    "require_permissions",
    "set_auth_cookies",
    "verify_password",
]
