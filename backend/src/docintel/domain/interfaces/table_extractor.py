"""Port for structured table extraction from PDFs or images."""

from abc import ABC, abstractmethod
from typing import Any


class ITableExtractor(ABC):
    """Abstract contract for table extraction engines."""

    @abstractmethod
    async def extract_tables(self, file_bytes: bytes, page_number: int) -> list[dict[str, Any]]: ...
