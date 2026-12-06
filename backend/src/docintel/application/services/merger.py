"""Spatial coordinate merge layer mapping PaddleOCR spans into Docling layout & tables."""

from __future__ import annotations

import re
from typing import Any

_KV_LINE_RE = re.compile(r"^\s*([^:\n]{2,50}?)\s*[:\-]\s*(.+?)\s*$")


def bbox_iou(box_a: list[float], box_b: list[float]) -> float:
    """Compute Intersection-over-Union between two [x1, y1, x2, y2] bounding boxes."""
    if len(box_a) < 4 or len(box_b) < 4:
        return 0.0
    x1 = max(float(box_a[0]), float(box_b[0]))
    y1 = max(float(box_a[1]), float(box_b[1]))
    x2 = min(float(box_a[2]), float(box_b[2]))
    y2 = min(float(box_a[3]), float(box_b[3]))
    inter_w = max(0.0, x2 - x1)
    inter_h = max(0.0, y2 - y1)
    inter_area = inter_w * inter_h
    if inter_area <= 0.0:
        return 0.0
    area_a = max(0.0, float(box_a[2]) - float(box_a[0])) * max(0.0, float(box_a[3]) - float(box_a[1]))
    area_b = max(0.0, float(box_b[2]) - float(box_b[0])) * max(0.0, float(box_b[3]) - float(box_b[1]))
    union = area_a + area_b - inter_area
    return inter_area / union if union > 0.0 else 0.0


def center_in_box(span_box: list[float], target_box: list[float]) -> bool:
    """Return True if the center point of span_box falls inside target_box."""
    if len(span_box) < 4 or len(target_box) < 4:
        return False
    cx = (float(span_box[0]) + float(span_box[2])) / 2.0
    cy = (float(span_box[1]) + float(span_box[3])) / 2.0
    return (
        float(target_box[0]) <= cx <= float(target_box[2])
        and float(target_box[1]) <= cy <= float(target_box[3])
    )


