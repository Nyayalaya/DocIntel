"""Integration tests for Phase 1 authentication, RBAC, multi-tenancy, and source apps."""

import os
import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from docintel.config.settings import get_settings
from docintel.config.security import create_access_token
from docintel.infrastructure.database.models import (
    Tenant,
    Workspace,
)
from docintel.infrastructure.database.session import dispose_engine, get_session_factory
from docintel.main import create_app
from docintel.application.services.identity_seed import seed_rbac_and_bootstrap


@pytest.mark.skipif(
    os.getenv("DOCINTEL_RUN_DB_TESTS") != "1",
    reason="Set DOCINTEL_RUN_DB_TESTS=1 to run PostgreSQL-backed auth & tenancy tests.",
)
class TestAuthAndTenancyIntegration:
    @pytest.fixture(autouse=True)
    async def _setup_db(self):
        settings = get_settings()
        factory = get_session_factory(settings)
        async with factory() as session:
            await seed_rbac_and_bootstrap(session, settings)
        yield
        await dispose_engine()

    async def test_login_success_sets_cookies_and_returns_session(self) -> None:
        settings = get_settings()
        app = create_app(settings)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            res = await client.post(
                "/api/v1/auth/login",
                json={
                    "email": settings.bootstrap_admin_email,
                    "password": settings.bootstrap_admin_password,
                },
            )
            assert res.status_code == 200
            body = res.json()
            assert body["success"] is True
            assert body["data"]["user"]["email"] == settings.bootstrap_admin_email
            assert "platform_admin" in body["data"]["roles"]
            assert "tenant.manage" in body["data"]["permissions"]
            assert "docintel_access_token" in res.cookies
            assert "docintel_refresh_token" in res.cookies
            assert "docintel_csrf_token" in res.cookies

    async def test_invalid_credentials_rejected(self) -> None:
        settings = get_settings()
        app = create_app(settings)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            res = await client.post(
                "/api/v1/auth/login",
                json={"email": settings.bootstrap_admin_email, "password": "WrongPassword!"},
            )
            assert res.status_code == 401
            assert res.json()["error"]["code"] == "UNAUTHORIZED"

    async def test_csrf_enforced_for_cookie_state_change(self) -> None:
        settings = get_settings()
        app = create_app(settings)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            login_res = await client.post(
                "/api/v1/auth/login",
                json={
                    "email": settings.bootstrap_admin_email,
                    "password": settings.bootstrap_admin_password,
                },
            )
            assert login_res.status_code == 200
            csrf_token = login_res.json()["data"]["csrf_token"]

            # Missing X-CSRF-Token on POST with cookie auth -> 403 CSRF_INVALID
            bad_res = await client.post(
                "/api/v1/workspaces",
                json={"code": f"ws-{uuid.uuid4().hex[:6]}", "name": "Blocked WS"},
            )
            assert bad_res.status_code == 403
            assert bad_res.json()["error"]["code"] == "CSRF_INVALID"

            # Valid X-CSRF-Token -> 201 Created
            ok_res = await client.post(
                "/api/v1/workspaces",
                headers={"X-CSRF-Token": csrf_token},
                json={"code": f"ws-{uuid.uuid4().hex[:6]}", "name": "Allowed WS"},
            )
            assert ok_res.status_code == 201

    async def test_refresh_rotation_and_reuse_detection(self) -> None:
        settings = get_settings()
        app = create_app(settings)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            login_res = await client.post(
                "/api/v1/auth/login",
                json={
                    "email": settings.bootstrap_admin_email,
                    "password": settings.bootstrap_admin_password,
                },
            )
            old_refresh = login_res.cookies["docintel_refresh_token"]

            refresh_res = await client.post("/api/v1/auth/refresh")
            assert refresh_res.status_code == 200
            assert refresh_res.cookies["docintel_refresh_token"] != old_refresh

            # Replay old refresh token -> 401 and revokes family
            client.cookies.set("docintel_refresh_token", old_refresh)
            replay_res = await client.post("/api/v1/auth/refresh")
            assert replay_res.status_code == 401

    async def test_forgot_and_reset_password_flow(self) -> None:
        settings = get_settings()
        app = create_app(settings)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # Non-existent email returns identical generic 200
            r1 = await client.post(
                "/api/v1/auth/forgot-password",
                json={"email": "nonexistent@example.com"},
            )
            assert r1.status_code == 200

            # Existing email returns identical generic 200
            r2 = await client.post(
                "/api/v1/auth/forgot-password",
                json={"email": settings.bootstrap_admin_email},
            )
            assert r2.status_code == 200
            assert r1.json()["data"]["message"] == r2.json()["data"]["message"]

            # Invalid reset token rejected
            bad_reset = await client.post(
                "/api/v1/auth/reset-password",
                json={"token": "invalid-token-value-123456", "new_password": "NewPassword@123"},
            )
            assert bad_reset.status_code == 401

    async def test_role_authorization_and_tenant_isolation(self) -> None:
        settings = get_settings()
        app = create_app(settings)
        factory = get_session_factory(settings)

        # Create two isolated tenants in DB
        async with factory() as session:
            t_a = Tenant(code=f"ta-{uuid.uuid4().hex[:6]}", name="Tenant A", is_active=True)
            t_b = Tenant(code=f"tb-{uuid.uuid4().hex[:6]}", name="Tenant B", is_active=True)
            session.add_all([t_a, t_b])
            await session.flush()
            ws_b = Workspace(tenant_id=t_b.id, code="wsb", name="WS B", is_active=True)
            session.add(ws_b)
            await session.commit()
            tenant_a_id, tenant_b_id, ws_b_id = str(t_a.id), str(t_b.id), str(ws_b.id)

        # Token scoped to Tenant A with read_only permissions
        ro_token = create_access_token(
            subject="ro@tenanta.local",
            tenant_id=tenant_a_id,
            roles=["read_only"],
            permissions=["workspace.read", "document.read"],
            settings=settings,
        )
        # Token scoped to Tenant A with workspace.manage
        mgr_token = create_access_token(
            subject="mgr@tenanta.local",
            tenant_id=tenant_a_id,
            roles=["tenant_admin"],
            permissions=["workspace.read", "workspace.manage", "tenant.read"],
            settings=settings,
        )

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # Read-only user cannot create workspace -> 403
            r_forbid = await client.post(
                "/api/v1/workspaces",
                headers={"Authorization": f"Bearer {ro_token}"},
                json={"code": "wsa", "name": "WS A"},
            )
            assert r_forbid.status_code == 403

            # Tenant A admin cannot access Tenant B workspace -> 404 (isolated)
            r_cross_ws = await client.get(
                f"/api/v1/workspaces/{ws_b_id}",
                headers={"Authorization": f"Bearer {mgr_token}"},
            )
            assert r_cross_ws.status_code == 404

            # Tenant A admin cannot read Tenant B -> 403
            r_cross_tenant = await client.get(
                f"/api/v1/tenants/{tenant_b_id}",
                headers={"Authorization": f"Bearer {mgr_token}"},
            )
            assert r_cross_tenant.status_code == 403

    async def test_user_invitation_and_source_application_credentials(self) -> None:
        settings = get_settings()
        app = create_app(settings)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            login_res = await client.post(
                "/api/v1/auth/login",
                json={
                    "email": settings.bootstrap_admin_email,
                    "password": settings.bootstrap_admin_password,
                },
            )
            access_token = login_res.json()["data"]["access_token"]
            headers = {"Authorization": f"Bearer {access_token}"}

            # Invite user
            invite_email = f"invited-{uuid.uuid4().hex[:6]}@docintel.local"
            inv_res = await client.post(
                "/api/v1/users/invitations",
                headers=headers,
                json={"first_name": "Inv", "last_name": "User", "email": invite_email},
            )
            assert inv_res.status_code == 201
            assert inv_res.json()["data"]["email"] == invite_email

            # Register source application + generate credentials + authenticate + revoke
            app_code = f"erp-{uuid.uuid4().hex[:6]}"
            sa_res = await client.post(
                "/api/v1/source-applications",
                headers=headers,
                json={"code": app_code, "name": "External ERP", "allowed_operations": ["document.upload"]},
            )
            assert sa_res.status_code == 201
            app_id = sa_res.json()["data"]["id"]

            cred_res = await client.post(
                f"/api/v1/source-applications/{app_id}/credentials",
                headers=headers,
                json={"label": "primary"},
            )
            assert cred_res.status_code == 201
            client_id = cred_res.json()["data"]["client_id"]
            client_secret = cred_res.json()["data"]["client_secret"]
            assert client_secret.startswith("disec_")

            # Exchange for M2M token
            tok_res = await client.post(
                "/api/v1/auth/client-token",
                json={"client_id": client_id, "client_secret": client_secret},
            )
            assert tok_res.status_code == 200
            assert tok_res.json()["data"]["source_application_id"] == app_id

            # Revoke credentials -> subsequent token exchange rejected
            rev_res = await client.post(
                f"/api/v1/source-applications/{app_id}/revoke-credentials",
                headers=headers,
            )
            assert rev_res.status_code == 200

            tok_after = await client.post(
                "/api/v1/auth/client-token",
                json={"client_id": client_id, "client_secret": client_secret},
            )
            assert tok_after.status_code == 401
