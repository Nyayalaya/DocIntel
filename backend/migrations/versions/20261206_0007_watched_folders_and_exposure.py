"""watched_folders_and_exposure

Revision ID: 20261206_0007
Revises: 20261206_0006
Create Date: 2026-12-06 12:45:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261206_0007"
down_revision: Union[str, Sequence[str], None] = "20261206_0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "documents",
        sa.Column(
            "data_exposed_status",
            sa.String(length=32),
            server_default="pending",
            nullable=False,
        ),
    )
    op.add_column(
        "documents",
        sa.Column("first_exposed_at_utc", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column("last_exposed_at_utc", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_documents_tenant_sha256", "documents", ["tenant_id", "sha256"])

    op.create_table(
        "watched_folders",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "workspace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workspaces.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "source_application_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("source_applications.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("folder_path", sa.String(length=512), nullable=False),
        sa.Column("processed_folder_path", sa.String(length=512), nullable=True),
        sa.Column(
            "file_patterns",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[\"*.pdf\", \"*.png\", \"*.jpg\", \"*.jpeg\", \"*.tiff\"]'::jsonb"),
            nullable=False,
        ),
        sa.Column("document_type_hint", sa.String(length=128), nullable=True),
        sa.Column("schema_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("callback_url", sa.String(length=512), nullable=True),
        sa.Column("platform_code", sa.String(length=64), nullable=True),
        sa.Column("poll_interval_seconds", sa.Integer(), server_default="15", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("last_polled_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_index("ix_watched_folders_tenant_id", "watched_folders", ["tenant_id"])
    op.create_index(
        "ix_watched_folders_tenant_active",
        "watched_folders",
        ["tenant_id", "is_active"],
    )


def downgrade() -> None:
    op.drop_index("ix_watched_folders_tenant_active", table_name="watched_folders")
    op.drop_index("ix_watched_folders_tenant_id", table_name="watched_folders")
    op.drop_table("watched_folders")

    op.drop_index("ix_documents_tenant_sha256", table_name="documents")
    op.drop_column("documents", "last_exposed_at_utc")
    op.drop_column("documents", "first_exposed_at_utc")
    op.drop_column("documents", "data_exposed_status")
