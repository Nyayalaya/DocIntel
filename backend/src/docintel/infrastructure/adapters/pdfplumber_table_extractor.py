"""pdfplumber implementation of ITableExtractor for PDF table extraction."""

import io
from typing import Any

import pdfplumber

from docintel.domain.exceptions import ValidationDomainError
from docintel.domain.interfaces.table_extractor import ITableExtractor


class PdfPlumberTableExtractor(ITableExtractor):
    """Extracts structured tables (rows & cells) from a PDF page using pdfplumber."""

    async def extract_tables(self, file_bytes: bytes, page_number: int) -> list[dict[str, Any]]:
        if not file_bytes:
            raise ValidationDomainError(code="FILE_INVALID", message="PDF payload is empty.")

        try:
            with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
                if page_number < 1 or page_number > len(pdf.pages):
                    return []
                page = pdf.pages[page_number - 1]
                raw_tables = page.extract_tables() or []
        except Exception as exc:
            raise ValidationDomainError(
                code="FILE_INVALID",
                message="Unable to extract tables from PDF.",
            ) from exc

        results: list[dict[str, Any]] = []
        for idx, table in enumerate(raw_tables, start=1):
            cleaned_rows = [
                [cell.strip() if isinstance(cell, str) else "" for cell in row]
                for row in table
                if row and any(cell is not None and str(cell).strip() for cell in row)
            ]
            if cleaned_rows:
                results.append(
                    {
                        "table_index": idx,
                        "page_number": page_number,
                        "row_count": len(cleaned_rows),
                        "col_count": max(len(r) for r in cleaned_rows),
                        "rows": cleaned_rows,
                        "engine": "pdfplumber",
                    }
                )
        return results
