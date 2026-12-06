"""Abstract base contract for database seeders."""

from abc import ABC, abstractmethod

from sqlalchemy.ext.asyncio import AsyncSession

from docintel.config.settings import Settings


class BaseSeeder(ABC):
    """Base class for idempotent database seeders."""

    @abstractmethod
    async def seed(self, session: AsyncSession, settings: Settings) -> None:
        """Execute idempotent seed logic."""
