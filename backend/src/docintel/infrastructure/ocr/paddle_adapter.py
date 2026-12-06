"""Multilingual PaddleOCR (PP-StructureV2 / PP-OCRv4) implementation of IOcrProcessor."""

from __future__ import annotations

import logging
from typing import Any

import cv2
import numpy as np

from docintel.domain.exceptions import ValidationDomainError
from docintel.domain.interfaces.image_preprocessor import IImagePreprocessor
from docintel.domain.interfaces.ocr_processor import IOcrProcessor
from docintel.infrastructure.adapters.opencv_image_preprocessor import OpenCvImagePreprocessor
from docintel.infrastructure.ocr.rapidocr_adapter import RapidOcrProcessor

logger = logging.getLogger(__name__)

# Map ISO-639-1 / regional hints to PaddleOCR language model identifiers
_PADDLE_LANG_MAP: dict[str, str] = {
    "en": "en",
    "hi": "hi",
    "mr": "mr",
    "ne": "ne",
    "ta": "ta",
    "te": "te",
    "kn": "kn",
    "ml": "ml",
    "bn": "bn",
    "gu": "gu",
    "pa": "pa",
    "ar": "ar",
    "fa": "fa",
    "ur": "ur",
    "zh": "ch",
    "ch": "ch",
    "zh-hant": "chinese_cht",
    "ja": "japan",
    "ko": "korean",
    "ru": "ru",
    "uk": "uk",
    "bg": "bg",
    "be": "be",
    "fr": "fr",
    "de": "german",
    "es": "es",
    "pt": "pt",
    "it": "it",
}


def resolve_paddle_lang(language_hint: str | None) -> str:
    """Resolve a comma-separated language hint (e.g., 'hi,en', 'ar,en') to a PaddleOCR lang."""
    if not language_hint:
        return "en"
    tokens = [tok.strip().lower() for tok in language_hint.split(",") if tok.strip()]
    # Prefer the first non-English script if present (multilingual models include Latin)
    for tok in tokens:
        if tok != "en" and tok in _PADDLE_LANG_MAP:
            return _PADDLE_LANG_MAP[tok]
    for tok in tokens:
        if tok in _PADDLE_LANG_MAP:
            return _PADDLE_LANG_MAP[tok]
    return "en"


