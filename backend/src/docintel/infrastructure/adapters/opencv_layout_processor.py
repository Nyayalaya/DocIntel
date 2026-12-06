"""OpenCV implementation of ILayoutProcessor for page region and contour detection."""

from typing import Any

import cv2
import numpy as np

from docintel.domain.exceptions import ValidationDomainError
from docintel.domain.interfaces.layout_processor import ILayoutProcessor


class OpenCvLayoutProcessor(ILayoutProcessor):
    """Analyzes page image layout regions using OpenCV morphological contour detection."""

    async def analyze_layout(self, page_image: bytes) -> dict[str, Any]:
        if not page_image:
            raise ValidationDomainError(code="FILE_INVALID", message="Page image payload is empty.")

        arr = np.frombuffer(page_image, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            raise ValidationDomainError(code="FILE_INVALID", message="Unable to decode page image.")

        height, width = img.shape[:2]
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 5))
        dilated = cv2.dilate(thresh, kernel, iterations=2)
        contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        regions: list[dict[str, Any]] = []
        min_area = max(100, int(width * height * 0.0005))
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if w * h < min_area:
                continue
            aspect = w / max(h, 1)
            region_type = "table_or_line" if aspect > 6 and h < 60 else "content_block"
            regions.append(
                {
                    "bbox": [int(x), int(y), int(x + w), int(y + h)],
                    "type": region_type,
                }
            )

        regions.sort(key=lambda r: (r["bbox"][1], r["bbox"][0]))
        return {
            "width": int(width),
            "height": int(height),
            "region_count": len(regions),
            "regions": regions,
            "engine": "opencv",
        }
