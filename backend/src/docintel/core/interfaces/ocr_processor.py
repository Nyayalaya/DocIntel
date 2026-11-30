"""Port for replaceable OCR engines."""

from abc import ABC, abstractmethod
from typing import Any


class IOcrProcessor(ABC):
    """Abstract contract for OCR engines (e.g., PaddleOCR, cloud OCR)."""

    @abstractmethod
    async def recognize_page(
        self, image_bytes: bytes, language_hint: str | None = None
    ) -> dict[str, Any]: ...
