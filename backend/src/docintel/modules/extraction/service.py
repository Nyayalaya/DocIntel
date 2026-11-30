"""Tenant-safe service layer for document types, extraction schemas, and JSON mapping."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.core.exceptions import ConflictError, NotFoundError
from docintel.core.security import TenantContext
from docintel.infrastructure.database.models.documents import Document, DocumentPage
from docintel.infrastructure.database.models.extraction import (
    DocumentType,
    ExtractionResult,
    ExtractionSchema,
)
from docintel.modules.extraction.mapper import map_document_to_schema
from docintel.modules.identity.service import record_audit_event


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


async def _get_tenant_document(
    db: AsyncSession, tenant_uuid: uuid.UUID, document_id: uuid.UUID
) -> Document:
    doc = (
        await db.execute(
            select(Document).where(Document.id == document_id, Document.tenant_id == tenant_uuid)
        )
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError(code="DOCUMENT_NOT_FOUND", message="Document not found.")
    return doc


async def map_document_with_schema(
    db: AsyncSession,
    *,
    context: TenantContext,
    document_id: uuid.UUID,
    schema_id: uuid.UUID,
    save: bool = True,
    correlation_id: str = "-",
) -> tuple[dict[str, Any], ExtractionResult | None]:
    """Map an uploaded document's extracted pages to custom JSON using a schema."""
    tenant_uuid = uuid.UUID(context.tenant_id)
    await _get_tenant_document(db, tenant_uuid, document_id)
    schema = await get_schema(db, context.tenant_id, schema_id)

    pages = (
        await db.execute(
            select(DocumentPage)
            .where(DocumentPage.document_id == document_id, DocumentPage.tenant_id == tenant_uuid)
            .order_by(DocumentPage.page_number.asc())
        )
    ).scalars().all()

    pages_payload = [
        {
            "page_number": p.page_number,
            "text": (p.extraction_result or {}).get("text", ""),
            "tables": (p.extraction_result or {}).get("tables", []),
        }
        for p in pages
    ]

    mapped_json = map_document_to_schema(pages_payload, schema.schema_definition)
    if not save:
        return mapped_json, None

    saved = await save_document_extraction(
        db,
        context=context,
        document_id=document_id,
        schema_id=schema.id,
        result_json=mapped_json,
        review_status="pending",
        correlation_id=correlation_id,
    )
    return mapped_json, saved


async def save_document_extraction(
    db: AsyncSession,
    *,
    context: TenantContext,
    document_id: uuid.UUID,
    schema_id: uuid.UUID,
    result_json: dict[str, Any],
    review_status: str = "pending",
    correlation_id: str = "-",
) -> ExtractionResult:
    """Persist or update structured JSON extraction result for a document."""
    tenant_uuid = uuid.UUID(context.tenant_id)
    await _get_tenant_document(db, tenant_uuid, document_id)
    schema = await get_schema(db, context.tenant_id, schema_id)

    existing = (
        await db.execute(
            select(ExtractionResult)
            .where(
                ExtractionResult.document_id == document_id,
                ExtractionResult.tenant_id == tenant_uuid,
            )
            .order_by(ExtractionResult.version.desc())
        )
    ).scalars().first()

    next_version = (existing.version + 1) if existing else 1
    row = ExtractionResult(
        tenant_id=tenant_uuid,
        document_id=document_id,
        extraction_schema_id=schema.id,
        schema_version=schema.version,
        result_json=result_json,
        validation_status="valid",
        review_status=review_status,
        version=next_version,
        created_by=context.actor_uuid,
        updated_by=context.actor_uuid,
    )
    db.add(row)
    await db.flush()

    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="extraction_result",
        resource_id=str(row.id),
        action="saved",
        correlation_id=correlation_id,
        details={
            "document_id": str(document_id),
            "schema_id": str(schema.id),
            "version": next_version,
        },
    )
    await db.commit()
    await db.refresh(row)
    return row


async def get_document_extraction(
    db: AsyncSession, *, context: TenantContext, document_id: uuid.UUID
) -> ExtractionResult:
    """Retrieve the latest saved structured extraction JSON for a document."""
    tenant_uuid = uuid.UUID(context.tenant_id)
    await _get_tenant_document(db, tenant_uuid, document_id)
    row = (
        await db.execute(
            select(ExtractionResult)
            .where(
                ExtractionResult.document_id == document_id,
                ExtractionResult.tenant_id == tenant_uuid,
            )
            .order_by(ExtractionResult.version.desc())
        )
    ).scalars().first()
    if row is None:
        raise NotFoundError(
            code="EXTRACTION_NOT_FOUND",
            message="No mapped extraction result found for this document.",
        )
    return row
