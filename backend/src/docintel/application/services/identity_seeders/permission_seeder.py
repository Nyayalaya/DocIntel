"""Seeder for catalogued platform permissions."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.identity_seeders.base import BaseSeeder
from docintel.config.settings import Settings
from docintel.infrastructure.database.models.identity import Permission

DEFAULT_PERMISSIONS: list[tuple[str, str, str, str]] = [
    ("tenant.read", "Read Tenants", "Tenancy", "View tenant details and configuration"),
    ("tenant.manage", "Manage Tenants", "Tenancy", "Create, update, and activate/deactivate tenants"),
    ("workspace.read", "Read Workspaces", "Workspaces", "View workspaces within accessible tenants"),
    ("workspace.manage", "Manage Workspaces", "Workspaces", "Create, update, and assign workspace access"),
    ("user.read", "Read Users", "Users", "View users and role assignments"),
    ("user.manage", "Manage Users", "Users", "Create, invite, update, and deactivate users"),
    ("role.read", "Read Roles", "RBAC", "View roles and permissions"),
    ("role.manage", "Manage Roles", "RBAC", "Create, update roles and assign permissions"),
    ("document.read", "Read Documents", "Documents", "View documents and extraction results"),
    ("document.upload", "Upload Documents", "Documents", "Submit documents for processing"),
    ("document.process", "Process Documents", "Documents", "Trigger or retry document processing"),
    ("document.review", "Review Documents", "Workflow", "Review and edit extracted fields"),
    ("document.approve", "Approve Documents", "Workflow", "Approve reviewed extraction results"),
    ("document.reject", "Reject Documents", "Workflow", "Reject extraction results"),
    ("integration.read", "Read Integrations", "Integrations", "View source applications and webhooks"),
    ("integration.manage", "Manage Integrations", "Integrations", "Register source apps and manage credentials"),
    ("audit.read", "Read Audit Logs", "Security", "View immutable audit event logs"),
    ("settings.manage", "Manage Settings", "System", "Modify system and tenant settings"),
]


_PERMISSION_FEATURE_MAP: dict[str, str] = {
    "document.review": "hitl_review_queue",
    "document.approve": "hitl_review_queue",
    "document.reject": "hitl_review_queue",
    "integration.read": "api_ingest",
    "integration.manage": "api_ingest",
    "audit.read": "audit_logs",
}


class PermissionSeeder(BaseSeeder):
    """Idempotently seeds all platform permissions."""

    async def seed(self, session: AsyncSession, settings: Settings) -> dict[str, Permission]:
        existing = {
            p.code: p for p in (await session.execute(select(Permission))).scalars().all()
        }
        for code, name, category, desc in DEFAULT_PERMISSIONS:
            feature_key = _PERMISSION_FEATURE_MAP.get(code)
            if code not in existing:
                perm = Permission(
                    code=code,
                    name=name,
                    category=category,
                    feature_key=feature_key,
                    description=desc,
                )
                session.add(perm)
                await session.flush()
                existing[code] = perm
            elif existing[code].feature_key != feature_key:
                existing[code].feature_key = feature_key
        return existing
