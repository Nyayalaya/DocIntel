"""Port for document layout analysis."""

from abc import ABC, abstractmethod
from typing import Any


class ILayoutProcessor(ABC):
    """Abstract contract for page layout analysis providers."""

    @abstractmethod
    async def analyze_layout(self, page_image: bytes) -> dict[str, Any]: ...
