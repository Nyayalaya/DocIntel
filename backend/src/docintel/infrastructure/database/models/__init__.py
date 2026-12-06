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
from docintel.infrastructure.database.models.platform import (
    ApiUsageEvent,
    Feature,
    PlanFeature,
    SubscriptionPlan,
    TenantSubscription,
)
from docintel.infrastructure.database.models.tenancy import (
    IntegrationCredential,
    SourceApplication,
    Tenant,
    TenantStorageConfig,
    WatchedFolder,
    Workspace,
)

__all__ = [
    "ApiUsageEvent",
    "AuditEvent",
    "AuthActionToken",
    "Document",
    "DocumentChunk",
    "DocumentPage",
    "DocumentType",
    "ExtractionFieldEvidence",
    "ExtractionResult",
    "ExtractionSchema",
    "Feature",
    "IntegrationCredential",
    "OutboxEvent",
    "Permission",
    "PlanFeature",
    "ProcessingJob",
    "ProcessingStageRun",
    "RefreshSession",
    "Role",
    "RolePermission",
    "SourceApplication",
    "SubscriptionPlan",
    "Tenant",
    "TenantStorageConfig",
    "TenantSubscription",
    "User",
    "UserRoleAssignment",
    "UserTenantAccess",
    "UserWorkspaceAccess",
    "ValidationIssue",
    "WatchedFolder",
    "Workspace",
]
