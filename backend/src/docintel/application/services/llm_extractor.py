"""Cost-routed LLM extraction layer consuming the merged Docling+PaddleOCR intermediate payload."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any

from pydantic import ValidationError

from docintel.config.settings import Settings
from docintel.domain.exceptions import ProviderError, RateLimitError
from docintel.infrastructure.di import get_llm_provider
from docintel.application.dto.idp_schema import IdpExtractionOutput

logger = logging.getLogger(__name__)

_LLM_EXTRACTOR_PROMPT = """Extract structured information from the following token-optimized document payload into the standardized Enterprise IDP JSON Schema.

STRICT DATA INTEGRITY RULES:
1. NEVER calculate, round, estimate, or alter extracted numbers, quantities, rates, totals, batch numbers, dates, or invoice/case numbers. Preserve exact values verbatim.
2. Put standard metadata in `document_metadata`, named parties/identifiers in `entities`, tabular rows in `line_items`, and monetary figures in `financials`.
3. Route ANY non-standard or domain-specific fields (e.g., batch/expiry, lab parameters, case/petitioner details, QA tolerances) into `business_data` or `custom_fields`.
4. Leave `audit` minimal; the backend injects authoritative `ocr_engine`, `processing_timestamp`, and `extraction_version`.

Document Type Hint: {document_type_hint}
Language Hint: {language_hint}

--- BEGIN MERGED INTERMEDIATE PAYLOAD ---
{merged_json}
--- END MERGED INTERMEDIATE PAYLOAD ---
"""


async def run_llm_extraction(
    *,
    merged_payload: dict[str, Any],
    ocr_engine: str,
    settings: Settings,
    document_type_hint: str | None = None,
    language_hint: str | None = None,
) -> dict[str, Any]:
    """Run cost-optimized LLM extraction (Gemini Flash-Lite -> Claude Haiku / Ollama) + audit injection."""
    schema_json = IdpExtractionOutput.model_json_schema()
    prompt = _LLM_EXTRACTOR_PROMPT.format(
        document_type_hint=document_type_hint or "auto-detect",
        language_hint=language_hint or settings.ocr_languages,
        merged_json=json.dumps(merged_payload, ensure_ascii=False),
    )

    primary_provider, primary_model = get_llm_provider(settings.llm_provider, settings)
    fallback_provider, fallback_model = get_llm_provider(settings.llm_fallback_provider, settings)

    raw_output: dict[str, Any] | None = None
    used_model = "none"
    low_conf_list = list((merged_payload.get("layout") or {}).get("low_confidence_spans") or [])
    warnings: list[dict[str, Any]] = [
        {"reason": "low_ocr_confidence", "detail": span} for span in low_conf_list
    ]

    if primary_provider is not None:
        try:
            raw_output = await primary_provider.generate_structured(prompt, schema_json)
            used_model = primary_model
        except (RateLimitError, ProviderError) as exc:
            logger.warning("Primary LLM '%s' failed (%s): %s", primary_model, exc.code, exc.message)
            warnings.append(
                {
                    "reason": "llm_primary_fallback",
                    "provider": primary_model,
                    "error_code": exc.code,
                    "message": exc.message,
                }
            )
            if fallback_provider is not None:
                try:
                    raw_output = await fallback_provider.generate_structured(prompt, schema_json)
                    used_model = fallback_model
                except ProviderError as fb_exc:
                    warnings.append(
                        {
                            "reason": "llm_fallback_failed",
                            "provider": fallback_model,
                            "error_code": fb_exc.code,
                            "message": fb_exc.message,
                        }
                    )
    elif fallback_provider is not None and settings.llm_provider.lower() != "none":
        try:
            raw_output = await fallback_provider.generate_structured(prompt, schema_json)
            used_model = fallback_model
        except ProviderError as fb_exc:
            warnings.append(
                {
                    "reason": "llm_fallback_failed",
                    "provider": fallback_model,
                    "error_code": fb_exc.code,
                    "message": fb_exc.message,
                }
            )
    else:
        warnings.append(
            {
                "reason": "llm_not_configured",
                "message": "No LLM API key or local provider active; returning merged OCR-only IDP envelope.",
            }
        )

    validation_errors: list[str] = []
    if raw_output is not None:
        try:
            validated = IdpExtractionOutput.model_validate(raw_output)
        except ValidationError as exc:
            validation_errors.append(f"LLM output schema validation error: {exc.error_count()} issue(s)")
            validated = IdpExtractionOutput(custom_fields={"raw_llm_output": raw_output})
    else:
        validated = IdpExtractionOutput()

    page_count = int((merged_payload.get("layout") or {}).get("page_count") or 0)
    if validated.document_metadata.page_count is None:
        validated.document_metadata.page_count = page_count
    if validated.document_metadata.document_type is None and document_type_hint:
        validated.document_metadata.document_type = document_type_hint

    validated.validation.warnings = warnings + list(validated.validation.warnings)
    validated.validation.errors = list(validated.validation.errors) + validation_errors
    validated.validation.is_valid = len(validated.validation.errors) == 0

    validated.audit.ocr_engine = ocr_engine
    validated.audit.llm_model = used_model
    validated.audit.processing_timestamp = datetime.now(UTC).isoformat()
    validated.audit.extraction_version = settings.extraction_version

    return validated.model_dump()
