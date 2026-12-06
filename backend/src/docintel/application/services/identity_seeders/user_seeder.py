"""Seeder for creating or resetting a default user and password."""

import argparse
import asyncio

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.config.settings import Settings, get_settings
from docintel.config.security.password import hash_password
from docintel.infrastructure.database.models.identity import (
    Role,
    User,
    UserRoleAssignment,
    UserTenantAccess,
    UserWorkspaceAccess,
)
from docintel.infrastructure.database.models.tenancy import Tenant, Workspace
from docintel.infrastructure.database.session import get_session_factory
from docintel.application.services.identity_seeders.base import BaseSeeder


class UserSeeder(BaseSeeder):
    """Idempotently seeds a default user with email, password, tenant, workspace, and role."""

    def __init__(
        self,
        *,
        email: str | None = None,
        password: str | None = None,
        first_name: str = "Platform",
        last_name: str = "Administrator",
        role_code: str = "platform_admin",
        reset_password: bool = False,
    ) -> None:
        self.email = email
        self.password = password
        self.first_name = first_name
        self.last_name = last_name
        self.role_code = role_code
        self.reset_password = reset_password

    async def seed(self, session: AsyncSession, settings: Settings) -> User:
        target_email = (self.email or settings.bootstrap_admin_email).strip().lower()
        target_password = self.password or settings.bootstrap_admin_password

        user = (
            await session.execute(select(User).where(func.lower(User.email) == target_email))
        ).scalar_one_or_none()

        if user is None:
            user = User(
                first_name=self.first_name,
                last_name=self.last_name,
                email=target_email,
                password_hash=hash_password(target_password),
                is_active=True,
                email_verified=True,
            )
            session.add(user)
            await session.flush()
        elif self.reset_password:
            user.password_hash = hash_password(target_password)
            user.is_active = True
            user.email_verified = True
            user.failed_login_attempts = 0
            user.locked_until_utc = None

        tenant = (
            await session.execute(select(Tenant).where(Tenant.code == "default"))
        ).scalar_one_or_none()
        workspace = (
            await session.execute(
                select(Workspace).where(
                    Workspace.tenant_id == tenant.id, Workspace.code == "default"
                )
            )
            if tenant is not None
            else None
        )
        ws_row = workspace.scalar_one_or_none() if workspace is not None else None
        role = (
            await session.execute(
                select(Role).where(Role.tenant_id.is_(None), Role.code == self.role_code)
            )
        ).scalar_one_or_none()

        if tenant is not None:
            has_tenant = (
                await session.execute(
                    select(UserTenantAccess).where(
                        UserTenantAccess.user_id == user.id,
                        UserTenantAccess.tenant_id == tenant.id,
                    )
                )
            ).scalar_one_or_none()
            if has_tenant is None:
                session.add(
                    UserTenantAccess(
                        user_id=user.id,
                        tenant_id=tenant.id,
                        is_active=True,
                        is_default=True,
                    )
                )

            if ws_row is not None:
                has_ws = (
                    await session.execute(
                        select(UserWorkspaceAccess).where(
                            UserWorkspaceAccess.user_id == user.id,
                            UserWorkspaceAccess.workspace_id == ws_row.id,
                        )
                    )
                ).scalar_one_or_none()
                if has_ws is None:
                    session.add(
                        UserWorkspaceAccess(
                            tenant_id=tenant.id,
                            user_id=user.id,
                            workspace_id=ws_row.id,
                            is_active=True,
                        )
                    )

            if role is not None:
                has_role = (
                    await session.execute(
                        select(UserRoleAssignment).where(
                            UserRoleAssignment.tenant_id == tenant.id,
                            UserRoleAssignment.user_id == user.id,
                            UserRoleAssignment.role_id == role.id,
                            UserRoleAssignment.workspace_id.is_(None),
                        )
                    )
                ).scalar_one_or_none()
                if has_role is None:
                    session.add(
                        UserRoleAssignment(
                            tenant_id=tenant.id,
                            user_id=user.id,
                            role_id=role.id,
                            workspace_id=None,
                        )
                    )

        return user


async def _main() -> None:
    parser = argparse.ArgumentParser(description="Seed or reset a default DocIntel™ user.")
    parser.add_argument("--email", help="User email (defaults to BOOTSTRAP_ADMIN_EMAIL)")
    parser.add_argument("--password", help="User password (defaults to BOOTSTRAP_ADMIN_PASSWORD)")
    parser.add_argument("--first-name", default="Platform")
    parser.add_argument("--last-name", default="Administrator")
    parser.add_argument("--role", default="platform_admin")
    parser.add_argument(
        "--reset-password",
        action="store_true",
        help="Update password if user already exists",
    )
    args = parser.parse_args()

    settings = get_settings()
    factory = get_session_factory(settings)
    async with factory() as session:
        seeder = UserSeeder(
            email=args.email,
            password=args.password,
            first_name=args.first_name,
            last_name=args.last_name,
            role_code=args.role,
            reset_password=args.reset_password,
        )
        user = await seeder.seed(session, settings)
        await session.commit()
        print(f"Seeded user: {user.email}")


if __name__ == "__main__":
    asyncio.run(_main())
