"""Seeder for the default organization tenant and default workspace."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.config.settings import Settings
from docintel.infrastructure.database.models.tenancy import Tenant, Workspace
from docintel.application.services.identity_seeders.base import BaseSeeder


class TenantSeeder(BaseSeeder):
    """Idempotently seeds the default tenant and default workspace."""

    async def seed(self, session: AsyncSession, settings: Settings) -> tuple[Tenant, Workspace]:
        tenant = (
            await session.execute(select(Tenant).where(Tenant.code == "default"))
        ).scalar_one_or_none()
        if tenant is None:
            tenant = Tenant(
                code="default",
                name="Default Organization",
                display_name="Default Organization",
                email=settings.bootstrap_admin_email,
                is_active=True,
            )
            session.add(tenant)
            await session.flush()

        workspace = (
            await session.execute(
                select(Workspace).where(
                    Workspace.tenant_id == tenant.id, Workspace.code == "default"
                )
            )
        ).scalar_one_or_none()
        if workspace is None:
            workspace = Workspace(
                tenant_id=tenant.id,
                code="default",
                name="Default Workspace",
                description="Default workspace for DocIntel™",
                is_default=True,
                is_active=True,
            )
            session.add(workspace)
            await session.flush()

        return tenant, workspace
