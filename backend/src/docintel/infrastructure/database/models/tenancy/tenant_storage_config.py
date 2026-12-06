"""TenantStorageConfig ORM model for per-tenant BYOS and platform-managed storage."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from docintel.infrastructure.database.base import (
    AuditUserMixin,
    Base,
    UTCTimestampMixin,
    UUIDPrimaryKeyMixin,
)


class TenantStorageConfig(UUIDPrimaryKeyMixin, UTCTimestampMixin, AuditUserMixin, Base):
    """Per-tenant configurable document storage profile (Google Drive, S3, Azure Blob, or Platform)."""

    __tablename__ = "tenant_storage_configs"
    __table_args__ = (
        Index("ix_tenant_storage_configs_tenant_default", "tenant_id", "is_default"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider_type: Mapped[str] = mapped_column(String(40), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    manage_by_platform: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    config_json: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    encrypted_credentials: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_tested_at_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_test_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    last_test_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
