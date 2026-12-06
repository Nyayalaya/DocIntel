"""Optional Surya OCR implementation of IOcrProcessor for multilingual fallback."""

from __future__ import annotations

import io
from typing import Any

from PIL import Image

from docintel.domain.exceptions import ProviderError, ValidationDomainError
from docintel.domain.interfaces.ocr_processor import IOcrProcessor


class SuryaOcrProcessor(IOcrProcessor):
    """Multilingual OCR fallback using Surya OCR when installed."""

    def __init__(self, *, min_confidence: float = 0.65) -> None:
        self._min_confidence = min_confidence
        self._foundation_predictor: Any = None
        self._recognition_predictor: Any = None
        self._detection_predictor: Any = None

    def _load_predictors(self) -> tuple[Any, Any]:
        try:
            from surya.detection import DetectionPredictor
            from surya.recognition import RecognitionPredictor
        except ImportError as exc:
            raise ProviderError(
                code="PROVIDER_NOT_CONFIGURED",
                message="surya-ocr is not installed. Install optional 'idp-ocr' extras to enable Surya.",
            ) from exc

        if self._recognition_predictor is None:
            try:
                from surya.foundation import FoundationPredictor

                self._foundation_predictor = FoundationPredictor()
                self._recognition_predictor = RecognitionPredictor(self._foundation_predictor)
            except ImportError:
                self._recognition_predictor = RecognitionPredictor()
            self._detection_predictor = DetectionPredictor()
        return self._recognition_predictor, self._detection_predictor

    async def recognize_page(
        self, image_bytes: bytes, language_hint: str | None = None
    ) -> dict[str, Any]:
        if not image_bytes:
            raise ValidationDomainError(code="FILE_INVALID", message="Image payload is empty.")

        try:
            image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        except Exception as exc:
            raise ValidationDomainError(
                code="FILE_INVALID", message="Unable to decode image for Surya OCR."
            ) from exc

        rec_predictor, det_predictor = self._load_predictors()
        langs = (
            [lang.strip() for lang in language_hint.split(",") if lang.strip()]
            if language_hint
            else ["en"]
        )

        try:
            predictions = rec_predictor([image], [langs], det_predictor)
        except TypeError:
            predictions = rec_predictor([image], det_predictor=det_predictor)

        blocks: list[dict[str, Any]] = []
        if predictions:
            page_pred = predictions[0]
            for line in getattr(page_pred, "text_lines", []):
                text = str(getattr(line, "text", "") or "").strip()
                if not text:
                    continue
                conf = float(getattr(line, "confidence", 1.0) or 1.0)
                bbox = list(getattr(line, "bbox", [0.0, 0.0, 0.0, 0.0]))
                blocks.append(
                    {
                        "bbox": [float(v) for v in bbox[:4]],
                        "text": text,
                        "confidence": round(conf, 4),
                    }
                )

        blocks.sort(key=lambda b: (round(b["bbox"][1] / 18), b["bbox"][0]))
        lines = [b["text"] for b in blocks]
        avg_conf = (
            round(sum(b["confidence"] for b in blocks) / len(blocks), 4) if blocks else None
        )
        low_conf = [
            {"text": b["text"], "confidence": b["confidence"], "bbox": b["bbox"]}
            for b in blocks
            if b["confidence"] < self._min_confidence
        ]

        return {
            "text": "\n".join(lines),
            "blocks": blocks,
            "tables": [],
            "avg_confidence": avg_conf,
            "low_confidence_spans": low_conf,
            "language_hint": language_hint,
            "engine": "surya_ocr",
        }
