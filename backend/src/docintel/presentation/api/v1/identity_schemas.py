"""Shared Pydantic DTOs for Authentication, Multi-Tenancy, Workspaces, Users, RBAC, and Source Apps."""

import uuid
from datetime import datetime
from typing import Annotated, Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")
EmailAddress = Annotated[
    str,
    Field(min_length=3, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"),
]


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class TenantSummary(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    display_name: str | None = None
    is_active: bool


class WorkspaceSummary(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    code: str
    name: str
    is_default: bool
    is_active: bool


class UserProfileOut(BaseModel):
    id: uuid.UUID
    first_name: str
    last_name: str
    email: str
    is_active: bool
    email_verified: bool
    last_login_at_utc: datetime | None = None


class AuthSessionOut(BaseModel):
    user: UserProfileOut
    tenant_id: uuid.UUID
    workspace_id: uuid.UUID | None = None
    roles: list[str]
    permissions: list[str]
    enabled_features: list[str] = Field(default_factory=list)
    tenants: list[TenantSummary]
    workspaces: list[WorkspaceSummary]
    csrf_token: str | None = None
    access_token: str | None = None


class LoginRequest(BaseModel):
    email: EmailAddress
    password: str = Field(min_length=1, max_length=256)
    tenant_id: uuid.UUID | None = None
    workspace_id: uuid.UUID | None = None


class SwitchContextRequest(BaseModel):
    tenant_id: uuid.UUID
    workspace_id: uuid.UUID | None = None


class ForgotPasswordRequest(BaseModel):
    email: EmailAddress


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=256)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=8, max_length=256)


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)


class AcceptInvitationRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=256)
    first_name: str | None = Field(default=None, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)


class ClientTokenRequest(BaseModel):
    client_id: str = Field(min_length=4, max_length=128)
    client_secret: str = Field(min_length=8, max_length=256)


class ClientTokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    tenant_id: uuid.UUID
    source_application_id: uuid.UUID
    scopes: list[str]


class MessageOut(BaseModel):
    message: str


# --- Tenants ---
class TenantCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    name: str = Field(min_length=2, max_length=200)
    display_name: str | None = Field(default=None, max_length=200)
    email: EmailAddress | None = None
    contact_number: str | None = Field(default=None, max_length=64)
    owner_name: str | None = Field(default=None, max_length=200)
    owner_password: str | None = Field(default=None, min_length=8, max_length=256)
    settings_json: dict[str, Any] | None = None


class TenantUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    display_name: str | None = Field(default=None, max_length=200)
    email: EmailAddress | None = None
    contact_number: str | None = Field(default=None, max_length=64)
    owner_name: str | None = Field(default=None, max_length=200)
    owner_password: str | None = Field(default=None, min_length=8, max_length=256)
    settings_json: dict[str, Any] | None = None


class StatusUpdate(BaseModel):
    is_active: bool


class TenantOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    display_name: str | None = None
    email: str | None = None
    contact_number: str | None = None
    settings_json: dict[str, Any] | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    created_by: uuid.UUID | None = None
    updated_by: uuid.UUID | None = None


# --- Workspaces ---
class WorkspaceCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    name: str = Field(min_length=2, max_length=200)
    description: str | None = None
    is_default: bool = False
    settings_json: dict[str, Any] | None = None


class WorkspaceUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str | None = None
    is_default: bool = False
    settings_json: dict[str, Any] | None = None


class WorkspaceUsersAssign(BaseModel):
    user_ids: list[uuid.UUID]


class WorkspaceOut(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    code: str
    name: str
    description: str | None = None
    is_default: bool
    settings_json: dict[str, Any] | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    created_by: uuid.UUID | None = None
    updated_by: uuid.UUID | None = None


# --- Users ---
class UserCreate(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailAddress
    password: str = Field(min_length=8, max_length=256)
    role_ids: list[uuid.UUID] = Field(default_factory=list)
    workspace_ids: list[uuid.UUID] = Field(default_factory=list)


class UserInviteRequest(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailAddress
    role_ids: list[uuid.UUID] = Field(default_factory=list)
    workspace_ids: list[uuid.UUID] = Field(default_factory=list)


class UserUpdate(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)


class UserRolesAssign(BaseModel):
    role_ids: list[uuid.UUID]
    workspace_id: uuid.UUID | None = None


class UserWorkspacesAssign(BaseModel):
    workspace_ids: list[uuid.UUID]


class UserDetailOut(BaseModel):
    id: uuid.UUID
    first_name: str
    last_name: str
    email: str
    is_active: bool
    email_verified: bool
    last_login_at_utc: datetime | None = None
    created_at: datetime
    updated_at: datetime
    created_by: uuid.UUID | None = None
    updated_by: uuid.UUID | None = None
    roles: list[str] = Field(default_factory=list)
    role_ids: list[uuid.UUID] = Field(default_factory=list)
    workspace_ids: list[uuid.UUID] = Field(default_factory=list)


# --- Roles & Permissions ---
class PermissionOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    category: str
    description: str | None = None


class RoleCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    name: str = Field(min_length=2, max_length=120)
    description: str | None = None
    permission_ids: list[uuid.UUID] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = None
    is_active: bool = True


class RolePermissionsAssign(BaseModel):
    permission_ids: list[uuid.UUID]


class RoleOut(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID | None = None
    code: str
    name: str
    description: str | None = None
    is_system: bool
    is_active: bool
    permissions: list[PermissionOut] = Field(default_factory=list)


# --- Source Applications ---
class SourceApplicationCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    name: str = Field(min_length=2, max_length=200)
    description: str | None = None
    authentication_type: str = Field(default="client_credentials", max_length=50)
    allowed_operations: list[str] = Field(default_factory=lambda: ["document.upload", "document.read"])


class SourceApplicationUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str | None = None
    authentication_type: str = Field(default="client_credentials", max_length=50)
    allowed_operations: list[str] = Field(default_factory=list)


class CredentialCreateRequest(BaseModel):
    label: str = Field(default="default", min_length=1, max_length=120)
    expires_in_days: int | None = Field(default=None, ge=1, le=3650)


class CredentialMetadataOut(BaseModel):
    id: uuid.UUID
    client_id: str | None = None
    label: str | None = None
    credential_type: str
    is_active: bool
    expires_at_utc: datetime | None = None
    revoked_at_utc: datetime | None = None
    last_used_at_utc: datetime | None = None
    created_at: datetime
    created_by: uuid.UUID | None = None
    updated_by: uuid.UUID | None = None


class CredentialCreatedOut(CredentialMetadataOut):
    client_secret: str


class SourceApplicationOut(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    code: str
    name: str
    description: str | None = None
    authentication_type: str
    allowed_operations: list[str]
    is_active: bool
    created_at: datetime
    created_by: uuid.UUID | None = None
    updated_by: uuid.UUID | None = None
    credentials: list[CredentialMetadataOut] = Field(default_factory=list)
