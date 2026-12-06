"""Authenticated tenant, workspace, and source-application security context."""

import uuid
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class TenantContext:
    """Immutable security context derived strictly from validated credentials."""

    tenant_id: str
    subject: str
    actor_id: str | None = None
    workspace_id: str | None = None
    source_application_id: str | None = None
    roles: tuple[str, ...] = field(default_factory=tuple)
    permissions: tuple[str, ...] = field(default_factory=tuple)
    auth_type: str = "jwt"

    def has_permission(self, permission: str) -> bool:
        return "*" in self.permissions or permission in self.permissions

    @property
    def actor_uuid(self) -> uuid.UUID | None:
        if not self.actor_id:
            return None
        try:
            return uuid.UUID(self.actor_id)
        except ValueError:
            return None
