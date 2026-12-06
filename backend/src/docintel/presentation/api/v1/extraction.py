"""REST endpoints for document types, extraction schemas, mapping, and JSON export."""

import json
import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.application.services.extraction.result_service import (
    list_validation_issues,
    resolve_validation_issue,
)
from docintel.application.services.extraction_service import (
    create_document_type,
    create_schema,
    get_document_extraction,
    get_schema,
    list_document_types,
    list_schemas_for_type,
    map_document_with_schema,
    save_document_extraction,
    update_schema,
)
from docintel.config.security import TenantContext, require_permissions
from docintel.infrastructure.database.models.extraction import (
    DocumentType,
    ExtractionResult,
    ExtractionSchema,
)
from docintel.infrastructure.database.session import get_db_session
from docintel.presentation.api.schemas import ApiResponse, ok

router = APIRouter(tags=["Extraction & Mapping"])


class DocumentTypeIn(BaseModel):
    code: str = Field(min_length=2, max_length=128)
    name: str = Field(min_length=2, max_length=200)
    description: str | None = None
    industry_pack_code: str | None = None


class DocumentTypeOut(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID | None = None
    code: str
    name: str
    description: str | None = None
    industry_pack_code: str | None = None
    is_active: bool


class ExtractionSchemaIn(BaseModel):
    schema_code: str = Field(min_length=2, max_length=128)
    version: str = Field(default="1.0.0", min_length=1, max_length=32)
    schema_definition: dict[str, Any]
    extraction_instructions: str | None = None
    status: str = Field(default="active", max_length=32)


class ExtractionSchemaUpdateIn(BaseModel):
    schema_definition: dict[str, Any]
    extraction_instructions: str | None = None
    status: str | None = None


class ExtractionSchemaOut(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID | None = None
    document_type_id: uuid.UUID
    schema_code: str
    version: str
    schema_definition: dict[str, Any]
    extraction_instructions: str | None = None
    status: str
    created_at: datetime


class MapDocumentRequest(BaseModel):
    schema_id: uuid.UUID
    save: bool = True


class SaveExtractionRequest(BaseModel):
    schema_id: uuid.UUID
    result_json: dict[str, Any]
    review_status: str = "pending"


class ExtractionResultOut(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    document_id: uuid.UUID
    extraction_schema_id: uuid.UUID
    schema_version: str
    result_json: dict[str, Any]
    validation_status: str
    review_status: str
    version: int
    created_at: datetime
    updated_at: datetime


class MapDocumentOut(BaseModel):
    document_id: uuid.UUID
    schema_id: uuid.UUID
    saved: bool
    extraction_id: uuid.UUID | None = None
    version: int | None = None
    result_json: dict[str, Any]


def _to_type_out(row: DocumentType) -> DocumentTypeOut:
    return DocumentTypeOut(
        id=row.id,
        tenant_id=row.tenant_id,
        code=row.code,
        name=row.name,
        description=row.description,
        industry_pack_code=row.industry_pack_code,
        is_active=row.is_active,
    )


def _to_schema_out(row: ExtractionSchema) -> ExtractionSchemaOut:
    return ExtractionSchemaOut(
        id=row.id,
        tenant_id=row.tenant_id,
        document_type_id=row.document_type_id,
        schema_code=row.schema_code,
        version=row.version,
        schema_definition=row.schema_definition,
        extraction_instructions=row.extraction_instructions,
        status=row.status,
        created_at=row.created_at,
    )


def _to_extraction_out(row: ExtractionResult) -> ExtractionResultOut:
    return ExtractionResultOut(
        id=row.id,
        tenant_id=row.tenant_id,
        document_id=row.document_id,
        extraction_schema_id=row.extraction_schema_id,
        schema_version=row.schema_version,
        result_json=row.result_json,
        validation_status=row.validation_status,
        review_status=row.review_status,
        version=row.version,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.get("/document-types", response_model=ApiResponse[list[DocumentTypeOut]])
async def get_document_types(
    request: Request,
    context: TenantContext = Depends(require_permissions("document.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[list[DocumentTypeOut]]:
    """List global and tenant-scoped document types."""
    trace_id = getattr(request.state, "correlation_id", "-")
    rows = await list_document_types(db, context.tenant_id)
    return ok([_to_type_out(r) for r in rows], trace_id)


@router.post("/document-types", response_model=ApiResponse[DocumentTypeOut], status_code=201)
async def create_doc_type(
    request: Request,
    payload: DocumentTypeIn,
    context: TenantContext = Depends(require_permissions("document.upload")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[DocumentTypeOut]:
    """Create a tenant-scoped document type."""
    trace_id = getattr(request.state, "correlation_id", "-")
    row = await create_document_type(
        db,
        context=context,
        code=payload.code,
        name=payload.name,
        description=payload.description,
        industry_pack_code=payload.industry_pack_code,
        correlation_id=trace_id,
    )
    return ok(_to_type_out(row), trace_id)


@router.get(
    "/document-types/{type_id}/schemas",
    response_model=ApiResponse[list[ExtractionSchemaOut]],
)
async def get_type_schemas(
    request: Request,
    type_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("document.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[list[ExtractionSchemaOut]]:
    """List extraction schemas for a document type."""
    trace_id = getattr(request.state, "correlation_id", "-")
    rows = await list_schemas_for_type(db, context.tenant_id, type_id)
    return ok([_to_schema_out(r) for r in rows], trace_id)


@router.post(
    "/document-types/{type_id}/schemas",
    response_model=ApiResponse[ExtractionSchemaOut],
    status_code=201,
)
async def create_type_schema(
    request: Request,
    type_id: uuid.UUID,
    payload: ExtractionSchemaIn,
    context: TenantContext = Depends(require_permissions("document.upload")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[ExtractionSchemaOut]:
    """Create a custom JSON attribute mapping schema for a document type."""
    trace_id = getattr(request.state, "correlation_id", "-")
    row = await create_schema(
        db,
        context=context,
        type_id=type_id,
        schema_code=payload.schema_code,
        version=payload.version,
        schema_definition=payload.schema_definition,
        extraction_instructions=payload.extraction_instructions,
        status=payload.status,
        correlation_id=trace_id,
    )
    return ok(_to_schema_out(row), trace_id)


@router.get("/schemas/{schema_id}", response_model=ApiResponse[ExtractionSchemaOut])
async def get_schema_by_id(
    request: Request,
    schema_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("document.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[ExtractionSchemaOut]:
    """Retrieve a single extraction schema."""
    trace_id = getattr(request.state, "correlation_id", "-")
    row = await get_schema(db, context.tenant_id, schema_id)
    return ok(_to_schema_out(row), trace_id)


@router.put("/schemas/{schema_id}", response_model=ApiResponse[ExtractionSchemaOut])
async def update_schema_by_id(
    request: Request,
    schema_id: uuid.UUID,
    payload: ExtractionSchemaUpdateIn,
    context: TenantContext = Depends(require_permissions("document.upload")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[ExtractionSchemaOut]:
    """Update a tenant-owned extraction schema."""
    trace_id = getattr(request.state, "correlation_id", "-")
    row = await update_schema(
        db,
        context=context,
        schema_id=schema_id,
        schema_definition=payload.schema_definition,
        extraction_instructions=payload.extraction_instructions,
        status=payload.status,
        correlation_id=trace_id,
    )
    return ok(_to_schema_out(row), trace_id)


@router.post(
    "/documents/{document_id}/extraction/map",
    response_model=ApiResponse[MapDocumentOut],
)
async def map_document_extraction(
    request: Request,
    document_id: uuid.UUID,
    payload: MapDocumentRequest,
    context: TenantContext = Depends(require_permissions("document.upload")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[MapDocumentOut]:
    """Map an uploaded document's extracted text/tables using a schema and optionally save to DB."""
    trace_id = getattr(request.state, "correlation_id", "-")
    mapped_json, saved_row = await map_document_with_schema(
        db,
        context=context,
        document_id=document_id,
        schema_id=payload.schema_id,
        save=payload.save,
        correlation_id=trace_id,
    )
    return ok(
        MapDocumentOut(
            document_id=document_id,
            schema_id=payload.schema_id,
            saved=saved_row is not None,
            extraction_id=saved_row.id if saved_row else None,
            version=saved_row.version if saved_row else None,
            result_json=mapped_json,
        ),
        trace_id,
    )


@router.put(
    "/documents/{document_id}/extraction",
    response_model=ApiResponse[ExtractionResultOut],
)
async def save_document_extraction_endpoint(
    request: Request,
    document_id: uuid.UUID,
    payload: SaveExtractionRequest,
    context: TenantContext = Depends(require_permissions("document.upload")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[ExtractionResultOut]:
    """Save or update reviewed custom JSON extraction result in PostgreSQL."""
    trace_id = getattr(request.state, "correlation_id", "-")
    row = await save_document_extraction(
        db,
        context=context,
        document_id=document_id,
        schema_id=payload.schema_id,
        result_json=payload.result_json,
        review_status=payload.review_status,
        correlation_id=trace_id,
    )
    return ok(_to_extraction_out(row), trace_id)


@router.get(
    "/documents/{document_id}/extraction",
    response_model=ApiResponse[ExtractionResultOut],
)
async def get_document_extraction_endpoint(
    request: Request,
    document_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("document.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[ExtractionResultOut]:
    """Get the latest saved structured extraction result for a document."""
    trace_id = getattr(request.state, "correlation_id", "-")
    row = await get_document_extraction(db, context=context, document_id=document_id)
    return ok(_to_extraction_out(row), trace_id)


@router.get("/documents/{document_id}/export")
async def export_document_json(
    document_id: uuid.UUID,
    pretty: bool = Query(default=True),
    context: TenantContext = Depends(require_permissions("document.read")),
    db: AsyncSession = Depends(get_db_session),
) -> Response:
    """Expose the saved custom JSON directly for external consumers (e.g. .NET Core)."""
    row = await get_document_extraction(db, context=context, document_id=document_id)
    body = json.dumps(row.result_json, indent=2 if pretty else None, ensure_ascii=False)
    return Response(content=body, media_type="application/json")


class ResolveIssueRequest(BaseModel):
    resolution_note: str | None = Field(default=None, max_length=500)


class ValidationIssueOut(BaseModel):
    id: uuid.UUID
    extraction_result_id: uuid.UUID
    field_path: str
    code: str
    severity: str
    message: str
    is_resolved: bool
    resolved_by: str | None = None
    resolved_at_utc: datetime | None = None
    resolution_note: str | None = None


@router.get(
    "/documents/{document_id}/issues",
    response_model=ApiResponse[list[ValidationIssueOut]],
)
async def get_document_validation_issues(
    request: Request,
    document_id: uuid.UUID,
    context: TenantContext = Depends(require_permissions("document.read")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[list[ValidationIssueOut]]:
    """List deterministic validation issues for a document's latest extraction."""
    trace_id = getattr(request.state, "correlation_id", "-")
    rows = await list_validation_issues(db, context=context, document_id=document_id)
    return ok(
        [
            ValidationIssueOut(
                id=r.id,
                extraction_result_id=r.extraction_result_id,
                field_path=r.field_path,
                code=r.code,
                severity=r.severity,
                message=r.message,
                is_resolved=r.is_resolved,
                resolved_by=r.resolved_by,
                resolved_at_utc=r.resolved_at_utc,
                resolution_note=r.resolution_note,
            )
            for r in rows
        ],
        trace_id,
    )


@router.post(
    "/extraction/issues/{issue_id}/resolve",
    response_model=ApiResponse[ValidationIssueOut],
)
async def resolve_document_validation_issue(
    request: Request,
    issue_id: uuid.UUID,
    body: ResolveIssueRequest,
    context: TenantContext = Depends(require_permissions("document.review")),
    db: AsyncSession = Depends(get_db_session),
) -> ApiResponse[ValidationIssueOut]:
    """Resolve a validation issue during human-in-the-loop review."""
    trace_id = getattr(request.state, "correlation_id", "-")
    r = await resolve_validation_issue(
        db, context=context, issue_id=issue_id, resolution_note=body.resolution_note
    )
    return ok(
        ValidationIssueOut(
            id=r.id,
            extraction_result_id=r.extraction_result_id,
            field_path=r.field_path,
            code=r.code,
            severity=r.severity,
            message=r.message,
            is_resolved=r.is_resolved,
            resolved_by=r.resolved_by,
            resolved_at_utc=r.resolved_at_utc,
            resolution_note=r.resolution_note,
        ),
        trace_id,
    )