def _table_rows_to_markdown(rows: list[list[Any]]) -> str:
    if not rows:
        return ""
    col_count = max(len(r) for r in rows)
    if col_count == 0:
        return ""
    norm = [
        [str(r[i] if i < len(r) else "").strip().replace("|", "\\|").replace("\n", " ") for i in range(col_count)]
        for r in rows
    ]
    lines = [
        "| " + " | ".join(norm[0]) + " |",
        "| " + " | ".join(["---"] * col_count) + " |",
    ]
    for row in norm[1:]:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def merge_docling_and_paddle_output(
    *,
    pages: list[dict[str, Any]],
    docling_layout: dict[str, Any] | None = None,
    min_confidence: float = 0.80,
) -> dict[str, Any]:
    """Merge Docling layout/table structure with PaddleOCR spans into a token-optimized payload.

    Strips verbose pixel coordinates from the returned LLM payload while preserving reading order,
    compact Markdown tables, key-value candidates, sections, and low-confidence OCR spans.
    """
    sections: list[str] = list((docling_layout or {}).get("sections") or [])
    compact_tables: list[str] = []
    key_values: list[str] = []
    low_confidence_spans: list[str] = []
    text_segments: list[str] = []

    seen_kv: set[str] = set()
    seen_low: set[str] = set()

    docling_tables = (docling_layout or {}).get("tables") or []
    docling_zones = (docling_layout or {}).get("zones") or []

    for page in pages:
        pno = int(page.get("page_number", 1))
        page_blocks: list[dict[str, Any]] = page.get("blocks") or []
        page_tables: list[dict[str, Any]] = page.get("tables") or []

        # Collect low-confidence spans (< min_confidence, default 0.80)
        for span in page.get("low_confidence_spans") or []:
            snippet = str(span.get("text") or "").strip()
            conf = float(span.get("confidence", 0.0))
            if snippet and snippet not in seen_low:
                seen_low.add(snippet)
                low_confidence_spans.append(f"[p{pno} conf={conf:.2f}] {snippet}")

        for blk in page_blocks:
            conf = blk.get("confidence")
            if conf is not None and float(conf) < min_confidence:
                snippet = str(blk.get("text") or "").strip()
                if snippet and snippet not in seen_low:
                    seen_low.add(snippet)
                    low_confidence_spans.append(f"[p{pno} conf={float(conf):.2f}] {snippet}")

        # Map OCR spans into Docling table cells via spatial overlap if cell bboxes exist
        page_docling_tables = [t for t in docling_tables if int(t.get("page_number", pno)) == pno]
        if page_docling_tables and page_blocks:
            for dtbl in page_docling_tables:
                cell_grid = dtbl.get("cell_bboxes")
                if isinstance(cell_grid, list) and cell_grid:
                    rebuilt_rows: list[list[str]] = []
                    for row_cells in cell_grid:
                        row_texts: list[str] = []
                        for cbox in row_cells:
                            matched = [
                                str(b.get("text") or "").strip()
                                for b in page_blocks
                                if center_in_box(b.get("bbox") or [], cbox)
                                or bbox_iou(b.get("bbox") or [], cbox) > 0.15
                            ]
                            row_texts.append(" ".join(t for t in matched if t))
                        if any(row_texts):
                            rebuilt_rows.append(row_texts)
                    md_tbl = _table_rows_to_markdown(rebuilt_rows)
                    if md_tbl:
                        compact_tables.append(md_tbl)
                elif dtbl.get("markdown"):
                    compact_tables.append(str(dtbl["markdown"]).strip())
        else:
            for tbl in page_tables:
                if tbl.get("markdown"):
                    compact_tables.append(str(tbl["markdown"]).strip())
                elif tbl.get("rows"):
                    md_tbl = _table_rows_to_markdown(tbl["rows"])
                    if md_tbl:
                        compact_tables.append(md_tbl)
                elif tbl.get("html"):
                    compact_tables.append(str(tbl["html"]).strip())

        # Group OCR spans into Docling layout zones when available, otherwise reading-order lines
        page_zones = [z for z in docling_zones if int(z.get("page_number", pno)) == pno]
        page_lines: list[str] = []

        if page_zones and page_blocks:
            used_indices: set[int] = set()
            for zone in page_zones:
                zbox = zone.get("bbox") or []
                zlabel = str(zone.get("label") or "section").lower()
                z_items: list[dict[str, Any]] = []
                for idx, blk in enumerate(page_blocks):
                    if idx in used_indices:
                        continue
                    bbox = blk.get("bbox") or []
                    if center_in_box(bbox, zbox) or bbox_iou(bbox, zbox) > 0.15:
                        used_indices.add(idx)
                        z_items.append(blk)
                if z_items:
                    z_items.sort(
                        key=lambda b: (round(float((b.get("bbox") or [0, 0, 0, 0])[1]) / 18), float((b.get("bbox") or [0, 0, 0, 0])[0]))
                    )
                    if "head" in zlabel or "title" in zlabel:
                        joined = " ".join(str(b.get("text") or "").strip() for b in z_items if str(b.get("text") or "").strip())
                        if joined and joined not in sections:
                            sections.append(joined)
                        if joined:
                            page_lines.append(f"### {joined}")
                    else:
                        # Group spans into visual lines within the zone
                        cur_band: int | None = None
                        cur_line: list[str] = []
                        for b in z_items:
                            txt = str(b.get("text") or "").strip()
                            if not txt:
                                continue
                            band = round(float((b.get("bbox") or [0, 0, 0, 0])[1]) / 18)
                            if cur_band is None or band == cur_band:
                                cur_line.append(txt)
                                cur_band = band
                            else:
                                page_lines.append(" ".join(cur_line))
                                cur_line = [txt]
                                cur_band = band
                        if cur_line:
                            page_lines.append(" ".join(cur_line))
            for idx, blk in enumerate(page_blocks):
                if idx not in used_indices:
                    txt = str(blk.get("text") or "").strip()
                    if txt:
                        page_lines.append(txt)
        else:
            raw_text = str(page.get("text") or "").strip()
            if raw_text:
                page_lines.extend(line.strip() for line in raw_text.splitlines() if line.strip())

        # Extract key-value candidates from reading-order lines
        for line in page_lines:
            m = _KV_LINE_RE.match(line)
            if m:
                kv_str = f"{m.group(1).strip()}: {m.group(2).strip()}"
                if kv_str not in seen_kv:
                    seen_kv.add(kv_str)
                    key_values.append(kv_str)

        if page_lines:
            text_segments.append(f"## Page {pno}\n" + "\n".join(page_lines))

    return {
        "text": "\n\n".join(text_segments),
        "tables": compact_tables,
        "key_values": key_values,
        "layout": {
            "page_count": len(pages),
            "sections": sections,
            "low_confidence_spans": low_confidence_spans,
        },
    }
