"""Stateless document preview extraction service (Docling + PaddleOCR + optional LLM)."""

from __future__ import annotations

import hashlib
from typing import Any

from docintel.application.services.documents.validation import validate_upload_file
from docintel.application.services.llm_extractor import run_llm_extraction
from docintel.application.services.markdown_serializer import serialize_pages_to_markdown
from docintel.application.services.ocr_pipeline import run_dual_engine_ingestion
from docintel.config.settings import Settings


async def preview_extract_document(
    *,
    filename: str,
    content_type: str,
    data: bytes,
    settings: Settings,
    language_hint: str | None = None,
    document_type_hint: str | None = None,
    run_idp: bool = False,
) -> dict[str, Any]:
    """Run Docling + PaddleOCR dual-engine ingestion, spatial merge, and optional LLM extraction."""
    resolved_type = validate_upload_file(
        filename=filename,
        content_type=content_type,
        data=data,
        max_upload_mb=settings.max_upload_mb,
    )
    sha256 = hashlib.sha256(data).hexdigest()
    effective_lang = language_hint or settings.ocr_languages

    ingestion = await run_dual_engine_ingestion(
        filename=filename,
        resolved_type=resolved_type,
        data=data,
        settings=settings,
        language_hint=effective_lang,
    )
    pages_out: list[dict[str, Any]] = ingestion["pages"]
    ocr_engine_label: str = ingestion["ocr_engine_label"]
    merged_payload: dict[str, Any] = ingestion["merged_payload"]

    combined_text = "\n\n".join(
        f"--- Page {p['page_number']} ---\n{p['text']}" for p in pages_out if p.get("text")
    )
    structured_markdown, ocr_warnings = serialize_pages_to_markdown(
        pages_out, min_confidence=settings.ocr_min_confidence
    )

    idp_data: dict[str, Any] | None = None
    if run_idp:
        idp_data = await run_llm_extraction(
            merged_payload=merged_payload,
            ocr_engine=ocr_engine_label,
            settings=settings,
            document_type_hint=document_type_hint,
            language_hint=effective_lang,
        )

    return {
        "original_file_name": filename,
        "content_type": resolved_type,
        "file_size": len(data),
        "sha256": sha256,
        "page_count": len(pages_out),
        "pages": pages_out,
        "combined_text": combined_text,
        "structured_markdown": structured_markdown,
        "merged_payload": merged_payload,
        "ocr_engine": ocr_engine_label,
        "ocr_warnings": ocr_warnings,
        "idp_data": idp_data,
    }
