"""Orchestrator running all identity and RBAC seeders in dependency order."""

import asyncio

from sqlalchemy.ext.asyncio import AsyncSession

from docintel.config.settings import Settings, get_settings
from docintel.infrastructure.database.session import get_session_factory
from docintel.application.services.identity_seeders.permission_seeder import PermissionSeeder
from docintel.application.services.identity_seeders.role_seeder import RoleSeeder
from docintel.application.services.identity_seeders.tenant_seeder import TenantSeeder
from docintel.application.services.identity_seeders.user_seeder import UserSeeder


async def run_all_seeders(
    session: AsyncSession,
    settings: Settings,
    *,
    reset_default_user_password: bool = False,
) -> None:
    """Run PermissionSeeder, RoleSeeder, TenantSeeder, and UserSeeder in order."""
    await PermissionSeeder().seed(session, settings)
    await RoleSeeder().seed(session, settings)
    await TenantSeeder().seed(session, settings)
    await UserSeeder(reset_password=reset_default_user_password).seed(session, settings)
    await session.commit()


async def _main() -> None:
    settings = get_settings()
    factory = get_session_factory(settings)
    async with factory() as session:
        await run_all_seeders(session, settings)


if __name__ == "__main__":
    asyncio.run(_main())
