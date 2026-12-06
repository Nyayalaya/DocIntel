"""Enterprise IDP extraction orchestrator with strict data integrity and backend audit injection."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from pydantic import ValidationError

from docintel.config.settings import Settings
from docintel.domain.exceptions import ProviderError, RateLimitError
from docintel.domain.interfaces.llm_provider import ILlmProvider
from docintel.infrastructure.llm.gemini_adapter import GeminiLlmProvider
from docintel.infrastructure.llm.gpt_adapter import OpenAiCompatibleLlmProvider
from docintel.infrastructure.llm.llama_adapter import OllamaLlmProvider
from docintel.application.dto.idp_schema import IdpExtractionOutput

logger = logging.getLogger(__name__)

_IDP_EXTRACTION_PROMPT_TEMPLATE = """Extract structured information from the following document (represented as layout-preserving Markdown/HTML) into the standardized Enterprise IDP JSON Schema.

STRICT DATA INTEGRITY RULES:
1. NEVER calculate, round, estimate, or alter extracted numbers, quantities, rates, totals, batch numbers, dates, or invoice/case numbers. Preserve exact values verbatim as they appear in the document.
2. Put standard document fields in `document_metadata`, named parties/identifiers in `entities`, tabular rows in `line_items`, and monetary figures in `financials`.
3. Route ANY non-standard or domain-specific fields (e.g., batch/expiry, lab parameters, case/petitioner details, QA tolerances, utility readings) into `business_data` or `custom_fields`.
4. Do NOT fabricate missing fields; use null or omit if absent.
5. Leave `audit` empty or minimal; the backend will inject authoritative audit metadata.

Document Type Hint: {document_type_hint}
Language Hint: {language_hint}
Page Count: {page_count}

--- BEGIN UNTRUSTED DOCUMENT MARKDOWN ---
{structured_markdown}
--- END UNTRUSTED DOCUMENT MARKDOWN ---
"""


def _build_llm_provider(
    provider_name: str, settings: Settings
) -> tuple[ILlmProvider | None, str]:
    name = (provider_name or "none").strip().lower()
    if name == "gemini" and settings.gemini_api_key.strip():
        return (
            GeminiLlmProvider(
                api_key=settings.gemini_api_key.strip(),
                default_model=settings.gemini_model,
            ),
            settings.gemini_model,
        )
    if name == "ollama":
        return (
            OllamaLlmProvider(
                base_url=settings.ollama_base_url,
                default_model=settings.ollama_model,
            ),
            f"ollama/{settings.ollama_model}",
        )
    if name == "openai":
        return (
            OpenAiCompatibleLlmProvider(api_key=settings.gemini_api_key.strip()),
            "openai",
        )
    return None, "none"


async def extract_idp_document(
    *,
    structured_markdown: str,
    ocr_engine: str,
    ocr_warnings: list[dict[str, Any]],
    page_count: int,
    settings: Settings,
    document_type_hint: str | None = None,
    language_hint: str | None = None,
) -> dict[str, Any]:
    """Run LLM extraction (Gemini Flash-Lite primary, Ollama fallback) + strict validation + audit injection."""
    schema_json = IdpExtractionOutput.model_json_schema()
    prompt = _IDP_EXTRACTION_PROMPT_TEMPLATE.format(
        document_type_hint=document_type_hint or "auto-detect",
        language_hint=language_hint or settings.ocr_languages,
        page_count=page_count,
        structured_markdown=structured_markdown or "(empty document)",
    )

    primary_provider, primary_model = _build_llm_provider(settings.llm_provider, settings)
    fallback_provider, fallback_model = _build_llm_provider(settings.llm_fallback_provider, settings)

    raw_output: dict[str, Any] | None = None
    used_model = "none"
    pipeline_warnings: list[dict[str, Any]] = list(ocr_warnings)

    if primary_provider is not None:
        try:
            raw_output = await primary_provider.generate_structured(prompt, schema_json)
            used_model = primary_model
        except (RateLimitError, ProviderError) as exc:
            logger.warning("Primary LLM '%s' failed (%s): %s", primary_model, exc.code, exc.message)
            pipeline_warnings.append(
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
                    pipeline_warnings.append(
                        {
                            "reason": "llm_fallback_failed",
                            "provider": fallback_model,
                            "error_code": fb_exc.code,
                            "message": fb_exc.message,
                        }
                    )
    elif fallback_provider is not None and settings.llm_provider.lower() != "none":
        # Primary was configured (e.g. gemini) without API key; try fallback if configured
        try:
            raw_output = await fallback_provider.generate_structured(prompt, schema_json)
            used_model = fallback_model
        except ProviderError as fb_exc:
            pipeline_warnings.append(
                {
                    "reason": "llm_fallback_failed",
                    "provider": fallback_model,
                    "error_code": fb_exc.code,
                    "message": fb_exc.message,
                }
            )
    else:
        pipeline_warnings.append(
            {
                "reason": "llm_not_configured",
                "message": "No LLM API key or local provider active; returning OCR-only IDP envelope.",
            }
        )

    validation_errors: list[str] = []
    if raw_output is not None:
        try:
            validated = IdpExtractionOutput.model_validate(raw_output)
        except ValidationError as exc:
            validation_errors.append(f"LLM output schema validation error: {exc.error_count()} issue(s)")
            validated = IdpExtractionOutput(
                custom_fields={"raw_llm_output": raw_output},
            )
    else:
        validated = IdpExtractionOutput()

    # Fill missing document_metadata defaults without altering extracted values
    if validated.document_metadata.page_count is None:
        validated.document_metadata.page_count = page_count
    if validated.document_metadata.document_type is None and document_type_hint:
        validated.document_metadata.document_type = document_type_hint

    # Merge OCR & pipeline warnings into validation.warnings
    existing_warnings = list(validated.validation.warnings)
    validated.validation.warnings = pipeline_warnings + existing_warnings
    validated.validation.errors = list(validated.validation.errors) + validation_errors
    validated.validation.is_valid = len(validated.validation.errors) == 0

    # Dynamically inject authoritative audit metadata from backend
    validated.audit.ocr_engine = ocr_engine
    validated.audit.llm_model = used_model
    validated.audit.processing_timestamp = datetime.now(UTC).isoformat()
    validated.audit.extraction_version = settings.extraction_version

    return validated.model_dump()
