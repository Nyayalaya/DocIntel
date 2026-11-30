"""ExtractionResult ORM model."""

import uuid

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from docintel.infrastructure.database.base import (
    AuditUserMixin,
    Base,
    UTCTimestampMixin,
    UUIDPrimaryKeyMixin,
)


class ExtractionResult(UUIDPrimaryKeyMixin, UTCTimestampMixin, AuditUserMixin, Base):
    """Structured extraction output for a document."""

    __tablename__ = "extraction_results"

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    extraction_schema_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("extraction_schemas.id"), nullable=False
    )
    schema_version: Mapped[str] = mapped_column(String(32), nullable=False)
    result_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    validation_status: Mapped[str] = mapped_column(String(40), default="pending", nullable=False)
    review_status: Mapped[str] = mapped_column(String(40), default="pending", nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
