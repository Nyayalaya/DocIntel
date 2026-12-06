"""Document types and versioned extraction schemas registry service."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.dto.idp_schema import IdpExtractionOutput
from docintel.application.services.identity_service import record_audit_event
from docintel.domain.exceptions import ConflictError, NotFoundError
from docintel.domain.value_objects.tenant_context import TenantContext
from docintel.infrastructure.database.models.extraction import DocumentType, ExtractionSchema


async def list_document_types(db: AsyncSession, tenant_id: str) -> list[DocumentType]:
    """List global and tenant-scoped active document types."""
    tenant_uuid = uuid.UUID(tenant_id)
    stmt = (
        select(DocumentType)
        .where(
            or_(DocumentType.tenant_id == tenant_uuid, DocumentType.tenant_id.is_(None)),
            DocumentType.is_active.is_(True),
        )
        .order_by(DocumentType.name.asc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def create_document_type(
    db: AsyncSession,
    *,
    context: TenantContext,
    code: str,
    name: str,
    description: str | None = None,
    industry_pack_code: str | None = None,
    correlation_id: str = "-",
) -> DocumentType:
    """Create a tenant-scoped document type."""
    tenant_uuid = uuid.UUID(context.tenant_id)
    existing = (
        await db.execute(
            select(DocumentType).where(
                DocumentType.code == code.strip(),
                or_(DocumentType.tenant_id == tenant_uuid, DocumentType.tenant_id.is_(None)),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(
            code="DOCUMENT_TYPE_EXISTS",
            message=f"Document type '{code}' already exists.",
        )

    doc_type = DocumentType(
        tenant_id=tenant_uuid,
        code=code.strip(),
        name=name.strip(),
        description=description,
        industry_pack_code=industry_pack_code,
        is_active=True,
    )
    db.add(doc_type)
    await db.flush()
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="document_type",
        resource_id=str(doc_type.id),
        action="created",
        correlation_id=correlation_id,
        details={"code": doc_type.code, "name": doc_type.name},
    )
    await db.commit()
    await db.refresh(doc_type)
    return doc_type


async def _get_accessible_doc_type(
    db: AsyncSession, tenant_uuid: uuid.UUID, type_id: uuid.UUID
) -> DocumentType:
    doc_type = (
        await db.execute(
            select(DocumentType).where(
                DocumentType.id == type_id,
                or_(DocumentType.tenant_id == tenant_uuid, DocumentType.tenant_id.is_(None)),
            )
        )
    ).scalar_one_or_none()
    if doc_type is None:
        raise NotFoundError(code="DOCUMENT_TYPE_NOT_FOUND", message="Document type not found.")
    return doc_type


async def list_schemas_for_type(
    db: AsyncSession, tenant_id: str, type_id: uuid.UUID
) -> list[ExtractionSchema]:
    """List extraction schemas for a document type accessible to the tenant."""
    tenant_uuid = uuid.UUID(tenant_id)
    await _get_accessible_doc_type(db, tenant_uuid, type_id)
    stmt = (
        select(ExtractionSchema)
        .where(
            ExtractionSchema.document_type_id == type_id,
            or_(ExtractionSchema.tenant_id == tenant_uuid, ExtractionSchema.tenant_id.is_(None)),
        )
        .order_by(ExtractionSchema.created_at.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def create_schema(
    db: AsyncSession,
    *,
    context: TenantContext,
    type_id: uuid.UUID,
    schema_code: str,
    version: str,
    schema_definition: dict[str, Any],
    extraction_instructions: str | None = None,
    status: str = "active",
    correlation_id: str = "-",
) -> ExtractionSchema:
    """Create a versioned extraction schema for a document type."""
    tenant_uuid = uuid.UUID(context.tenant_id)
    await _get_accessible_doc_type(db, tenant_uuid, type_id)

    schema = ExtractionSchema(
        tenant_id=tenant_uuid,
        document_type_id=type_id,
        schema_code=schema_code.strip(),
        version=version.strip(),
        schema_definition=schema_definition,
        extraction_instructions=extraction_instructions,
        status=status,
    )
    db.add(schema)
    await db.flush()
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="extraction_schema",
        resource_id=str(schema.id),
        action="created",
        correlation_id=correlation_id,
        details={"schema_code": schema.schema_code, "version": schema.version},
    )
    await db.commit()
    await db.refresh(schema)
    return schema


async def get_schema(
    db: AsyncSession, tenant_id: str, schema_id: uuid.UUID
) -> ExtractionSchema:
    """Get a single extraction schema accessible to the tenant."""
    tenant_uuid = uuid.UUID(tenant_id)
    schema = (
        await db.execute(
            select(ExtractionSchema).where(
                ExtractionSchema.id == schema_id,
                or_(
                    ExtractionSchema.tenant_id == tenant_uuid,
                    ExtractionSchema.tenant_id.is_(None),
                ),
            )
        )
    ).scalar_one_or_none()
    if schema is None:
        raise NotFoundError(code="SCHEMA_NOT_FOUND", message="Extraction schema not found.")
    return schema


async def update_schema(
    db: AsyncSession,
    *,
    context: TenantContext,
    schema_id: uuid.UUID,
    schema_definition: dict[str, Any],
    extraction_instructions: str | None = None,
    status: str | None = None,
    correlation_id: str = "-",
) -> ExtractionSchema:
    """Update a tenant-owned extraction schema definition."""
    tenant_uuid = uuid.UUID(context.tenant_id)
    schema = (
        await db.execute(
            select(ExtractionSchema).where(
                ExtractionSchema.id == schema_id,
                ExtractionSchema.tenant_id == tenant_uuid,
            )
        )
    ).scalar_one_or_none()
    if schema is None:
        raise NotFoundError(
            code="SCHEMA_NOT_FOUND",
            message="Tenant-owned extraction schema not found.",
        )

    schema.schema_definition = schema_definition
    if extraction_instructions is not None:
        schema.extraction_instructions = extraction_instructions
    if status is not None:
        schema.status = status

    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="extraction_schema",
        resource_id=str(schema.id),
        action="updated",
        correlation_id=correlation_id,
        details={"schema_code": schema.schema_code, "version": schema.version},
    )
    await db.commit()
    await db.refresh(schema)
    return schema


async def ensure_enterprise_idp_schema(db: AsyncSession) -> ExtractionSchema:
    """Ensure the global industry-agnostic Enterprise IDP schema exists in the database."""
    doc_type = (
        await db.execute(
            select(DocumentType).where(
                DocumentType.tenant_id.is_(None),
                DocumentType.code == "enterprise_idp",
            )
        )
    ).scalar_one_or_none()
    if doc_type is None:
        doc_type = DocumentType(
            tenant_id=None,
            code="enterprise_idp",
            name="Enterprise IDP Standard",
            description="Generic industry-independent Enterprise IDP extraction schema.",
            industry_pack_code=None,
            is_active=True,
        )
        db.add(doc_type)
        await db.flush()

    schema = (
        await db.execute(
            select(ExtractionSchema).where(
                ExtractionSchema.tenant_id.is_(None),
                ExtractionSchema.document_type_id == doc_type.id,
                ExtractionSchema.schema_code == "enterprise_idp_v1",
            )
        )
    ).scalar_one_or_none()
    if schema is None:
        schema = ExtractionSchema(
            tenant_id=None,
            document_type_id=doc_type.id,
            schema_code="enterprise_idp_v1",
            version="1.0.0",
            schema_definition=IdpExtractionOutput.model_json_schema(),
            extraction_instructions="Standardized 8-section Enterprise IDP JSON Schema.",
            status="active",
        )
        db.add(schema)
        await db.flush()
    return schema
