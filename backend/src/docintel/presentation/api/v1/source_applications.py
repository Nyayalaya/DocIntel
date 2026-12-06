"""Tenant-scoped source application registration and credential management endpoints."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.presentation.api.schemas import ApiResponse, ok
from docintel.presentation.api.v1.identity_schemas import (
    CredentialCreatedOut,
    CredentialCreateRequest,
    CredentialMetadataOut,
    MessageOut,
    SourceApplicationCreate,
    SourceApplicationOut,
    SourceApplicationUpdate,
    StatusUpdate,
)
from docintel.domain.exceptions import ConflictError, NotFoundError
from docintel.config.security import (
    TenantContext,
    generate_secure_token,
    hash_password,
    require_permissions,
)
from docintel.infrastructure.database.models import IntegrationCredential, SourceApplication
from docintel.infrastructure.database.session import get_db_session
from docintel.application.services.identity_service import record_audit_event

router = APIRouter(prefix="/source-applications", tags=["Source Applications"])


async def _to_source_app_out(db: AsyncSession, app: SourceApplication) -> SourceApplicationOut:
    creds = (
        await db.execute(
            select(IntegrationCredential)
            .where(IntegrationCredential.source_application_id == app.id)
            .order_by(IntegrationCredential.created_at.desc())
        )
    ).scalars().all()
    return SourceApplicationOut(
        id=app.id,
        tenant_id=app.tenant_id,
        code=app.code,
        name=app.name,
        description=app.description,
        authentication_type=app.authentication_type,
        allowed_operations=list(app.allowed_operations or []),
        is_active=app.is_active,
        created_at=app.created_at,
        created_by=app.created_by,
        updated_by=app.updated_by,
        credentials=[
            CredentialMetadataOut(
                id=c.id,
                client_id=c.client_id,
                label=c.label,
                credential_type=c.credential_type,
                is_active=c.is_active,
                expires_at_utc=c.expires_at_utc,
                revoked_at_utc=c.revoked_at_utc,
                last_used_at_utc=c.last_used_at_utc,
                created_at=c.created_at,
                created_by=c.created_by,
                updated_by=c.updated_by,
            )
            for c in creds
        ],
    )


@router.get("", response_model=ApiResponse[list[SourceApplicationOut]])
async def list_source_applications(
    request: Request,
    context: TenantContext = Depends(require_permissions("integration.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[list[SourceApplicationOut]]:
    """List registered source applications for the authenticated tenant."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    apps = (
        await db.execute(
            select(SourceApplication)
            .where(SourceApplication.tenant_id == tenant_uuid)
            .order_by(SourceApplication.created_at.desc())
        )
    ).scalars().all()
    return ok([await _to_source_app_out(db, a) for a in apps], trace_id)


