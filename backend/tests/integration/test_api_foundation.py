"""API foundation integration tests (startup, health, auth, correlation ID)."""

from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from docintel.config.settings import Settings, get_settings
from docintel.main import create_app


@pytest.fixture
def api_app(test_settings: Settings):
    app = create_app(test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    return app


async def test_liveness_returns_envelope_and_correlation_id(api_app) -> None:
    async with AsyncClient(transport=ASGITransport(app=api_app), base_url="http://test") as client:
        resp = await client.get("/health/live", headers={"X-Correlation-ID": "trace-123"})

    assert resp.status_code == 200
    assert resp.headers["X-Correlation-ID"] == "trace-123"
    body = resp.json()
    assert body["success"] is True
    assert body["traceId"] == "trace-123"
    assert body["data"]["status"] == "alive"
    assert body["data"]["service"] == "DocIntel"


async def test_readiness_returns_503_when_db_unavailable(api_app) -> None:
    with patch(
        "docintel.presentation.api.health.check_database_health",
        new=AsyncMock(return_value=(False, "ConnectionRefusedError")),
    ):
        async with AsyncClient(transport=ASGITransport(app=api_app), base_url="http://test") as client:
            resp = await client.get("/health/ready")

    assert resp.status_code == 503
    body = resp.json()
    assert body["data"]["status"] == "degraded"


async def test_readiness_returns_200_when_db_ok(api_app) -> None:
    with patch(
        "docintel.presentation.api.health.check_database_health",
        new=AsyncMock(return_value=(True, None)),
    ):
        async with AsyncClient(transport=ASGITransport(app=api_app), base_url="http://test") as client:
            resp = await client.get("/health/ready")

    assert resp.status_code == 200
    assert resp.json()["data"]["status"] == "ready"


async def test_system_info_returns_docintel_identity(api_app) -> None:
    async with AsyncClient(transport=ASGITransport(app=api_app), base_url="http://test") as client:
        resp = await client.get("/api/v1/system/info")

    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["product"] == "DocIntel™"
    assert data["tagline"] == "One Document Intelligence Platform. Any Industry. Any Application."


async def test_auth_session_requires_credentials(api_app) -> None:
    async with AsyncClient(transport=ASGITransport(app=api_app), base_url="http://test") as client:
        resp = await client.get("/api/v1/auth/session")

    assert resp.status_code == 401
    assert resp.json()["success"] is False
    assert resp.json()["error"]["code"] == "UNAUTHORIZED"


async def test_auth_session_returns_tenant_context(api_app, admin_token: str) -> None:
    async with AsyncClient(transport=ASGITransport(app=api_app), base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/auth/session",
            headers={"Authorization": f"Bearer {admin_token}"},
        )

    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["tenant_id"] == "11111111-1111-1111-1111-111111111111"
    assert data["subject"] == "admin@docintel.local"


async def test_dev_token_endpoint_disabled_in_non_dev(api_app) -> None:
    async with AsyncClient(transport=ASGITransport(app=api_app), base_url="http://test") as client:
        resp = await client.post("/api/v1/auth/dev-token", json={})

    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "DEV_AUTH_DISABLED"
