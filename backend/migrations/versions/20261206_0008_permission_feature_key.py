"""permission_feature_key

Revision ID: 20261206_0008
Revises: 20261206_0007
Create Date: 2026-12-06 14:05:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261206_0008"
down_revision: Union[str, Sequence[str], None] = "20261206_0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "permissions",
        sa.Column("feature_key", sa.String(length=64), nullable=True),
    )
    op.create_index("ix_permissions_feature_key", "permissions", ["feature_key"])

    # Backfill feature_key links for existing seeded permissions
    op.execute(
        "UPDATE permissions SET feature_key = 'hitl_review_queue' "
        "WHERE code IN ('document.review', 'document.approve', 'document.reject')"
    )
    op.execute(
        "UPDATE permissions SET feature_key = 'api_ingest' "
        "WHERE code IN ('integration.read', 'integration.manage')"
    )
    op.execute(
        "UPDATE permissions SET feature_key = 'audit_logs' "
        "WHERE code = 'audit.read'"
    )


def downgrade() -> None:
    op.drop_index("ix_permissions_feature_key", table_name="permissions")
    op.drop_column("permissions", "feature_key")
