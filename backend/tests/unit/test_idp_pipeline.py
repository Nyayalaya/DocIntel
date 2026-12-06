"""Unit tests for the multilingual IDP pipeline, Markdown serializer, LLM fallback, and webhook delivery."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from docintel.config.settings import Settings
from docintel.domain.exceptions import RateLimitError, ValidationDomainError
from docintel.infrastructure.ocr.paddle_adapter import resolve_paddle_lang
from docintel.infrastructure.integrations.webhook_dispatcher import (
    deliver_extraction_callback,
    sign_webhook_payload,
    validate_callback_url,
)
from docintel.application.services.markdown_serializer import serialize_pages_to_markdown
from docintel.application.services.merger import (
    bbox_iou,
    center_in_box,
    merge_docling_and_paddle_output,
)
from docintel.application.services.ocr_pipeline import (
    contains_non_latin_script,
    run_dual_engine_ingestion,
)
from docintel.application.services.idp_extractor import extract_idp_document
from docintel.application.services.llm_extractor import run_llm_extraction


def test_requirements_txt_has_no_duplicate_packages() -> None:
    req_path = Path(__file__).resolve().parents[2] / "requirements.txt"
    pkgs: list[str] = []
    for line in req_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        pkg_name = stripped.split("==")[0].split("[")[0].strip().lower()
        pkgs.append(pkg_name)
    assert len(pkgs) == len(set(pkgs)), f"Duplicate packages found in requirements.txt: {pkgs}"


def test_resolve_paddle_lang_multilingual() -> None:
    assert resolve_paddle_lang("hi,en") == "hi"
    assert resolve_paddle_lang("ar,en") == "ar"
    assert resolve_paddle_lang("zh,en") == "ch"
    assert resolve_paddle_lang("ru,en") == "ru"
    assert resolve_paddle_lang("en") == "en"
    assert resolve_paddle_lang(None) == "en"


def test_serialize_pages_to_markdown_preserves_tables_and_flags_low_confidence() -> None:
    pages = [
        {
            "page_number": 1,
            "selected_engine": "paddleocr_onnx",
            "detected_content_type": "scanned",
            "blocks": [
                {"bbox": [10, 10, 200, 30], "text": "INVOICE #INV-0091", "confidence": 0.98},
                {"bbox": [10, 50, 200, 70], "text": "Batch: B99X", "confidence": 0.42},
            ],
            "tables": [
                {
                    "table_index": 1,
                    "rows": [["Item", "Qty", "Amount"], ["Widget A", "5", "125.50"]],
                }
            ],
            "low_confidence_spans": [],
        }
    ]
    md, warnings = serialize_pages_to_markdown(pages, min_confidence=0.65)
    assert "## Page 1" in md
    assert "INVOICE #INV-0091" in md
    assert "| Item | Qty | Amount |" in md
    assert "| Widget A | 5 | 125.50 |" in md
    assert len(warnings) == 1
    assert warnings[0]["text"] == "Batch: B99X"
    assert warnings[0]["reason"] == "low_ocr_confidence"


@pytest.mark.asyncio
async def test_extract_idp_document_falls_back_to_ollama_and_injects_audit() -> None:
    cfg = Settings(
        app_env="development",
        llm_provider="gemini",
        gemini_api_key="test-key",
        gemini_model="gemini-2.5-flash-lite",
        llm_fallback_provider="ollama",
        ollama_model="qwen2.5:7b",
        extraction_version="idp-v1.0.0",
    )
    sample_ollama_json = {
        "document_metadata": {
            "document_type": "invoice",
            "document_number": "INV-2026-0042",
            "document_date": "2026-12-01",
        },
        "entities": [{"name": "Acme Corp", "type": "organization", "value": "Acme Corp"}],
        "line_items": [{"description": "Paracetamol 500mg", "quantity": "10", "amount": "199.95"}],
        "financials": {"currency": "INR", "total_amount": "199.95"},
        "business_data": {"batch_number": "GUTC26002", "expiry": "12/27"},
        "custom_fields": {},
        "validation": {"is_valid": True, "warnings": [], "errors": []},
        "audit": {"ocr_engine": "llm-hallucinated", "processing_timestamp": "1999-01-01"},
    }

    with (
        patch(
            "docintel.infrastructure.llm.gemini_adapter.GeminiLlmProvider.generate_structured",
            new=AsyncMock(side_effect=RateLimitError(message="429 quota")),
        ),
        patch(
            "docintel.infrastructure.llm.llama_adapter.OllamaLlmProvider.generate_structured",
            new=AsyncMock(return_value=sample_ollama_json),
        ),
    ):
        result = await extract_idp_document(
            structured_markdown="## Page 1\nINV-2026-0042",
            ocr_engine="paddleocr_onnx",
            ocr_warnings=[{"page": 1, "text": "blurry", "confidence": 0.4, "reason": "low_ocr_confidence"}],
            page_count=1,
            settings=cfg,
            document_type_hint="invoice",
        )

    # Strict data integrity & backend audit injection
    assert result["document_metadata"]["document_number"] == "INV-2026-0042"
    assert result["financials"]["total_amount"] == "199.95"
    assert result["business_data"]["batch_number"] == "GUTC26002"
    assert result["audit"]["ocr_engine"] == "paddleocr_onnx"
    assert result["audit"]["llm_model"] == "ollama/qwen2.5:7b"
    assert result["audit"]["extraction_version"] == "idp-v1.0.0"
    assert result["audit"]["processing_timestamp"] != "1999-01-01"
    # OCR warning + Gemini fallback warning merged
    assert len(result["validation"]["warnings"]) == 2


def test_webhook_validation_and_signing() -> None:
    with pytest.raises(ValidationDomainError):
        validate_callback_url("ftp://invalid.local/hook")
    assert validate_callback_url("https://erp.example.com/webhook") == "https://erp.example.com/webhook"
    sig = sign_webhook_payload(b'{"ok":true}', "secret")
    assert sig.startswith("sha256=") and len(sig) == 71


@pytest.mark.asyncio
async def test_deliver_extraction_callback_succeeds() -> None:
    mock_response = httpx.Response(200, json={"received": True})
    with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=mock_response)):
        res = await deliver_extraction_callback(
            callback_url="https://erp.example.com/hook",
            payload={"document_id": "123", "status": "processed"},
            signing_secret="secret",
            correlation_id="corr-1",
            max_retries=1,
        )
    assert res["delivered"] is True
    assert res["status_code"] == 200
    assert res["attempts"] == 1


def test_spatial_merger_maps_ocr_spans_to_docling_zones_and_tables() -> None:
    assert bbox_iou([0, 0, 10, 10], [0, 0, 10, 10]) == 1.0
    assert center_in_box([2, 2, 8, 8], [0, 0, 20, 20]) is True

    pages = [
        {
            "page_number": 1,
            "blocks": [
                {"bbox": [10, 10, 120, 25], "text": "COURT ORDER", "confidence": 0.96},
                {"bbox": [10, 35, 180, 50], "text": "Case No: CR-2026-881", "confidence": 0.94},
                {"bbox": [10, 60, 180, 75], "text": "Blurry Stamp", "confidence": 0.62},
                {"bbox": [12, 102, 80, 118], "text": "Item A", "confidence": 0.95},
                {"bbox": [102, 102, 180, 118], "text": "100.00", "confidence": 0.95},
            ],
            "tables": [],
            "low_confidence_spans": [],
        }
    ]
    docling_layout = {
        "sections": [],
        "zones": [
            {"page_number": 1, "label": "section_header", "bbox": [5, 5, 200, 30]},
            {"page_number": 1, "label": "text", "bbox": [5, 30, 200, 80]},
        ],
        "tables": [
            {
                "page_number": 1,
                "cell_bboxes": [
                    [[10, 100, 95, 125], [100, 100, 195, 125]],
                ],
            }
        ],
    }
    merged = merge_docling_and_paddle_output(
        pages=pages, docling_layout=docling_layout, min_confidence=0.80
    )
    assert "### COURT ORDER" in merged["text"]
    assert "Case No: CR-2026-881" in merged["key_values"]
    assert "| Item A | 100.00 |" in merged["tables"][0]
    assert merged["layout"]["page_count"] == 1
    assert "COURT ORDER" in merged["layout"]["sections"]
    assert any("Blurry Stamp" in s for s in merged["layout"]["low_confidence_spans"])
    # Ensure raw pixel coordinates are stripped from the intermediate LLM payload
    assert "102" not in str(merged["tables"])


def test_non_latin_script_detection() -> None:
    assert contains_non_latin_script("न्यायालय आदेश") is True
    assert contains_non_latin_script("محكمة الاستئناف") is True
    assert contains_non_latin_script("Invoice #12345") is False


@pytest.mark.asyncio
async def test_dual_engine_routing_docling_native_vs_paddle() -> None:
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Standard Digital Commercial Invoice #9001\nTotal: 500.00 USD\n" * 4)
    pdf_bytes = doc.tobytes()
    doc.close()

    cfg = Settings(app_env="development", ocr_min_confidence=0.80)
    with patch(
        "docintel.application.services.ocr_pipeline.extract_docling_layout",
        new=AsyncMock(return_value={"sections": ["Invoice"], "zones": [], "tables": [], "engine": "Docling"}),
    ):
        res = await run_dual_engine_ingestion(
            filename="digital.pdf",
            resolved_type="application/pdf",
            data=pdf_bytes,
            settings=cfg,
        )
    assert res["ocr_engine_label"] == "Docling-Native"
    assert res["merged_payload"]["layout"]["page_count"] == 1


@pytest.mark.asyncio
async def test_llm_extractor_falls_back_to_claude_haiku() -> None:
    cfg = Settings(
        app_env="development",
        llm_provider="gemini",
        gemini_api_key="test-gemini",
        gemini_model="gemini-3.1-flash-lite",
        llm_fallback_provider="claude-haiku",
        anthropic_api_key="test-anthropic",
        anthropic_model="claude-haiku-4-5",
        extraction_version="idp-v2.0.0",
    )
    haiku_out = {
        "document_metadata": {"document_type": "court_order", "document_number": "CR-2026-881"},
        "entities": [],
        "line_items": [],
        "financials": {},
        "business_data": {"court": "High Court"},
        "custom_fields": {},
        "validation": {"is_valid": True, "warnings": [], "errors": []},
        "audit": {},
    }
    merged = {
        "text": "## Page 1\nCR-2026-881",
        "tables": [],
        "key_values": ["Case No: CR-2026-881"],
        "layout": {"page_count": 1, "sections": ["ORDER"], "low_confidence_spans": []},
    }
    with (
        patch(
            "docintel.infrastructure.llm.gemini_adapter.GeminiLlmProvider.generate_structured",
            new=AsyncMock(side_effect=RateLimitError(message="429")),
        ),
        patch(
            "docintel.infrastructure.llm.claude_adapter.AnthropicLlmProvider.generate_structured",
            new=AsyncMock(return_value=haiku_out),
        ),
    ):
        result = await run_llm_extraction(
            merged_payload=merged,
            ocr_engine="Docling+PaddleOCR",
            settings=cfg,
            document_type_hint="court_order",
        )
    assert result["audit"]["ocr_engine"] == "Docling+PaddleOCR"
    assert result["audit"]["llm_model"] == "claude-haiku-4-5"
    assert result["audit"]["extraction_version"] == "idp-v2.0.0"
    assert result["business_data"]["court"] == "High Court"


def test_ssrf_protection_on_callback_urls() -> None:
    with pytest.raises(ValidationDomainError):
        validate_callback_url("http://127.0.0.1:8080/hook", allow_private_urls=False)
    with pytest.raises(ValidationDomainError):
        validate_callback_url("http://169.254.169.254/latest", allow_private_urls=False)
    assert (
        validate_callback_url("http://127.0.0.1:8080/hook", allow_private_urls=True)
        == "http://127.0.0.1:8080/hook"
    )


@pytest.mark.asyncio
async def test_platform_connector_formats_outbound_response() -> None:
    from docintel.infrastructure.integrations.platform_adapter import get_platform_connector
    from docintel.main import app

    assert "/api/v1/integrations/ingest" in app.openapi()["paths"]
    assert "/api/v1/documents/jobs/{job_id}" in app.openapi()["paths"]

    connector = get_platform_connector("erp")
    formatted = await connector.map_outbound_result(
        {
            "document_id": "doc-1",
            "job_id": "job-1",
            "external_document_id": "ERP-PO-99",
            "status": "processed",
            "job_status": "completed",
            "page_count": 1,
            "duration_ms": 120,
            "idp_data": {
                "document_metadata": {"document_type": "invoice"},
                "entities": [],
                "line_items": [{"description": "Bolt", "amount": "50.00"}],
                "financials": {"total_amount": "50.00"},
                "business_data": {},
                "custom_fields": {},
                "validation": {"is_valid": True, "warnings": [], "errors": []},
                "audit": {"ocr_engine": "Docling-Native"},
            },
        }
    )
    assert formatted["platform"] == "erp"
    assert formatted["external_document_id"] == "ERP-PO-99"
    assert formatted["structured_data"]["financials"]["total_amount"] == "50.00"
    assert formatted["audit"]["ocr_engine"] == "Docling-Native"

