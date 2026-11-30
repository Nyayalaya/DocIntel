"""auth_rbac_multitenancy

Revision ID: 20261130_0002
Revises: 20261130_0001
Create Date: 2026-11-30 17:35:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261130_0002"
down_revision: Union[str, Sequence[str], None] = "20261130_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Extend existing tables
    op.add_column("tenants", sa.Column("display_name", sa.String(length=200), nullable=True))
    op.add_column("tenants", sa.Column("email", sa.String(length=255), nullable=True))
    op.add_column("tenants", sa.Column("contact_number", sa.String(length=64), nullable=True))
    op.add_column("tenants", sa.Column("settings_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True))

    op.add_column("workspaces", sa.Column("description", sa.Text(), nullable=True))
    op.add_column(
        "workspaces",
        sa.Column("is_default", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column("workspaces", sa.Column("settings_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True))

    op.add_column("source_applications", sa.Column("description", sa.Text(), nullable=True))
    op.add_column(
        "source_applications",
        sa.Column(
            "authentication_type",
            sa.String(length=50),
            server_default="client_credentials",
            nullable=False,
        ),
    )
    op.add_column(
        "source_applications",
        sa.Column("allowed_operations", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )

    op.add_column("integration_credentials", sa.Column("client_id", sa.String(length=128), nullable=True))
    op.add_column("integration_credentials", sa.Column("secret_hash", sa.String(length=255), nullable=True))
    op.add_column("integration_credentials", sa.Column("label", sa.String(length=120), nullable=True))
    op.add_column("integration_credentials", sa.Column("expires_at_utc", sa.DateTime(timezone=True), nullable=True))
    op.add_column("integration_credentials", sa.Column("revoked_at_utc", sa.DateTime(timezone=True), nullable=True))
    op.add_column("integration_credentials", sa.Column("last_used_at_utc", sa.DateTime(timezone=True), nullable=True))
    op.alter_column("integration_credentials", "secret_reference", existing_type=sa.String(length=255), nullable=True)
    op.create_unique_constraint(
        op.f("uq_integration_credentials_client_id"), "integration_credentials", ["client_id"]
    )

    # Users
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("first_name", sa.String(length=100), nullable=False),
        sa.Column("last_name", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("email_verified", sa.Boolean(), nullable=False),
        sa.Column("failed_login_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("locked_until_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    # UserTenantAccess
    op.create_table(
        "user_tenant_access",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False),
        sa.Column("created_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name=op.f("fk_user_tenant_access_tenant_id_tenants"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_user_tenant_access_user_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_tenant_access")),
    )
    op.create_index("ix_user_tenant_access_user_tenant", "user_tenant_access", ["user_id", "tenant_id"], unique=True)

    # UserWorkspaceAccess
    op.create_table(
        "user_workspace_access",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name=op.f("fk_user_workspace_access_tenant_id_tenants"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_user_workspace_access_user_id_users"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name=op.f("fk_user_workspace_access_workspace_id_workspaces"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_workspace_access")),
    )
    op.create_index("ix_user_workspace_access_user_ws", "user_workspace_access", ["user_id", "workspace_id"], unique=True)
    op.create_index("ix_user_workspace_access_tenant", "user_workspace_access", ["tenant_id"], unique=False)

    # Roles & Permissions
    op.create_table(
        "roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_system", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name=op.f("fk_roles_tenant_id_tenants"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_roles")),
    )
    op.create_index("ix_roles_tenant_code", "roles", ["tenant_id", "code"], unique=True)

    op.create_table(
        "permissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_permissions")),
        sa.UniqueConstraint("code", name=op.f("uq_permissions_code")),
    )

    op.create_table(
        "role_permissions",
        sa.Column("role_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("permission_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["permission_id"], ["permissions.id"], name=op.f("fk_role_permissions_permission_id_permissions"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], name=op.f("fk_role_permissions_role_id_roles"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("role_id", "permission_id", name=op.f("pk_role_permissions")),
    )

    op.create_table(
        "user_role_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], name=op.f("fk_user_role_assignments_role_id_roles"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name=op.f("fk_user_role_assignments_tenant_id_tenants"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_user_role_assignments_user_id_users"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name=op.f("fk_user_role_assignments_workspace_id_workspaces"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_role_assignments")),
    )
    op.create_index(
        "ix_user_role_assignments_unique",
        "user_role_assignments",
        ["tenant_id", "user_id", "role_id", "workspace_id"],
        unique=True,
    )

    # Refresh sessions & action tokens
    op.create_table(
        "refresh_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("token_family_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_agent", sa.String(length=512), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("expires_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name=op.f("fk_refresh_sessions_tenant_id_tenants"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_refresh_sessions_user_id_users"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name=op.f("fk_refresh_sessions_workspace_id_workspaces"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_refresh_sessions")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_refresh_sessions_token_hash")),
    )
    op.create_index("ix_refresh_sessions_user_family", "refresh_sessions", ["user_id", "token_family_id"], unique=False)

    op.create_table(
        "auth_action_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("token_type", sa.String(length=32), nullable=False),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("expires_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name=op.f("fk_auth_action_tokens_tenant_id_tenants"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_auth_action_tokens_user_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_auth_action_tokens")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_auth_action_tokens_token_hash")),
    )
    op.create_index("ix_auth_action_tokens_user_type", "auth_action_tokens", ["user_id", "token_type"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_auth_action_tokens_user_type", table_name="auth_action_tokens")
    op.drop_table("auth_action_tokens")
    op.drop_index("ix_refresh_sessions_user_family", table_name="refresh_sessions")
    op.drop_table("refresh_sessions")
    op.drop_index("ix_user_role_assignments_unique", table_name="user_role_assignments")
    op.drop_table("user_role_assignments")
    op.drop_table("role_permissions")
    op.drop_table("permissions")
    op.drop_index("ix_roles_tenant_code", table_name="roles")
    op.drop_table("roles")
    op.drop_index("ix_user_workspace_access_tenant", table_name="user_workspace_access")
    op.drop_index("ix_user_workspace_access_user_ws", table_name="user_workspace_access")
    op.drop_table("user_workspace_access")
    op.drop_index("ix_user_tenant_access_user_tenant", table_name="user_tenant_access")
    op.drop_table("user_tenant_access")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")

    op.drop_constraint(op.f("uq_integration_credentials_client_id"), "integration_credentials", type_="unique")
    op.alter_column("integration_credentials", "secret_reference", existing_type=sa.String(length=255), nullable=False)
    for col in ("last_used_at_utc", "revoked_at_utc", "expires_at_utc", "label", "secret_hash", "client_id"):
        op.drop_column("integration_credentials", col)
    for col in ("allowed_operations", "authentication_type", "description"):
        op.drop_column("source_applications", col)
    for col in ("settings_json", "is_default", "description"):
        op.drop_column("workspaces", col)
    for col in ("settings_json", "contact_number", "email", "display_name"):
        op.drop_column("tenants", col)
