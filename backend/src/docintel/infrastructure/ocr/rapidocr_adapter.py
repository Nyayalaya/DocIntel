"""RapidOCR (ONNX Runtime) implementation of IOcrProcessor with degraded-scan preprocessing."""

from typing import Any

import cv2
import numpy as np
from rapidocr_onnxruntime import RapidOCR

from docintel.domain.exceptions import ValidationDomainError
from docintel.domain.interfaces.image_preprocessor import IImagePreprocessor
from docintel.domain.interfaces.ocr_processor import IOcrProcessor
from docintel.infrastructure.adapters.opencv_image_preprocessor import OpenCvImagePreprocessor


class RapidOcrProcessor(IOcrProcessor):
    """Recognizes text and bounding boxes from old/degraded/scanned pages via RapidOCR."""

    def __init__(
        self,
        *,
        preprocessor: IImagePreprocessor | None = None,
        enable_preprocessing: bool = True,
    ) -> None:
        self._engine: RapidOCR | None = None
        self._enable_preprocessing = enable_preprocessing
        self._preprocessor = preprocessor or OpenCvImagePreprocessor()

    def _get_engine(self) -> RapidOCR:
        if self._engine is None:
            self._engine = RapidOCR(box_thresh=0.45, unclip_ratio=1.8)
        return self._engine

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

        result, _ = self._get_engine()(img)
        blocks: list[dict[str, Any]] = []

        if result:
            for item in result:
                box, text, score = item[0], str(item[1]).strip(), float(item[2])
                if not text:
                    continue
                xs = [float(p[0]) for p in box]
                ys = [float(p[1]) for p in box]
                blocks.append(
                    {
                        "bbox": [min(xs), min(ys), max(xs), max(ys)],
                        "text": text,
                        "confidence": round(score, 4),
                    }
                )

        # Sort in natural reading order (top-to-bottom line bands, left-to-right)
        blocks.sort(key=lambda b: (round(b["bbox"][1] / 18), b["bbox"][0]))
        lines = [b["text"] for b in blocks]
        avg_conf = (
            round(sum(b["confidence"] for b in blocks) / len(blocks), 4) if blocks else None
        )

        return {
            "text": "\n".join(lines),
            "blocks": blocks,
            "avg_confidence": avg_conf,
            "preprocessing": preprocess_meta,
            "language_hint": language_hint,
            "engine": "rapidocr_onnxruntime",
        }
