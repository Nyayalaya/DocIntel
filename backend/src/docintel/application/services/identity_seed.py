"""Backward-compatible seed entrypoint delegating to modular seeders."""

import asyncio

from sqlalchemy.ext.asyncio import AsyncSession

from docintel.config.settings import Settings, get_settings
from docintel.infrastructure.database.session import get_session_factory
from docintel.application.services.identity_seeders.runner import run_all_seeders


async def seed_rbac_and_bootstrap(session: AsyncSession, settings: Settings) -> None:
    """Run all identity, RBAC, tenant, and user seeders idempotently."""
    await run_all_seeders(session, settings)


async def _run_cli() -> None:
    settings = get_settings()
    factory = get_session_factory(settings)
    async with factory() as session:
        await seed_rbac_and_bootstrap(session, settings)


if __name__ == "__main__":
    asyncio.run(_run_cli())