class PaddleOcrProcessor(IOcrProcessor):
    """Multilingual layout-aware OCR using PaddleOCR (with PP-OCRv4 ONNX fallback)."""

    def __init__(
        self,
        *,
        preprocessor: IImagePreprocessor | None = None,
        enable_preprocessing: bool = True,
        min_confidence: float = 0.65,
        use_structure: bool = True,
    ) -> None:
        self._preprocessor = preprocessor or OpenCvImagePreprocessor()
        self._enable_preprocessing = enable_preprocessing
        self._min_confidence = min_confidence
        self._use_structure = use_structure
        self._paddle_engines: dict[str, Any] = {}
        self._structure_engine: Any = None
        self._onnx_fallback: RapidOcrProcessor | None = None

    def _has_native_paddleocr(self) -> bool:
        try:
            import paddleocr  # noqa: F401

            return True
        except ImportError:
            return False

    def _get_paddle_engine(self, lang: str) -> Any:
        if lang not in self._paddle_engines:
            from paddleocr import PaddleOCR

            self._paddle_engines[lang] = PaddleOCR(
                use_angle_cls=True,
                lang=lang,
                show_log=False,
            )
        return self._paddle_engines[lang]

    def _get_structure_engine(self, lang: str) -> Any:
        if self._structure_engine is None:
            from paddleocr import PPStructure

            self._structure_engine = PPStructure(
                table=True,
                ocr=True,
                lang=lang,
                show_log=False,
            )
        return self._structure_engine

    def _get_onnx_fallback(self) -> RapidOcrProcessor:
        if self._onnx_fallback is None:
            self._onnx_fallback = RapidOcrProcessor(
                preprocessor=self._preprocessor,
                enable_preprocessing=self._enable_preprocessing,
            )
        return self._onnx_fallback

    def _flag_low_confidence(self, blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [
            {
                "text": b["text"],
                "confidence": b["confidence"],
                "bbox": b["bbox"],
            }
            for b in blocks
            if b.get("confidence") is not None and float(b["confidence"]) < self._min_confidence
        ]

    async def recognize_page(
        self, image_bytes: bytes, language_hint: str | None = None
    ) -> dict[str, Any]:
        if not image_bytes:
            raise ValidationDomainError(code="FILE_INVALID", message="Image payload is empty.")

        paddle_lang = resolve_paddle_lang(language_hint)

        if not self._has_native_paddleocr():
            logger.debug("Native paddleocr not installed; using PP-OCRv4 ONNX (RapidOCR) backend.")
            res = await self._get_onnx_fallback().recognize_page(
                image_bytes, language_hint=language_hint
            )
            blocks = res.get("blocks") or []
            return {
                **res,
                "engine": "paddleocr_onnx",
                "resolved_language": paddle_lang,
                "tables": res.get("tables") or [],
                "low_confidence_spans": self._flag_low_confidence(blocks),
            }

        preprocess_meta: dict[str, Any] | None = None
        target_bytes = image_bytes
        if self._enable_preprocessing:
            target_bytes, preprocess_meta = await self._preprocessor.preprocess(image_bytes)

        arr = np.frombuffer(target_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            raise ValidationDomainError(
                code="FILE_INVALID", message="Unable to decode image for PaddleOCR."
            )

        blocks: list[dict[str, Any]] = []
        tables: list[dict[str, Any]] = []

        if self._use_structure:
            try:
                struct_engine = self._get_structure_engine(paddle_lang)
                struct_results = struct_engine(img) or []
                table_idx = 0
                for region in struct_results:
                    region_type = str(region.get("type") or "text").lower()
                    res_data = region.get("res")
                    if region_type == "table" and isinstance(res_data, dict):
                        table_idx += 1
                        tables.append(
                            {
                                "table_index": table_idx,
                                "bbox": region.get("bbox"),
                                "html": res_data.get("html", ""),
                                "rows": [],
                                "engine": "paddleocr_ppstructure",
                            }
                        )
                    elif isinstance(res_data, list):
                        for item in res_data:
                            text = str(item.get("text") or "").strip()
                            conf = float(item.get("confidence", 1.0))
                            box = item.get("text_region") or region.get("bbox") or [0, 0, 0, 0]
                            if not text:
                                continue
                            if isinstance(box, list) and box and isinstance(box[0], (list, tuple)):
                                xs = [float(p[0]) for p in box]
                                ys = [float(p[1]) for p in box]
                                bbox = [min(xs), min(ys), max(xs), max(ys)]
                            else:
                                bbox = [float(v) for v in box[:4]]
                            blocks.append(
                                {
                                    "bbox": bbox,
                                    "text": text,
                                    "confidence": round(conf, 4),
                                    "region_type": region_type,
                                }
                            )
            except Exception as exc:  # noqa: BLE001
                logger.warning("PP-StructureV2 failed, falling back to PP-OCRv4: %s", exc)
                blocks = []

        if not blocks:
            ocr_engine = self._get_paddle_engine(paddle_lang)
            raw = ocr_engine.ocr(img, cls=True) or []
            for page_lines in raw:
                if not page_lines:
                    continue
                for line in page_lines:
                    box, (text, score) = line[0], line[1]
                    cleaned = str(text).strip()
                    if not cleaned:
                        continue
                    xs = [float(p[0]) for p in box]
                    ys = [float(p[1]) for p in box]
                    blocks.append(
                        {
                            "bbox": [min(xs), min(ys), max(xs), max(ys)],
                            "text": cleaned,
                            "confidence": round(float(score), 4),
                        }
                    )

        blocks.sort(key=lambda b: (round(b["bbox"][1] / 18), b["bbox"][0]))
        lines = [b["text"] for b in blocks]
        avg_conf = (
            round(sum(b["confidence"] for b in blocks) / len(blocks), 4) if blocks else None
        )

        return {
            "text": "\n".join(lines),
            "blocks": blocks,
            "tables": tables,
            "avg_confidence": avg_conf,
            "low_confidence_spans": self._flag_low_confidence(blocks),
            "preprocessing": preprocess_meta,
            "language_hint": language_hint,
            "resolved_language": paddle_lang,
            "engine": "paddleocr",
        }
