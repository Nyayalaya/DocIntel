"""Port for optional tenant-scoped vector storage and similarity search."""

from abc import ABC, abstractmethod
from typing import Any


class IVectorStore(ABC):
    """Abstract contract for tenant-isolated vector stores."""

    @abstractmethod
    async def upsert_chunks(self, tenant_id: str, chunks: list[dict[str, Any]]) -> None: ...

    @abstractmethod
    async def query_similar(
        self,
        tenant_id: str,
        query_vector: list[float],
        top_k: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]: ...
