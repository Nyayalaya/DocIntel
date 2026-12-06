"""api_credential_governance

Revision ID: 20261206_0010
Revises: 20261206_0009
Create Date: 2026-12-06 15:20:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261206_0010"
down_revision: Union[str, Sequence[str], None] = "20261206_0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "integration_credentials",
        sa.Column("key_version", sa.Integer(), server_default="1", nullable=False),
    )
    op.add_column(
        "integration_credentials",
        sa.Column("status", sa.String(length=32), server_default="active", nullable=False),
    )
    op.add_column(
        "integration_credentials",
        sa.Column("grace_expires_at_utc", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "integration_credentials",
        sa.Column(
            "ip_allowlist",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(
        "integration_credentials",
        sa.Column("rate_limit_rpm", sa.Integer(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("integration_credentials", "rate_limit_rpm")
    op.drop_column("integration_credentials", "ip_allowlist")
    op.drop_column("integration_credentials", "grace_expires_at_utc")
    op.drop_column("integration_credentials", "status")
    op.drop_column("integration_credentials", "key_version")
