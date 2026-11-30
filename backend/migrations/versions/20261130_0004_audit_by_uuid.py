"""audit_by_uuid

Revision ID: 20261130_0004
Revises: 20261130_0003
Create Date: 2026-11-30 18:46:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261130_0004"
down_revision: Union[str, Sequence[str], None] = "20261130_0003"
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


def upgrade() -> None:
    for table in _MUTABLE_TABLES:
        op.alter_column(
            table,
            "created_by",
            existing_type=sa.String(length=200),
            type_=postgresql.UUID(as_uuid=True),
            postgresql_using="CASE WHEN created_by ~ '^[0-9a-fA-F-]{36}$' THEN created_by::uuid ELSE NULL END",
            existing_nullable=True,
        )
        op.alter_column(
            table,
            "updated_by",
            existing_type=sa.String(length=200),
            type_=postgresql.UUID(as_uuid=True),
            postgresql_using="CASE WHEN updated_by ~ '^[0-9a-fA-F-]{36}$' THEN updated_by::uuid ELSE NULL END",
            existing_nullable=True,
        )


def downgrade() -> None:
    for table in _MUTABLE_TABLES:
        op.alter_column(
            table,
            "updated_by",
            existing_type=postgresql.UUID(as_uuid=True),
            type_=sa.String(length=200),
            postgresql_using="updated_by::text",
            existing_nullable=True,
        )
        op.alter_column(
            table,
            "created_by",
            existing_type=postgresql.UUID(as_uuid=True),
            type_=sa.String(length=200),
            postgresql_using="created_by::text",
            existing_nullable=True,
        )
