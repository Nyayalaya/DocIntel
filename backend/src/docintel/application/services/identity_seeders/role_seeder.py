"""Seeder for system template RBAC roles and their permission grants."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.config.settings import Settings
from docintel.infrastructure.database.models.identity import Permission, Role, RolePermission
from docintel.application.services.identity_seeders.base import BaseSeeder
from docintel.application.services.identity_seeders.permission_seeder import DEFAULT_PERMISSIONS

DEFAULT_ROLES: list[tuple[str, str, str, list[str]]] = [
    (
        "platform_admin",
        "Platform Administrator",
        "Full platform administration across tenants, users, roles, and integrations.",
        [p[0] for p in DEFAULT_PERMISSIONS],
    ),
    (
        "tenant_admin",
        "Tenant Administrator",
        "Manages workspaces, users, roles, and integrations within a tenant.",
        [
            "tenant.read",
            "workspace.read",
            "workspace.manage",
            "user.read",
            "user.manage",
            "role.read",
            "role.manage",
            "document.read",
            "document.upload",
            "document.process",
            "document.review",
            "document.approve",
            "document.reject",
            "integration.read",
            "integration.manage",
            "audit.read",
            "settings.manage",
        ],
    ),
    (
        "workspace_admin",
        "Workspace Administrator",
        "Manages workspace settings, users, and document operations.",
        [
            "workspace.read",
            "workspace.manage",
            "user.read",
            "document.read",
            "document.upload",
            "document.process",
            "document.review",
            "document.approve",
            "document.reject",
            "audit.read",
        ],
    ),
    (
        "document_manager",
        "Document Manager",
        "Uploads, processes, and manages documents and schemas.",
        [
            "workspace.read",
            "document.read",
            "document.upload",
            "document.process",
            "document.review",
        ],
    ),
    (
        "document_reviewer",
        "Document Reviewer",
        "Reviews, corrects, approves, and rejects extracted documents.",
        [
            "workspace.read",
            "document.read",
            "document.review",
            "document.approve",
            "document.reject",
        ],
    ),
    (
        "integration_manager",
        "Integration Manager",
        "Registers and manages source applications, credentials, and webhooks.",
        [
            "workspace.read",
            "integration.read",
            "integration.manage",
            "audit.read",
        ],
    ),
    (
        "read_only",
        "Read Only User",
        "Read-only access to documents and workspaces.",
        ["workspace.read", "document.read"],
    ),
]


class RoleSeeder(BaseSeeder):
    """Idempotently seeds system roles and maps them to permissions."""

    async def seed(self, session: AsyncSession, settings: Settings) -> dict[str, Role]:
        perms_by_code = {
            p.code: p for p in (await session.execute(select(Permission))).scalars().all()
        }
        existing_roles = {
            r.code: r
            for r in (
                await session.execute(select(Role).where(Role.tenant_id.is_(None)))
            ).scalars().all()
        }
        for code, name, desc, perm_codes in DEFAULT_ROLES:
            role = existing_roles.get(code)
            if role is None:
                role = Role(
                    tenant_id=None,
                    code=code,
                    name=name,
                    description=desc,
                    is_system=True,
                    is_active=True,
                )
                session.add(role)
                await session.flush()
                existing_roles[code] = role

            current_perm_ids = set(
                (
                    await session.execute(
                        select(RolePermission.permission_id).where(RolePermission.role_id == role.id)
                    )
                ).scalars().all()
            )
            for pcode in perm_codes:
                perm = perms_by_code.get(pcode)
                if perm is not None and perm.id not in current_perm_ids:
                    session.add(RolePermission(role_id=role.id, permission_id=perm.id))
        return existing_roles
