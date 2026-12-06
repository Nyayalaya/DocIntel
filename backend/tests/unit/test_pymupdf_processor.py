"""Unit tests for PyMuPdfProcessor."""

import pymupdf
import pytest

from docintel.domain.exceptions import ValidationDomainError
from docintel.infrastructure.adapters.pymupdf_processor import PyMuPdfProcessor


async def test_pymupdf_processor_extracts_text_and_geometry() -> None:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 72), "DocIntel Test Document")
    pdf_bytes = doc.tobytes()
    doc.close()

    processor = PyMuPdfProcessor()
    pages = await processor.extract_pages(pdf_bytes)

    assert len(pages) == 1
    assert pages[0]["page_number"] == 1
    assert "DocIntel Test Document" in pages[0]["text"]
    assert pages[0]["width"] == 595.0
    assert pages[0]["height"] == 842.0
    assert pages[0]["needs_ocr"] is False
    assert pages[0]["engine"] == "pymupdf"
    assert len(pages[0]["blocks"]) >= 1


async def test_pymupdf_processor_rejects_invalid_bytes() -> None:
    processor = PyMuPdfProcessor()
    with pytest.raises(ValidationDomainError) as exc:
        await processor.extract_pages(b"not-a-pdf")
    assert exc.value.code == "FILE_INVALID"
