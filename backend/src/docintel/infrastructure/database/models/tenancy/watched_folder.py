"""WatchedFolder ORM model for tenant-scoped scanner/folder auto-ingestion."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from docintel.infrastructure.database.base import (
    AuditUserMixin,
    Base,
    UTCTimestampMixin,
    UUIDPrimaryKeyMixin,
)


class WatchedFolder(UUIDPrimaryKeyMixin, UTCTimestampMixin, AuditUserMixin, Base):
    """Tenant-configured folder monitored by background workers for scanned documents."""

    __tablename__ = "watched_folders"
    __table_args__ = (
        Index("ix_watched_folders_tenant_active", "tenant_id", "is_active"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="SET NULL"), nullable=True
    )
    source_application_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("source_applications.id", ondelete="SET NULL"),
        nullable=True,
    )
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    folder_path: Mapped[str] = mapped_column(String(512), nullable=False)
    processed_folder_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    file_patterns: Mapped[list[str]] = mapped_column(
        JSONB, default=lambda: ["*.pdf", "*.png", "*.jpg", "*.jpeg", "*.tiff"], nullable=False
    )
    document_type_hint: Mapped[str | None] = mapped_column(String(128), nullable=True)
    schema_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    callback_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    platform_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    poll_interval_seconds: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_polled_at_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
