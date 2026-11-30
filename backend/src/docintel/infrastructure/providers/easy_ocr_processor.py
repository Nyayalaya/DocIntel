"""EasyOCR implementation of IOcrProcessor supporting Hindi, English, and 80+ languages."""

import re
from typing import Any

import cv2
import easyocr
import numpy as np

from docintel.core.exceptions import ValidationDomainError
from docintel.core.interfaces.image_preprocessor import IImagePreprocessor
from docintel.core.interfaces.ocr_processor import IOcrProcessor
from docintel.infrastructure.providers.opencv_image_preprocessor import OpenCvImagePreprocessor

_WATERMARK_RE = re.compile(
    r"(?im)^\s*(?:scanned\s+(?:with|by)\s+(?:oken\s+scanner|camscanner|adobe\s+scan|tapscanner|microsoft\s+lens)|oken\s+scanner)\s*$"
)


def _cluster_blocks_into_rows(blocks: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Group OCR blocks into visual rows by vertical overlap, sorted left-to-right."""
    if not blocks:
        return []
    heights = sorted(max(1.0, b["bbox"][3] - b["bbox"][1]) for b in blocks)
    median_h = heights[len(heights) // 2]
    y_tol = max(10.0, median_h * 0.65)

    ordered = sorted(blocks, key=lambda b: ((b["bbox"][1] + b["bbox"][3]) / 2.0, b["bbox"][0]))
    rows: list[list[dict[str, Any]]] = []
    row_y_centers: list[float] = []

    for blk in ordered:
        yc = (blk["bbox"][1] + blk["bbox"][3]) / 2.0
        if rows and abs(yc - row_y_centers[-1]) <= y_tol:
            rows[-1].append(blk)
            row_y_centers[-1] = sum(
                (b["bbox"][1] + b["bbox"][3]) / 2.0 for b in rows[-1]
            ) / len(rows[-1])
        else:
            rows.append([blk])
            row_y_centers.append(yc)

    for row in rows:
        row.sort(key=lambda b: b["bbox"][0])
    return rows


def extract_tables_from_ocr_blocks(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Reconstruct 2D table grids from OCR bounding boxes using header column x-centers."""
    visual_rows = _cluster_blocks_into_rows(blocks)
    if len(visual_rows) < 2:
        return []

    header_hints = {
        "sno", "slno", "srno", "item", "description", "particulars", "packing",
        "batch", "exp", "qty", "quantity", "rate", "mrp", "dis", "disc", "amount", "total",
    }
    header_idx: int | None = None
    for idx, row in enumerate(visual_rows):
        if len(row) < 4:
            continue
        hits = sum(
            1
            for b in row
            if any(h in re.sub(r"[^a-z0-9]", "", b["text"].lower()) for h in header_hints)
        )
        if hits >= 3:
            header_idx = idx
            break

    if header_idx is None:
        return []

    header_row = visual_rows[header_idx]
    col_centers = [(b["bbox"][0] + b["bbox"][2]) / 2.0 for b in header_row]
    table_rows: list[list[str]] = [[b["text"] for b in header_row]]
    footer_stops = ("sub total", "subtotal", "grand total", "terms & conditions", "scan & book")

    for row in visual_rows[header_idx + 1 :]:
        joined = " ".join(b["text"] for b in row).lower()
        if any(stop in joined for stop in footer_stops):
            break
        cells = [""] * len(col_centers)
        for blk in row:
            cx = (blk["bbox"][0] + blk["bbox"][2]) / 2.0
            nearest = min(range(len(col_centers)), key=lambda i: abs(col_centers[i] - cx))
            cells[nearest] = f"{cells[nearest]} {blk['text']}".strip() if cells[nearest] else blk["text"]
        if any(cells):
            table_rows.append(cells)

    if len(table_rows) <= 1:
        return []
    return [{"table_index": 0, "rows": table_rows}]


def strip_scanner_watermarks(text: str) -> str:
    """Remove common mobile-scanner watermark lines from extracted text."""
    cleaned_lines = [
        line for line in text.splitlines() if not _WATERMARK_RE.match(line.strip())
    ]
    return "\n".join(cleaned_lines).strip()


class EasyOcrProcessor(IOcrProcessor):
    """Multilingual OCR processor using EasyOCR + OpenCV degraded-scan preprocessing."""

    def __init__(
        self,
        *,
        default_languages: list[str] | None = None,
        preprocessor: IImagePreprocessor | None = None,
        enable_preprocessing: bool = True,
    ) -> None:
        self._readers: dict[tuple[str, ...], easyocr.Reader] = {}
        self._default_languages = default_languages or ["hi", "en"]
        self._enable_preprocessing = enable_preprocessing
        self._preprocessor = preprocessor or OpenCvImagePreprocessor()

    def _parse_languages(self, language_hint: str | None) -> list[str]:
        if not language_hint or not language_hint.strip():
            return self._default_languages
        langs = [part.strip().lower() for part in language_hint.split(",") if part.strip()]
        return langs or self._default_languages

    def _get_reader(self, languages: list[str]) -> easyocr.Reader:
        key = tuple(sorted(set(languages)))
        if key not in self._readers:
            self._readers[key] = easyocr.Reader(list(key), gpu=False, verbose=False)
        return self._readers[key]

    async def recognize_page(
        self, image_bytes: bytes, language_hint: str | None = None
    ) -> dict[str, Any]:
        if not image_bytes:
            raise ValidationDomainError(code="FILE_INVALID", message="Image payload is empty.")

        preprocess_meta: dict[str, Any] | None = None
        target_bytes = image_bytes
        if self._enable_preprocessing:
            target_bytes, preprocess_meta = await self._preprocessor.preprocess(image_bytes)

        arr = np.frombuffer(target_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            raise ValidationDomainError(code="FILE_INVALID", message="Unable to decode image for OCR.")

        langs = self._parse_languages(language_hint)
        reader = self._get_reader(langs)
        raw_results = reader.readtext(
            img,
            detail=1,
            paragraph=False,
            min_size=5,
            low_text=0.3,
        )

        blocks: list[dict[str, Any]] = []
        for box, text, score in raw_results:
            cleaned_text = strip_scanner_watermarks(str(text).strip())
            if not cleaned_text:
                continue
            xs = [float(p[0]) for p in box]
            ys = [float(p[1]) for p in box]
            blocks.append(
                {
                    "bbox": [min(xs), min(ys), max(xs), max(ys)],
                    "text": cleaned_text,
                    "confidence": round(float(score), 4),
                }
            )

        visual_rows = _cluster_blocks_into_rows(blocks)
        lines = [b["text"] for row in visual_rows for b in row]
        tables = extract_tables_from_ocr_blocks(blocks)
        avg_conf = (
            round(sum(b["confidence"] for b in blocks) / len(blocks), 4) if blocks else None
        )

        return {
            "text": "\n".join(lines),
            "blocks": blocks,
            "tables": tables,
            "avg_confidence": avg_conf,
            "preprocessing": preprocess_meta,
            "languages": langs,
            "engine": "easyocr",
        }
