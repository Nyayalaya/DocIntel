"""Tests for concrete providers and preview-extract -> confirm document upload wizard."""

import os

import pymupdf
import pytest
from httpx import ASGITransport, AsyncClient

from docintel.config.settings import get_settings
from docintel.infrastructure.database.session import dispose_engine, get_session_factory
from docintel.infrastructure.adapters import (
    InMemoryVectorStore,
    LocalHashEmbeddingProvider,
    LocalStructuredExtractor,
    OpenCvLayoutProcessor,
    PdfPlumberTableExtractor,
    RuleBasedDocumentClassifier,
)
from docintel.main import create_app
from docintel.application.services.identity_seeders.runner import run_all_seeders


def _make_sample_pdf(text: str = "Invoice Number: INV-1001\nTotal: 250.00") -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


async def test_concrete_providers_pipeline() -> None:
    pdf_bytes = _make_sample_pdf()
    tables = await PdfPlumberTableExtractor().extract_tables(pdf_bytes, 1)
    assert isinstance(tables, list)

    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    png_bytes = doc[0].get_pixmap(dpi=100).tobytes("png")
    doc.close()

    layout = await OpenCvLayoutProcessor().analyze_layout(png_bytes)
    assert layout["engine"] == "opencv"
    assert layout["region_count"] >= 1

    cls_res = await RuleBasedDocumentClassifier().classify(
        "medical purchase invoice", ["purchase_invoice", "court_order"]
    )
    assert cls_res["document_type"] == "purchase_invoice"

    ext_res = await LocalStructuredExtractor().extract(
        {"combined_text": "Invoice Number: INV-1001\nVendor: Acme"},
        {"properties": {"invoice_number": {"type": "string"}, "vendor": {"type": "string"}}},
    )
    assert ext_res["fields"]["invoice_number"] == "INV-1001"
    assert ext_res["fields"]["vendor"] == "Acme"

    vecs = await LocalHashEmbeddingProvider().embed_texts(["docintel test"])
    vs = InMemoryVectorStore()
    await vs.upsert_chunks("tenant-1", [{"id": "c1", "embedding": vecs[0], "metadata": {"tag": "a"}}])
    hits = await vs.query_similar("tenant-1", vecs[0], top_k=1)
    assert len(hits) == 1
    assert await vs.query_similar("tenant-2", vecs[0], top_k=1) == []


@pytest.mark.skipif(
    os.getenv("DOCINTEL_RUN_DB_TESTS") != "1",
    reason="Set DOCINTEL_RUN_DB_TESTS=1 to run PostgreSQL-backed document upload wizard tests.",
)
async def test_preview_extract_and_confirm_creates_database_entity(tmp_path) -> None:
    await dispose_engine()
    settings = get_settings().model_copy(update={"document_storage_path": str(tmp_path)})
    factory = get_session_factory(settings)
    async with factory() as session:
        await run_all_seeders(session, settings)

    app = create_app(settings)
    pdf_bytes = _make_sample_pdf("DocIntel Preview-Extract & Confirm Test")

    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            login_res = await client.post(
                "/api/v1/auth/login",
                json={
                    "email": settings.bootstrap_admin_email,
                    "password": settings.bootstrap_admin_password,
                },
            )
            token = login_res.json()["data"]["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            # 1. Preview-extract (does not create DB entity)
            before_list = await client.get("/api/v1/documents", headers=headers)
            before_total = before_list.json()["data"]["total"]

            preview_res = await client.post(
                "/api/v1/documents/preview-extract",
                headers=headers,
                files={"file": ("sample.pdf", pdf_bytes, "application/pdf")},
            )
            assert preview_res.status_code == 200
            preview_data = preview_res.json()["data"]
            assert preview_data["page_count"] == 1
            assert "DocIntel Preview-Extract & Confirm Test" in preview_data["combined_text"]

            after_preview_list = await client.get("/api/v1/documents", headers=headers)
            assert after_preview_list.json()["data"]["total"] == before_total

            # 2. Confirm (persists Document, DocumentPage, ProcessingJob)
            import json

            confirm_res = await client.post(
                "/api/v1/documents/confirm",
                headers=headers,
                files={"file": ("sample.pdf", pdf_bytes, "application/pdf")},
                data={
                    "extracted_pages_json": json.dumps(preview_data["pages"]),
                    "document_type_hint": "generic",
                },
            )
            assert confirm_res.status_code == 201
            doc_out = confirm_res.json()["data"]
            assert doc_out["original_file_name"] == "sample.pdf"
            assert doc_out["status"] == "processed"

            # Verify detail & content endpoints
            detail_res = await client.get(f"/api/v1/documents/{doc_out['id']}", headers=headers)
            assert detail_res.status_code == 200
            assert len(detail_res.json()["data"]["pages"]) == 1

            content_res = await client.get(f"/api/v1/documents/{doc_out['id']}/content", headers=headers)
            assert content_res.status_code == 200
            assert content_res.content == pdf_bytes
    finally:
        await dispose_engine()
