"""SubscriptionPlan ORM model (Starter, Professional, Enterprise, Custom)."""

from sqlalchemy import Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from docintel.infrastructure.database.base import Base, UTCTimestampMixin, UUIDPrimaryKeyMixin


class SubscriptionPlan(UUIDPrimaryKeyMixin, UTCTimestampMixin, Base):
    """Commercial subscription plan defining default quotas and security policies."""

    __tablename__ = "subscription_plans"

    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    tier_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    limits_json: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    security_policy_json: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
