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
        raw_results = reader.readtext(img, detail=1, paragraph=False)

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

        blocks.sort(key=lambda b: (round(b["bbox"][1] / 20), b["bbox"][0]))
        lines = [b["text"] for b in blocks]
        avg_conf = (
            round(sum(b["confidence"] for b in blocks) / len(blocks), 4) if blocks else None
        )

        return {
            "text": "\n".join(lines),
            "blocks": blocks,
            "avg_confidence": avg_conf,
            "preprocessing": preprocess_meta,
            "languages": langs,
            "engine": "easyocr",
        }
