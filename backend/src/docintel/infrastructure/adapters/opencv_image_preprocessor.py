"""OpenCV degraded-scan preprocessing pipeline (illumination fix, denoise, CLAHE, deskew)."""

from typing import Any

import cv2
import numpy as np

from docintel.domain.exceptions import ValidationDomainError
from docintel.domain.interfaces.image_preprocessor import IImagePreprocessor


class OpenCvImagePreprocessor(IImagePreprocessor):
    """Enhances old, skewed, noisy, low-contrast scans (e.g. judiciary/archival) for OCR."""

    def __init__(self, *, min_width: int = 1600, max_skew_deg: float = 15.0) -> None:
        self.min_width = min_width
        self.max_skew_deg = max_skew_deg

    @staticmethod
    def _estimate_skew_angle(gray: np.ndarray) -> float:
        inv = cv2.bitwise_not(gray)
        _, thresh = cv2.threshold(inv, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        coords = np.column_stack(np.where(thresh > 0))
        if len(coords) < 50:
            return 0.0
        angle = cv2.minAreaRect(coords)[-1]
        if angle < -45:
            angle = -(90 + angle)
        elif angle > 45:
            angle = 90 - angle
        else:
            angle = -angle
        return float(angle)

    async def preprocess(self, image_bytes: bytes) -> tuple[bytes, dict[str, Any]]:
        if not image_bytes:
            raise ValidationDomainError(code="FILE_INVALID", message="Image payload is empty.")

        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            raise ValidationDomainError(code="FILE_INVALID", message="Unable to decode image.")

        height, width = img.shape[:2]
        upscaled = False
        if width < self.min_width:
            scale = min(2.5, self.min_width / max(width, 1))
            img = cv2.resize(
                img,
                (int(width * scale), int(height * scale)),
                interpolation=cv2.INTER_CUBIC,
            )
            upscaled = True

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # Normalize uneven lighting / yellowed paper / scanner shadows via background division
        bg_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (35, 35))
        background = cv2.morphologyEx(gray, cv2.MORPH_DILATE, bg_kernel)
        normalized = cv2.divide(gray, np.maximum(background, 1), scale=255)

        # Gentle non-local means denoising to suppress speckle/grain without breaking thin strokes
        denoised = cv2.fastNlMeansDenoising(normalized, h=8, templateWindowSize=7, searchWindowSize=21)

        # CLAHE local contrast enhancement for faded ink
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(denoised)

        # Deskew if tilt is within reasonable scan bounds
        angle = self._estimate_skew_angle(enhanced)
        applied_angle = 0.0
        if 0.4 <= abs(angle) <= self.max_skew_deg:
            h, w = enhanced.shape[:2]
            center = (w / 2.0, h / 2.0)
            matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
            enhanced = cv2.warpAffine(
                enhanced,
                matrix,
                (w, h),
                flags=cv2.INTER_CUBIC,
                borderMode=cv2.BORDER_REPLICATE,
            )
            applied_angle = round(angle, 2)

        # Mild unsharp mask for crisp character edges
        blurred = cv2.GaussianBlur(enhanced, (0, 0), 1.2)
        sharpened = cv2.addWeighted(enhanced, 1.35, blurred, -0.35, 0)

        rgb = cv2.cvtColor(sharpened, cv2.COLOR_GRAY2BGR)
        ok_enc, buf = cv2.imencode(".png", rgb)
        if not ok_enc:
            raise ValidationDomainError(code="FILE_INVALID", message="Failed to encode preprocessed image.")

        return buf.tobytes(), {
            "engine": "opencv_degraded_scan",
            "upscaled": upscaled,
            "deskew_angle_deg": applied_angle,
        }
