"""rename_timestamps_add_audit_by

Revision ID: 20261130_0003
Revises: 20261130_0002
Create Date: 2026-11-30 18:43:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261130_0003"
down_revision: Union[str, Sequence[str], None] = "20261130_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_MUTABLE_TABLES = (
    "tenants",
    "workspaces",
    "source_applications",
    "integration_credentials",
    "documents",
    "extraction_results",
    "users",
    "roles",
)

_APPEND_ONLY_CREATED_TABLES = (
    "document_pages",
    "extraction_schemas",
    "audit_events",
    "user_tenant_access",
    "user_workspace_access",
    "user_role_assignments",
    "refresh_sessions",
    "auth_action_tokens",
)


def upgrade() -> None:
    for table in _MUTABLE_TABLES:
        op.alter_column(table, "created_at_utc", new_column_name="created_at")
        op.alter_column(table, "updated_at_utc", new_column_name="updated_at")
        op.add_column(table, sa.Column("created_by", sa.String(length=200), nullable=True))
        op.add_column(table, sa.Column("updated_by", sa.String(length=200), nullable=True))

    for table in _APPEND_ONLY_CREATED_TABLES:
        op.alter_column(table, "created_at_utc", new_column_name="created_at")


def downgrade() -> None:
    for table in _APPEND_ONLY_CREATED_TABLES:
        op.alter_column(table, "created_at", new_column_name="created_at_utc")

    for table in _MUTABLE_TABLES:
        op.drop_column(table, "updated_by")
        op.drop_column(table, "created_by")
        op.alter_column(table, "updated_at", new_column_name="updated_at_utc")
        op.alter_column(table, "created_at", new_column_name="created_at_utc")
