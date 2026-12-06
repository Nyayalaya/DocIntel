"""Structure-aware document chunking strategy preserving tables, sections, and provenance."""

from __future__ import annotations

import hashlib
from typing import Any

from docintel.domain.interfaces.chunking_strategy import IChunkingStrategy


def _estimate_tokens(text: str) -> int:
    return max(1, len((text or "").split()))


def _table_to_markdown(table: Any) -> str:
    if isinstance(table, dict):
        if table.get("markdown"):
            return str(table["markdown"]).strip()
        rows = table.get("rows") or []
    elif isinstance(table, list):
        rows = table
    else:
        return ""

    if not rows:
        return ""
    lines: list[str] = []
    for idx, row in enumerate(rows):
        if isinstance(row, dict):
            cells = [str(v or "").strip() for v in row.values()]
        elif isinstance(row, (list, tuple)):
            cells = [str(c or "").strip() for c in row]
        else:
            cells = [str(row).strip()]
        lines.append("| " + " | ".join(cells) + " |")
        if idx == 0:
            lines.append("| " + " | ".join("---" for _ in cells) + " |")
    return "\n".join(lines)


class StructureAwareChunker(IChunkingStrategy):
    """Splits normalized pages into ~400-600 token chunks with 15% overlap, keeping tables intact."""

    def __init__(self, target_tokens: int = 450, overlap_tokens: int = 65) -> None:
        self.target_tokens = target_tokens
        self.overlap_tokens = overlap_tokens

    def chunk_pages(
        self,
        pages: list[dict[str, Any]],
        metadata: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        chunks: list[dict[str, Any]] = []
        base_meta = dict(metadata or {})
        global_idx = 0

        for page in pages:
            page_num = int(page.get("page_number", 1))
            text = str(page.get("text") or "").strip()
            layout = page.get("layout") or {}
            sections = layout.get("sections") or []
            section_title = str(sections[0])[:255] if sections else None

            if text:
                words = text.split()
                step = max(1, self.target_tokens - self.overlap_tokens)
                for start in range(0, len(words), step):
                    window = words[start : start + self.target_tokens]
                    chunk_text = " ".join(window).strip()
                    if not chunk_text:
                        continue
                    content_hash = hashlib.sha256(chunk_text.encode("utf-8")).hexdigest()
                    chunks.append(
                        {
                            "page_number": page_num,
                            "chunk_index": global_idx,
                            "section_title": section_title,
                            "chunk_type": "text",
                            "content_text": chunk_text,
                            "content_hash": content_hash,
                            "token_count": len(window),
                            "bbox_json": None,
                            "metadata": {**base_meta, "page_number": page_num},
                        }
                    )
                    global_idx += 1
                    if start + self.target_tokens >= len(words):
                        break

            for tbl_idx, tbl in enumerate(page.get("tables") or []):
                md = _table_to_markdown(tbl)
                if not md:
                    continue
                content_hash = hashlib.sha256(md.encode("utf-8")).hexdigest()
                chunks.append(
                    {
                        "page_number": page_num,
                        "chunk_index": global_idx,
                        "section_title": section_title or f"Table {tbl_idx + 1}",
                        "chunk_type": "table",
                        "content_text": md,
                        "content_hash": content_hash,
                        "token_count": _estimate_tokens(md),
                        "bbox_json": tbl.get("bbox") if isinstance(tbl, dict) else None,
                        "metadata": {**base_meta, "page_number": page_num, "table_index": tbl_idx},
                    }
                )
                global_idx += 1

        return chunks
