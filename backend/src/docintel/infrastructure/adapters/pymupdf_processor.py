"""PyMuPDF implementation of IPdfProcessor for born-digital PDF extraction."""

import re
from typing import Any

import pymupdf

from docintel.domain.exceptions import ValidationDomainError
from docintel.domain.interfaces.pdf_processor import IPdfProcessor

_SCANNER_WATERMARK_RE = re.compile(
    r"(?im)^\s*(?:scanned\s+(?:with|by)\s+(?:oken\s+scanner|camscanner|adobe\s+scan|tapscanner|microsoft\s+lens)|oken\s+scanner)\s*$"
)


def _strip_watermarks(text: str) -> str:
    return "\n".join(
        line for line in text.splitlines() if not _SCANNER_WATERMARK_RE.match(line.strip())
    ).strip()


class PyMuPdfProcessor(IPdfProcessor):
    """Extracts per-page text, geometry, blocks, and image counts using PyMuPDF."""

    async def extract_pages(self, file_bytes: bytes) -> list[dict[str, Any]]:
        if not file_bytes:
            raise ValidationDomainError(code="FILE_INVALID", message="PDF payload is empty.")

        try:
            doc = pymupdf.open(stream=file_bytes, filetype="pdf")
        except Exception as exc:
            raise ValidationDomainError(
                code="FILE_INVALID",
                message="Unable to parse PDF document.",
            ) from exc

        pages: list[dict[str, Any]] = []
        try:
            for index, page in enumerate(doc, start=1):
                rect = page.rect
                raw_text = page.get_text("text") or ""
                text = _strip_watermarks(raw_text)
                raw_blocks = page.get_text("blocks") or []
                blocks = [
                    {
                        "bbox": [float(b[0]), float(b[1]), float(b[2]), float(b[3])],
                        "text": _strip_watermarks(str(b[4])),
                    }
                    for b in raw_blocks
                    if len(b) >= 5 and _strip_watermarks(str(b[4]))
                ]
                image_count = len(page.get_images(full=False))
                char_count = len(text.strip())
                needs_ocr = char_count == 0 or (char_count < 100 and image_count > 0)
                pages.append(
                    {
                        "page_number": index,
                        "width": float(rect.width),
                        "height": float(rect.height),
                        "text": text,
                        "char_count": char_count,
                        "image_count": image_count,
                        "needs_ocr": needs_ocr,
                        "blocks": blocks,
                        "engine": "pymupdf",
                    }
                )
        finally:
            doc.close()

        return pages
