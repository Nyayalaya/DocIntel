"""Standardized Enterprise IDP JSON Schema definitions (industry-independent)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class IdpDocumentMetadata(BaseModel):
    document_type: str | None = None
    language: str | None = None
    page_count: int | None = None
    document_number: str | None = None
    document_date: str | None = None
    title: str | None = None
    issuer: str | None = None
    recipient: str | None = None


class IdpEntity(BaseModel):
    name: str
    type: str
    value: Any = None
    role: str | None = None
    confidence: float | None = None


class IdpFinancials(BaseModel):
    currency: str | None = None
    subtotal: str | float | int | None = None
    tax_amount: str | float | int | None = None
    discount_amount: str | float | int | None = None
    total_amount: str | float | int | None = None
    raw_amounts: dict[str, Any] = Field(default_factory=dict)


class IdpValidation(BaseModel):
    is_valid: bool = True
    warnings: list[dict[str, Any]] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class IdpAudit(BaseModel):
    ocr_engine: str = "unknown"
    llm_model: str = "none"
    processing_timestamp: str = ""
    extraction_version: str = "idp-v1.0.0"


class IdpExtractionOutput(BaseModel):
    """Standardized 8-section Enterprise IDP JSON Schema."""

    document_metadata: IdpDocumentMetadata = Field(default_factory=IdpDocumentMetadata)
    entities: list[IdpEntity] = Field(default_factory=list)
    line_items: list[dict[str, Any]] = Field(default_factory=list)
    financials: IdpFinancials = Field(default_factory=IdpFinancials)
    business_data: dict[str, Any] = Field(default_factory=dict)
    custom_fields: dict[str, Any] = Field(default_factory=dict)
    validation: IdpValidation = Field(default_factory=IdpValidation)
    audit: IdpAudit = Field(default_factory=IdpAudit)
