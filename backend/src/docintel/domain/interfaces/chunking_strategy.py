"""Port for structure-aware document chunking strategies."""

from abc import ABC, abstractmethod
from typing import Any


class IChunkingStrategy(ABC):
    """Abstract contract for splitting normalized document pages into RAG chunks."""

    @abstractmethod
    def chunk_pages(
        self,
        pages: list[dict[str, Any]],
        metadata: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]: ...
