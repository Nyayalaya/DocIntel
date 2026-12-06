"""Segregated ORM model registry re-exporting all domain tables."""

from docintel.infrastructure.database.models.audit import AuditEvent, OutboxEvent
from docintel.infrastructure.database.models.documents import (
    Document,
    DocumentChunk,
    DocumentPage,
    ProcessingJob,
    ProcessingStageRun,
)
from docintel.infrastructure.database.models.extraction import (
    DocumentType,
    ExtractionFieldEvidence,
    ExtractionResult,
    ExtractionSchema,
    ValidationIssue,
)
from docintel.infrastructure.database.models.identity import (
    AuthActionToken,
    Permission,
    RefreshSession,
    Role,
    RolePermission,
    User,
    UserRoleAssignment,
    UserTenantAccess,
    UserWorkspaceAccess,
)
from docintel.infrastructure.database.models.tenancy import (
    IntegrationCredential,
    SourceApplication,
    Tenant,
    TenantStorageConfig,
    Workspace,
)

__all__ = [
    "AuditEvent",
    "AuthActionToken",
    "Document",
    "DocumentChunk",
    "DocumentPage",
    "DocumentType",
    "ExtractionFieldEvidence",
    "ExtractionResult",
    "ExtractionSchema",
    "IntegrationCredential",
    "OutboxEvent",
    "Permission",
    "ProcessingJob",
    "ProcessingStageRun",
    "RefreshSession",
    "Role",
    "RolePermission",
    "SourceApplication",
    "Tenant",
    "TenantStorageConfig",
    "User",
    "UserRoleAssignment",
    "UserTenantAccess",
    "UserWorkspaceAccess",
    "ValidationIssue",
    "Workspace",
]
