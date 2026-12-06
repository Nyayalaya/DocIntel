"""DTO mappers for authentication responses."""

from docintel.application.services.tenant_policy_service import (
    resolve_enabled_feature_keys_from_settings,
)
from docintel.infrastructure.database.models import User
from docintel.presentation.api.v1.identity_schemas import (
    AuthSessionOut,
    TenantSummary,
    UserProfileOut,
    WorkspaceSummary,
)


def to_session_out(result: dict) -> AuthSessionOut:
    """Convert internal auth result dictionary to AuthSessionOut DTO."""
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
        enabled_features=resolve_enabled_feature_keys_from_settings(active_tenant.settings_json),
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
