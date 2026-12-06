"""Port for born-digital PDF text and page metadata extraction."""

from abc import ABC, abstractmethod
from typing import Any


class IPdfProcessor(ABC):
    """Abstract contract for PDF text/metadata extraction engines."""

    @abstractmethod
    async def extract_pages(self, file_bytes: bytes) -> list[dict[str, Any]]: ...
