"""Layout-aware serializer converting OCR/PDF blocks and tables into Structured Markdown/HTML."""

from __future__ import annotations

from typing import Any


def _escape_md_cell(value: Any) -> str:
    text = str(value or "").strip()
    return text.replace("|", "\\|").replace("\r\n", " ").replace("\n", " ")


def _table_to_markdown(table: dict[str, Any]) -> str:
    """Render a structured table (HTML from PP-StructureV2 or 2D rows) into Markdown/HTML."""
    html = str(table.get("html") or "").strip()
    if html and "<table" in html.lower():
        return html

    rows: list[list[Any]] = table.get("rows") or []
    if not rows:
        return ""

    col_count = max(len(r) for r in rows)
    if col_count == 0:
        return ""

    normalized_rows = [
        [_escape_md_cell(r[i] if i < len(r) else "") for i in range(col_count)]
        for r in rows
    ]
    header = normalized_rows[0]
    separator = ["---"] * col_count
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(separator) + " |",
    ]
    for row in normalized_rows[1:]:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def _blocks_to_markdown(blocks: list[dict[str, Any]]) -> str:
    """Order blocks in natural reading order (top-to-bottom bands, left-to-right) as Markdown."""
    if not blocks:
        return ""

    ordered = sorted(
        blocks,
        key=lambda b: (round(float((b.get("bbox") or [0, 0, 0, 0])[1]) / 18), float((b.get("bbox") or [0, 0, 0, 0])[0])),
    )

    lines: list[str] = []
    current_band: int | None = None
    row_tokens: list[str] = []

    for blk in ordered:
        text = str(blk.get("text") or "").strip()
        if not text:
            continue
        bbox = blk.get("bbox") or [0.0, 0.0, 0.0, 0.0]
        band = round(float(bbox[1]) / 18)
        region_type = str(blk.get("region_type") or "").lower()

        if current_band is None or band == current_band:
            if region_type == "title":
                row_tokens.append(f"### {text}")
            else:
                row_tokens.append(text)
            current_band = band
        else:
            if row_tokens:
                lines.append("  ".join(row_tokens))
            row_tokens = [f"### {text}" if region_type == "title" else text]
            current_band = band

    if row_tokens:
        lines.append("  ".join(row_tokens))

    return "\n".join(lines)


def serialize_pages_to_markdown(
    pages: list[dict[str, Any]],
    *,
    min_confidence: float = 0.65,
) -> tuple[str, list[dict[str, Any]]]:
    """Convert extracted pages into structured Markdown/HTML and collect low-confidence OCR warnings."""
    md_sections: list[str] = []
    warnings: list[dict[str, Any]] = []

    for page in pages:
        pno = int(page.get("page_number", 1))
        engine = str(page.get("selected_engine") or "unknown")
        content_type = str(page.get("detected_content_type") or "digital")

        parts: list[str] = [f"<!-- Page {pno} | engine={engine} | type={content_type} -->", f"## Page {pno}"]

        blocks: list[dict[str, Any]] = page.get("blocks") or []
        text = str(page.get("text") or "").strip()

        if blocks:
            body_md = _blocks_to_markdown(blocks)
            if body_md:
                parts.append(body_md)
        elif text:
            parts.append(text)

        for tbl in page.get("tables") or []:
            tbl_md = _table_to_markdown(tbl)
            if tbl_md:
                parts.append(tbl_md)

        md_sections.append("\n\n".join(parts))

        # Collect low-confidence OCR spans
        seen_snippets: set[tuple[int, str]] = set()
        for span in page.get("low_confidence_spans") or []:
            snippet = str(span.get("text") or "").strip()
            conf = float(span.get("confidence", 0.0))
            if snippet and (pno, snippet) not in seen_snippets:
                seen_snippets.add((pno, snippet))
                warnings.append(
                    {
                        "page": pno,
                        "text": snippet[:160],
                        "confidence": round(conf, 4),
                        "bbox": span.get("bbox"),
                        "reason": "low_ocr_confidence",
                    }
                )

        for blk in blocks:
            conf = blk.get("confidence")
            if conf is not None and float(conf) < min_confidence:
                snippet = str(blk.get("text") or "").strip()
                if snippet and (pno, snippet) not in seen_snippets:
                    seen_snippets.add((pno, snippet))
                    warnings.append(
                        {
                            "page": pno,
                            "text": snippet[:160],
                            "confidence": round(float(conf), 4),
                            "bbox": blk.get("bbox"),
                            "reason": "low_ocr_confidence",
                        }
                    )

    return "\n\n---\n\n".join(md_sections), warnings