@router.post("", response_model=ApiResponse[SourceApplicationOut], status_code=201)
async def register_source_application(
    request: Request,
    body: SourceApplicationCreate,
    context: TenantContext = Depends(require_permissions("integration.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[SourceApplicationOut]:
    """Register a new consuming source application within the authenticated tenant."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    code = body.code.strip().lower()

    existing = (
        await db.execute(
            select(SourceApplication).where(
                SourceApplication.tenant_id == tenant_uuid,
                func.lower(SourceApplication.code) == code,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(
            code="SOURCE_APP_EXISTS",
            message=f"Source application code '{code}' already exists in tenant.",
        )

    app = SourceApplication(
        tenant_id=tenant_uuid,
        code=code,
        name=body.name.strip(),
        description=body.description,
        authentication_type=body.authentication_type,
        allowed_operations=body.allowed_operations,
        is_active=True,
        created_by=context.actor_uuid,
        updated_by=context.actor_uuid,
    )
    db.add(app)
    await db.flush()
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="source_application",
        resource_id=str(app.id),
        action="registered",
        correlation_id=trace_id,
    )
    await db.commit()
    await db.refresh(app)
    return ok(await _to_source_app_out(db, app), trace_id)


@router.put("/{app_id}", response_model=ApiResponse[SourceApplicationOut])
async def update_source_application(
    request: Request,
    app_id: uuid.UUID,
    body: SourceApplicationUpdate,
    context: TenantContext = Depends(require_permissions("integration.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[SourceApplicationOut]:
    """Update a registered source application."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    app = (
        await db.execute(
            select(SourceApplication).where(
                SourceApplication.id == app_id,
                SourceApplication.tenant_id == tenant_uuid,
            )
        )
    ).scalar_one_or_none()
    if app is None:
        raise NotFoundError(code="SOURCE_APP_NOT_FOUND", message="Source application not found.")

    app.name = body.name.strip()
    app.description = body.description
    app.authentication_type = body.authentication_type
    app.allowed_operations = body.allowed_operations
    app.updated_by = context.actor_uuid
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="source_application",
        resource_id=str(app.id),
        action="updated",
        correlation_id=trace_id,
    )
    await db.commit()
    await db.refresh(app)
    return ok(await _to_source_app_out(db, app), trace_id)


@router.patch("/{app_id}/status", response_model=ApiResponse[SourceApplicationOut])
async def update_source_application_status(
    request: Request,
    app_id: uuid.UUID,
    body: StatusUpdate,
    context: TenantContext = Depends(require_permissions("integration.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[SourceApplicationOut]:
    """Activate or deactivate a source application."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    app = (
        await db.execute(
            select(SourceApplication).where(
                SourceApplication.id == app_id,
                SourceApplication.tenant_id == tenant_uuid,
            )
        )
    ).scalar_one_or_none()
    if app is None:
        raise NotFoundError(code="SOURCE_APP_NOT_FOUND", message="Source application not found.")

    app.is_active = body.is_active
    app.updated_by = context.actor_uuid
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="source_application",
        resource_id=str(app.id),
        action="activated" if body.is_active else "deactivated",
        correlation_id=trace_id,
    )
    await db.commit()
    await db.refresh(app)
    return ok(await _to_source_app_out(db, app), trace_id)


@router.post("/{app_id}/credentials", response_model=ApiResponse[CredentialCreatedOut], status_code=201)
async def create_source_app_credentials(
    request: Request,
    app_id: uuid.UUID,
    body: CredentialCreateRequest,
    context: TenantContext = Depends(require_permissions("integration.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[CredentialCreatedOut]:
    """Generate a new client_id + one-time client_secret (stored only as Argon2id hash)."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    app = (
        await db.execute(
            select(SourceApplication).where(
                SourceApplication.id == app_id,
                SourceApplication.tenant_id == tenant_uuid,
            )
        )
    ).scalar_one_or_none()
    if app is None:
        raise NotFoundError(code="SOURCE_APP_NOT_FOUND", message="Source application not found.")

    client_id = f"di_{app.code}_{generate_secure_token(8)}"
    raw_secret = f"disec_{generate_secure_token(32)}"
    expires_at = (
        datetime.now(UTC) + timedelta(days=body.expires_in_days)
        if body.expires_in_days
        else None
    )

    cred = IntegrationCredential(
        tenant_id=tenant_uuid,
        source_application_id=app.id,
        credential_type=app.authentication_type,
        client_id=client_id,
        secret_hash=hash_password(raw_secret),
        label=body.label.strip(),
        expires_at_utc=expires_at,
        is_active=True,
        created_by=context.actor_uuid,
        updated_by=context.actor_uuid,
    )
    db.add(cred)
    await db.flush()
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="source_application_credential",
        resource_id=str(cred.id),
        action="created",
        correlation_id=trace_id,
    )
    await db.commit()
    await db.refresh(cred)

    return ok(
        CredentialCreatedOut(
            id=cred.id,
            client_id=cred.client_id,
            label=cred.label,
            credential_type=cred.credential_type,
            is_active=cred.is_active,
            expires_at_utc=cred.expires_at_utc,
            revoked_at_utc=cred.revoked_at_utc,
            last_used_at_utc=cred.last_used_at_utc,
            created_at=cred.created_at,
            created_by=cred.created_by,
            updated_by=cred.updated_by,
            client_secret=raw_secret,
        ),
        trace_id,
    )


@router.post("/{app_id}/revoke-credentials", response_model=ApiResponse[MessageOut])
async def revoke_source_app_credentials(
    request: Request,
    app_id: uuid.UUID,
    credential_id: uuid.UUID | None = None,
    context: TenantContext = Depends(require_permissions("integration.manage")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[MessageOut]:
    """Revoke one or all active credentials for a source application."""
    trace_id = getattr(request.state, "correlation_id", "-")
    tenant_uuid = uuid.UUID(context.tenant_id)
    app = (
        await db.execute(
            select(SourceApplication).where(
                SourceApplication.id == app_id,
                SourceApplication.tenant_id == tenant_uuid,
            )
        )
    ).scalar_one_or_none()
    if app is None:
        raise NotFoundError(code="SOURCE_APP_NOT_FOUND", message="Source application not found.")

    stmt = select(IntegrationCredential).where(
        IntegrationCredential.source_application_id == app.id,
        IntegrationCredential.tenant_id == tenant_uuid,
        IntegrationCredential.revoked_at_utc.is_(None),
    )
    if credential_id is not None:
        stmt = stmt.where(IntegrationCredential.id == credential_id)

    creds = (await db.execute(stmt)).scalars().all()
    now = datetime.now(UTC)
    for c in creds:
        c.is_active = False
        c.revoked_at_utc = now

    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="source_application",
        resource_id=str(app.id),
        action="credentials_revoked",
        correlation_id=trace_id,
    )
    await db.commit()
    return ok(MessageOut(message=f"Revoked {len(creds)} credential(s)."), trace_id)
