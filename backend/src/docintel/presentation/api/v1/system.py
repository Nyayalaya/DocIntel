"""System metadata and authenticated session endpoints."""

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from docintel.presentation.api.schemas import ApiResponse, ok
from docintel.config.settings import Settings, get_settings
from docintel.domain.exceptions import ForbiddenError
from docintel.config.security import TenantContext, create_access_token, get_tenant_context

router = APIRouter(tags=["System & Auth"])


class SystemInfo(BaseModel):
    product: str
    full_name: str
    tagline: str
    version: str
    api_prefix: str
    rag_enabled: bool
    ocr_provider: str
    llm_provider: str


class SessionInfo(BaseModel):
    subject: str
    tenant_id: str
    workspace_id: str | None
    source_application_id: str | None
    roles: list[str]
    permissions: list[str]
    auth_type: str


class DevTokenRequest(BaseModel):
    subject: str = "admin@docintel.local"
    tenant_id: str = "00000000-0000-0000-0000-000000000001"
    workspace_id: str | None = "00000000-0000-0000-0000-000000000010"
    roles: list[str] = ["platform_admin"]
    permissions: list[str] = ["*"]


class TokenPayload(BaseModel):
    access_token: str
    token_type: str = "bearer"


@router.get("/system/info", response_model=ApiResponse[SystemInfo])
async def get_system_info(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> ApiResponse[SystemInfo]:
    """Return non-sensitive platform capabilities and version metadata."""
    trace_id = getattr(request.state, "correlation_id", "-")
    return ok(
        SystemInfo(
            product="DocIntel™",
            full_name="Intelligent Document Processing and Understanding Platform",
            tagline="One Document Intelligence Platform. Any Industry. Any Application.",
            version=settings.app_version,
            api_prefix=settings.api_v1_prefix,
            rag_enabled=settings.rag_enabled,
            ocr_provider=settings.ocr_provider,
            llm_provider=settings.llm_provider,
        ),
        trace_id,
    )


@router.get("/auth/session", response_model=ApiResponse[SessionInfo])
async def get_current_session(
    request: Request,
    context: TenantContext = Depends(get_tenant_context),
) -> ApiResponse[SessionInfo]:
    """Return the authenticated caller's tenant, workspace, roles, and permissions."""
    trace_id = getattr(request.state, "correlation_id", "-")
    return ok(
        SessionInfo(
            subject=context.subject,
            tenant_id=context.tenant_id,
            workspace_id=context.workspace_id,
            source_application_id=context.source_application_id,
            roles=list(context.roles),
            permissions=list(context.permissions),
            auth_type=context.auth_type,
        ),
        trace_id,
    )


@router.post("/auth/dev-token", response_model=ApiResponse[TokenPayload])
async def issue_dev_token(
    request: Request,
    body: DevTokenRequest,
    settings: Settings = Depends(get_settings),
) -> ApiResponse[TokenPayload]:
    """Issue a development JWT only when APP_ENV=development and AUTH_DEV_MODE=true."""
    if settings.app_env != "development" or not settings.auth_dev_mode:
        raise ForbiddenError(
            code="DEV_AUTH_DISABLED",
            message="Development token issuance is disabled in this environment.",
        )
    trace_id = getattr(request.state, "correlation_id", "-")
    token = create_access_token(
        subject=body.subject,
        tenant_id=body.tenant_id,
        workspace_id=body.workspace_id,
        roles=body.roles,
        permissions=body.permissions,
        settings=settings,
    )
    return ok(TokenPayload(access_token=token), trace_id)
