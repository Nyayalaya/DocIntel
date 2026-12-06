"""ApiUsageEvent ORM model for per-tenant and per-credential API consumption analytics."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from docintel.infrastructure.database.base import Base, UUIDPrimaryKeyMixin


class ApiUsageEvent(UUIDPrimaryKeyMixin, Base):
    """Immutable API request telemetry record for billing, rate-limit, and usage dashboards."""

    __tablename__ = "api_usage_events"
    __table_args__ = (
        Index("ix_api_usage_events_tenant_created", "tenant_id", "created_at"),
        Index("ix_api_usage_events_feature_created", "feature_code", "created_at"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    credential_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    endpoint: Mapped[str] = mapped_column(String(255), nullable=False)
    method: Mapped[str] = mapped_column(String(16), nullable=False)
    feature_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    bytes_in: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    bytes_out: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    tokens_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
