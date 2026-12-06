"""tenant_storage_and_bge_m3_vectors

Revision ID: 20261206_0005
Revises: 20261130_0004
Create Date: 2026-12-06 12:15:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261206_0005"
down_revision: Union[str, Sequence[str], None] = "20261130_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Per-tenant configurable storage profiles (BYOS + platform-managed)
    op.create_table(
        "tenant_storage_configs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("provider_type", sa.String(length=40), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column(
            "manage_by_platform", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("is_default", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "config_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("encrypted_credentials", sa.Text(), nullable=True),
        sa.Column("last_tested_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_test_status", sa.String(length=40), nullable=True),
        sa.Column("last_test_message", sa.String(length=500), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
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
    op.create_index(
        "ix_tenant_storage_configs_tenant_id",
        "tenant_storage_configs",
        ["tenant_id"],
    )
    op.create_index(
        "ix_tenant_storage_configs_tenant_default",
        "tenant_storage_configs",
        ["tenant_id", "is_default"],
    )

    # 2. Record storage provider + profile provenance on each Document
    op.add_column(
        "documents",
        sa.Column(
            "storage_provider",
            sa.String(length=40),
            server_default="platform_managed",
            nullable=False,
        ),
    )
    op.add_column(
        "documents",
        sa.Column(
            "storage_profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenant_storage_configs.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )

    # 3. Document chunks system-of-record + pgvector (BGE-M3 1024-dim) + full-text GIN
    op.create_table(
        "document_chunks",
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
            "document_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("section_title", sa.String(length=255), nullable=True),
        sa.Column("chunk_type", sa.String(length=32), server_default="text", nullable=False),
        sa.Column("content_text", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("token_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("bbox_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "embedding_model", sa.String(length=100), server_default="BAAI/bge-m3", nullable=False
        ),
        sa.Column("embedding_dim", sa.Integer(), server_default="1024", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_document_chunks_tenant_id", "document_chunks", ["tenant_id"])
    op.create_index("ix_document_chunks_document_id", "document_chunks", ["document_id"])
    op.create_index("ix_document_chunks_content_hash", "document_chunks", ["content_hash"])
    op.create_index(
        "ix_document_chunks_tenant_workspace",
        "document_chunks",
        ["tenant_id", "workspace_id"],
    )
    op.create_index(
        "ix_document_chunks_doc_page_idx",
        "document_chunks",
        ["document_id", "page_number", "chunk_index"],
    )

    # Enable pgvector and add native vector(1024) + HNSW + tsvector GIN indexes
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("ALTER TABLE document_chunks ADD COLUMN embedding vector(1024)")
    op.execute(
        "CREATE INDEX ix_document_chunks_embedding_hnsw "
        "ON document_chunks USING hnsw (embedding vector_cosine_ops) "
        "WITH (m = 16, ef_construction = 64)"
    )
    op.execute(
        "ALTER TABLE document_chunks ADD COLUMN search_tsv tsvector "
        "GENERATED ALWAYS AS (to_tsvector('simple', coalesce(content_text, ''))) STORED"
    )
    op.execute(
        "CREATE INDEX ix_document_chunks_search_tsv ON document_chunks USING gin (search_tsv)"
    )
    op.execute(
        "CREATE INDEX ix_document_pages_text_fts ON document_pages "
        "USING gin (to_tsvector('simple', coalesce(extraction_result->>'text', '')))"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_document_pages_text_fts")
    op.execute("DROP INDEX IF EXISTS ix_document_chunks_search_tsv")
    op.execute("DROP INDEX IF EXISTS ix_document_chunks_embedding_hnsw")
    op.drop_index("ix_document_chunks_doc_page_idx", table_name="document_chunks")
    op.drop_index("ix_document_chunks_tenant_workspace", table_name="document_chunks")
    op.drop_index("ix_document_chunks_content_hash", table_name="document_chunks")
    op.drop_index("ix_document_chunks_document_id", table_name="document_chunks")
    op.drop_index("ix_document_chunks_tenant_id", table_name="document_chunks")
    op.drop_table("document_chunks")

    op.drop_column("documents", "storage_profile_id")
    op.drop_column("documents", "storage_provider")

    op.drop_index("ix_tenant_storage_configs_tenant_default", table_name="tenant_storage_configs")
    op.drop_index("ix_tenant_storage_configs_tenant_id", table_name="tenant_storage_configs")
    op.drop_table("tenant_storage_configs")
