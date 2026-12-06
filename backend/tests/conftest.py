"""Shared pytest fixtures for DocIntel™ backend tests."""

import pytest

from docintel.config.settings import Settings
from docintel.config.security import create_access_token


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        app_env="test",
        auth_secret_key="test-secret-key-at-least-32-chars-long",
        auth_issuer="https://auth.docintel.local",
        auth_audience="docintel-api",
        auth_dev_mode=False,
    )


@pytest.fixture
def admin_token(test_settings: Settings) -> str:
    return create_access_token(
        subject="admin@docintel.local",
        tenant_id="11111111-1111-1111-1111-111111111111",
        workspace_id="22222222-2222-2222-2222-222222222222",
        roles=["platform_admin"],
        permissions=["*"],
        settings=test_settings,
    )


@pytest.fixture
def viewer_token(test_settings: Settings) -> str:
    return create_access_token(
        subject="viewer@docintel.local",
        tenant_id="11111111-1111-1111-1111-111111111111",
        roles=["viewer"],
        permissions=["documents:read"],
        settings=test_settings,
    )
