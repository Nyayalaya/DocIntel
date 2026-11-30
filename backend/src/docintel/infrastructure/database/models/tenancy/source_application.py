"""SourceApplication ORM model."""

import uuid

from sqlalchemy import Boolean, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from docintel.infrastructure.database.base import (
    AuditUserMixin,
    Base,
    UTCTimestampMixin,
    UUIDPrimaryKeyMixin,
)


class SourceApplication(UUIDPrimaryKeyMixin, UTCTimestampMixin, AuditUserMixin, Base):
    """Registered consuming applications (e.g., external ERP, MES, legal, water apps)."""

    __tablename__ = "source_applications"
    __table_args__ = (
        Index("ix_source_apps_tenant_code", "tenant_id", "code", unique=True),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    authentication_type: Mapped[str] = mapped_column(
        String(50), default="client_credentials", nullable=False
    )
    allowed_operations: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
