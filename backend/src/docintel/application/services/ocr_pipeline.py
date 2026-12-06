"""Dual-engine Docling + PaddleOCR ingestion and smart routing pipeline."""

from __future__ import annotations

import asyncio
import io
import logging
import re
from typing import Any

import pymupdf

from docintel.config.settings import Settings
from docintel.domain.exceptions import ProviderError, ValidationDomainError
from docintel.domain.interfaces.ocr_processor import IOcrProcessor
from docintel.infrastructure.di import get_ocr_processor
from docintel.infrastructure.adapters import (
    OpenCvLayoutProcessor,
    PdfPlumberTableExtractor,
    PyMuPdfProcessor,
)
from docintel.infrastructure.ocr.easyocr_adapter import strip_scanner_watermarks
from docintel.infrastructure.ocr.paddle_adapter import PaddleOcrProcessor
from docintel.application.services.merger import merge_docling_and_paddle_output

logger = logging.getLogger(__name__)

# Detect Indic, Arabic, CJK, or Cyrillic scripts that benefit from multilingual OCR verification
_NON_LATIN_SCRIPT_RE = re.compile(
    r"[\u0400-\u04FF\u0600-\u06FF\u0900-\u0DFF\u3040-\u30FF\u4E00-\u9FFF\uAC00-\uD7AF]"
)


def contains_non_latin_script(text: str) -> bool:
    """Return True if text contains Indic, Arabic, CJK, or Cyrillic characters."""
    return bool(_NON_LATIN_SCRIPT_RE.search(text or ""))


def build_ocr_engine(provider_name: str, settings: Settings) -> IOcrProcessor | None:
    """Instantiate configured OCR processor via the centralized DI registry."""
    return get_ocr_processor(provider_name, settings)


async def recognize_with_fallback(
    image_bytes: bytes,
    *,
    primary: IOcrProcessor,
    fallback: IOcrProcessor | None,
    language_hint: str | None,
) -> dict[str, Any]:
    """Run primary OCR engine with optional fallback on ProviderError."""
    try:
        return await primary.recognize_page(image_bytes, language_hint=language_hint)
    except ProviderError:
        if fallback is not None:
            return await fallback.recognize_page(image_bytes, language_hint=language_hint)
        raise


def _run_docling_sync(
    file_bytes: bytes,
    *,
    filename: str,
    do_table_structure: bool = True,
) -> dict[str, Any]:
    """Run IBM Docling DocumentConverter with do_ocr=False for layout, reading order, and tables."""
    from docling.datamodel.base_models import DocumentStream, InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    pipeline_opts = PdfPipelineOptions(
        do_ocr=False,
        do_table_structure=do_table_structure,
    )
    converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_opts),
        }
    )
    stream = DocumentStream(name=filename, stream=io.BytesIO(file_bytes))
    conv_result = converter.convert(stream)
    doc = conv_result.document

    sections: list[str] = []
    zones: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []

    for item, _level in doc.iterate_items():
        label = str(getattr(item, "label", "") or "").lower()
        text = str(getattr(item, "text", "") or "").strip()
        prov_list = getattr(item, "prov", None) or []
        pno = int(getattr(prov_list[0], "page_no", 1)) if prov_list else 1
        bbox_obj = getattr(prov_list[0], "bbox", None) if prov_list else None
        bbox = (
            [float(bbox_obj.l), float(bbox_obj.t), float(bbox_obj.r), float(bbox_obj.b)]
            if bbox_obj is not None and hasattr(bbox_obj, "l")
            else []
        )
        if ("header" in label or "title" in label) and text and text not in sections:
            sections.append(text)
        if bbox:
            zones.append({"page_number": pno, "label": label, "bbox": bbox, "text": text})

    for idx, tbl in enumerate(getattr(doc, "tables", []) or [], start=1):
        prov_list = getattr(tbl, "prov", None) or []
        pno = int(getattr(prov_list[0], "page_no", 1)) if prov_list else 1
        md = tbl.export_to_markdown(doc=doc) if hasattr(tbl, "export_to_markdown") else ""
        tables.append({"table_index": idx, "page_number": pno, "markdown": md})

    markdown_text = doc.export_to_markdown() if hasattr(doc, "export_to_markdown") else ""
    return {
        "markdown": markdown_text,
        "sections": sections,
        "zones": zones,
        "tables": tables,
        "engine": "Docling",
    }


