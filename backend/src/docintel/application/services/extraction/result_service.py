"""Extraction result mapping, persistence, and retrieval service."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.extraction.schema_registry import (
    ensure_enterprise_idp_schema,
    get_schema,
)
from docintel.application.services.extraction.validation_engine import validate_extraction_result
from docintel.application.services.identity_service import record_audit_event
from docintel.application.services.mapper import map_document_to_schema
from docintel.domain.exceptions import NotFoundError
from docintel.domain.value_objects.tenant_context import TenantContext
from docintel.infrastructure.database.models.documents import Document, DocumentPage
from docintel.infrastructure.database.models.extraction import ExtractionResult, ValidationIssue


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


async def map_and_save_document(
    db: AsyncSession,
    *,
    context: TenantContext,
    document_id: uuid.UUID,
    schema_id: uuid.UUID,
    save: bool = True,
    correlation_id: str = "-",
) -> dict[str, Any]:
    """Map a document to schema and return serialized extraction payload."""
    mapped_json, saved = await map_document_with_schema(
        db,
        context=context,
        document_id=document_id,
        schema_id=schema_id,
        save=save,
        correlation_id=correlation_id,
    )
    return {
        "result_json": mapped_json,
        "extraction_id": saved.id if saved else None,
        "version": saved.version if saved else None,
    }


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
    validation_status, issues = validate_extraction_result(result_json, schema.schema_definition)
    row = ExtractionResult(
        tenant_id=tenant_uuid,
        document_id=document_id,
        extraction_schema_id=schema.id,
        schema_version=schema.version,
        result_json=result_json,
        validation_status=validation_status,
        review_status=review_status,
        version=next_version,
        created_by=context.actor_uuid,
        updated_by=context.actor_uuid,
    )
    db.add(row)
    doc = await _get_tenant_document(db, tenant_uuid, document_id)
    doc.data_exposed_status = "ready"
    await db.flush()

    for issue in issues:
        db.add(
            ValidationIssue(
                tenant_id=tenant_uuid,
                extraction_result_id=row.id,
                field_path=issue["field_path"][:255],
                code=issue["code"][:64],
                severity=issue["severity"][:20],
                message=issue["message"],
            )
        )
    doc = await _get_tenant_document(db, tenant_uuid, document_id)
    doc.data_exposed_status = "ready"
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


async def save_idp_extraction_result(
    db: AsyncSession,
    *,
    context: TenantContext,
    document_id: uuid.UUID,
    idp_data: dict[str, Any],
    correlation_id: str = "-",
    commit: bool = True,
) -> ExtractionResult:
    """Persist Enterprise IDP JSON immediately into ExtractionResult for future retrieval."""
    tenant_uuid = uuid.UUID(context.tenant_id)
    schema = await ensure_enterprise_idp_schema(db)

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
    is_valid = bool((idp_data.get("validation") or {}).get("is_valid", True))

    row = ExtractionResult(
        tenant_id=tenant_uuid,
        document_id=document_id,
        extraction_schema_id=schema.id,
        schema_version=schema.version,
        result_json=idp_data,
        validation_status="valid" if is_valid else "invalid",
        review_status="pending",
        version=next_version,
        created_by=context.actor_uuid,
        updated_by=context.actor_uuid,
    )
    db.add(row)
    doc = await _get_tenant_document(db, tenant_uuid, document_id)
    doc.data_exposed_status = "ready"
    await db.flush()

    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="extraction_result",
        resource_id=str(row.id),
        action="idp_saved",
        correlation_id=correlation_id,
        details={
            "document_id": str(document_id),
            "schema_code": schema.schema_code,
            "version": next_version,
        },
    )
    if commit:
        await db.commit()
        await db.refresh(row)
    return row


async def list_validation_issues(
    db: AsyncSession, *, context: TenantContext, document_id: uuid.UUID
) -> list[ValidationIssue]:
    """List validation issues for the latest extraction result of a document."""
    tenant_uuid = uuid.UUID(context.tenant_id)
    ext = await get_document_extraction(db, context=context, document_id=document_id)
    rows = (
        await db.execute(
            select(ValidationIssue).where(
                ValidationIssue.extraction_result_id == ext.id,
                ValidationIssue.tenant_id == tenant_uuid,
            )
        )
    ).scalars().all()
    return list(rows)


async def resolve_validation_issue(
    db: AsyncSession,
    *,
    context: TenantContext,
    issue_id: uuid.UUID,
    resolution_note: str | None = None,
) -> ValidationIssue:
    """Mark a tenant-scoped validation issue as resolved."""
    from datetime import UTC, datetime

    tenant_uuid = uuid.UUID(context.tenant_id)
    issue = (
        await db.execute(
            select(ValidationIssue).where(
                ValidationIssue.id == issue_id,
                ValidationIssue.tenant_id == tenant_uuid,
            )
        )
    ).scalar_one_or_none()
    if issue is None:
        raise NotFoundError(code="VALIDATION_ISSUE_NOT_FOUND", message="Validation issue not found.")
    issue.is_resolved = True
    issue.resolved_by = context.subject
    issue.resolved_at_utc = datetime.now(UTC)
    issue.resolution_note = resolution_note
    await db.commit()
    await db.refresh(issue)
    return issue


async def mark_document_exposed(
    db: AsyncSession, *, tenant_id: str | uuid.UUID, document_id: uuid.UUID
) -> Document:
    """Record that saved extraction data was exposed/delivered to a consuming app (zero AI)."""
    from datetime import UTC, datetime

    tenant_uuid = uuid.UUID(str(tenant_id))
    doc = await _get_tenant_document(db, tenant_uuid, document_id)
    now = datetime.now(UTC)
    if doc.first_exposed_at_utc is None:
        doc.first_exposed_at_utc = now
    doc.last_exposed_at_utc = now
    doc.data_exposed_status = "delivered"
    await db.commit()
    await db.refresh(doc)
    return doc
