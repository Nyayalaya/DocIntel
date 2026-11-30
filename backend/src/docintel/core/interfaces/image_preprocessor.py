"""Port for image preprocessing (deskewing, denoising, contrast enhancement) before OCR."""

from abc import ABC, abstractmethod
from typing import Any


class IImagePreprocessor(ABC):
    """Abstract contract for degraded/scanned document image preprocessing."""

    @abstractmethod
    async def preprocess(self, image_bytes: bytes) -> tuple[bytes, dict[str, Any]]: ...