async def extract_docling_layout(
    file_bytes: bytes,
    *,
    filename: str,
    do_table_structure: bool = True,
) -> dict[str, Any] | None:
    """Async wrapper for Docling layout/table analysis; returns None if unavailable."""
    try:
        return await asyncio.to_thread(
            _run_docling_sync,
            file_bytes,
            filename=filename,
            do_table_structure=do_table_structure,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Docling layout pass skipped/failed for %s: %s", filename, exc)
        return None


async def run_dual_engine_ingestion(
    *,
    filename: str,
    resolved_type: str,
    data: bytes,
    settings: Settings,
    language_hint: str | None = None,
) -> dict[str, Any]:
    """Execute smart routing: Docling-Native for clean digital PDFs, Docling+PaddleOCR otherwise."""
    pdf_processor = PyMuPdfProcessor()
    table_extractor = PdfPlumberTableExtractor()
    ocr_processor = build_ocr_engine(settings.ocr_provider, settings) or PaddleOcrProcessor(
        min_confidence=settings.ocr_min_confidence
    )
    ocr_fallback = build_ocr_engine(settings.ocr_fallback_provider, settings)
    layout_processor = OpenCvLayoutProcessor()
    effective_lang = language_hint or settings.ocr_languages

    pages_out: list[dict[str, Any]] = []
    docling_layout: dict[str, Any] | None = None
    ocr_used = False

    if resolved_type == "application/pdf":
        raw_pages = await pdf_processor.extract_pages(data)
        try:
            doc = pymupdf.open(stream=data, filetype="pdf")
        except Exception as exc:
            raise ValidationDomainError(
                code="FILE_INVALID", message="Unable to parse PDF document."
            ) from exc

        try:
            needs_multilingual_ocr = any(
                p.get("needs_ocr") or contains_non_latin_script(str(p.get("text") or ""))
                for p in raw_pages
            )
            docling_layout = await extract_docling_layout(
                data, filename=filename, do_table_structure=True
            )

            for page_info in raw_pages:
                pno = int(page_info["page_number"])
                tables = await table_extractor.extract_tables(data, pno)
                text = strip_scanner_watermarks(str(page_info.get("text") or ""))
                engine = "Docling-Native" if docling_layout else "pymupdf"
                layout: dict[str, Any] | None = None
                blocks: list[dict[str, Any]] = list(page_info.get("blocks") or [])
                low_confidence_spans: list[dict[str, Any]] = []

                page_needs_ocr = bool(page_info.get("needs_ocr")) or (
                    needs_multilingual_ocr and contains_non_latin_script(text)
                )

                if page_needs_ocr:
                    ocr_used = True
                    pix = doc[pno - 1].get_pixmap(dpi=300)
                    png_bytes = pix.tobytes("png")
                    ocr_res = await recognize_with_fallback(
                        png_bytes,
                        primary=ocr_processor,
                        fallback=ocr_fallback,
                        language_hint=effective_lang,
                    )
                    layout = await layout_processor.analyze_layout(png_bytes)
                    ocr_text = strip_scanner_watermarks(str(ocr_res.get("text") or ""))
                    if ocr_text:
                        text = (
                            f"{text}\n\n[OCR]\n{ocr_text}".strip()
                            if text and len(text) >= 20 and ocr_text not in text
                            else ocr_text
                        )
                        engine = str(ocr_res.get("engine") or "paddleocr")
                        blocks = list(ocr_res.get("blocks") or blocks)
                        low_confidence_spans = list(ocr_res.get("low_confidence_spans") or [])
                        if not tables and ocr_res.get("tables"):
                            tables = list(ocr_res.get("tables") or [])

                pages_out.append(
                    {
                        "page_number": pno,
                        "detected_content_type": "scanned" if page_needs_ocr else "digital",
                        "selected_engine": engine,
                        "text": text,
                        "blocks": blocks,
                        "tables": tables,
                        "layout": layout,
                        "low_confidence_spans": low_confidence_spans,
                        "width": page_info.get("width"),
                        "height": page_info.get("height"),
                    }
                )
        finally:
            doc.close()
    else:
        ocr_used = True
        ocr_res = await recognize_with_fallback(
            data,
            primary=ocr_processor,
            fallback=ocr_fallback,
            language_hint=effective_lang,
        )
        layout = await layout_processor.analyze_layout(data)
        pages_out.append(
            {
                "page_number": 1,
                "detected_content_type": "image",
                "selected_engine": str(ocr_res.get("engine") or "paddleocr"),
                "text": strip_scanner_watermarks(str(ocr_res.get("text") or "")),
                "blocks": list(ocr_res.get("blocks") or []),
                "tables": list(ocr_res.get("tables") or []),
                "layout": layout,
                "low_confidence_spans": list(ocr_res.get("low_confidence_spans") or []),
                "width": layout.get("width"),
                "height": layout.get("height"),
            }
        )

    ocr_engine_label = "Docling+PaddleOCR" if ocr_used else "Docling-Native"
    merged_payload = merge_docling_and_paddle_output(
        pages=pages_out,
        docling_layout=docling_layout,
        min_confidence=settings.ocr_min_confidence,
    )

    return {
        "pages": pages_out,
        "ocr_engine_label": ocr_engine_label,
        "merged_payload": merged_payload,
        "docling_layout": docling_layout,
    }
