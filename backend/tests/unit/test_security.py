"""Authentication, JWT validation, and tenant context unit tests."""

from datetime import UTC, datetime, timedelta

import jwt
import pytest

from docintel.config.settings import Settings
from docintel.domain.exceptions import UnauthorizedError
from docintel.config.security import TenantContext, create_access_token, decode_access_token


def test_valid_token_decodes_to_tenant_context(test_settings: Settings) -> None:
    token = create_access_token(
        subject="user-1",
        tenant_id="tenant-abc",
        workspace_id="ws-1",
        source_application_id="app-erp",
        roles=["reviewer"],
        permissions=["documents:read", "documents:review"],
        settings=test_settings,
    )
    ctx = decode_access_token(token, test_settings)
    assert isinstance(ctx, TenantContext)
    assert ctx.tenant_id == "tenant-abc"
    assert ctx.workspace_id == "ws-1"
    assert ctx.source_application_id == "app-erp"
    assert ctx.has_permission("documents:review") is True
    assert ctx.has_permission("tenants:admin") is False


def test_wrong_audience_rejected(test_settings: Settings) -> None:
    other = Settings(
        app_env="test",
        auth_secret_key=test_settings.auth_secret_key,
        auth_audience="wrong-audience",
        auth_issuer=test_settings.auth_issuer,
    )
    token = create_access_token(subject="u", tenant_id="t", settings=other)
    with pytest.raises(UnauthorizedError):
        decode_access_token(token, test_settings)


def test_expired_token_rejected(test_settings: Settings) -> None:
    now = datetime.now(UTC)
    expired = jwt.encode(
        {
            "sub": "u",
            "tenant_id": "t",
            "iss": test_settings.auth_issuer,
            "aud": test_settings.auth_audience,
            "iat": int((now - timedelta(hours=2)).timestamp()),
            "exp": int((now - timedelta(hours=1)).timestamp()),
        },
        test_settings.auth_secret_key,
        algorithm=test_settings.auth_algorithm,
    )
    with pytest.raises(UnauthorizedError):
        decode_access_token(expired, test_settings)
