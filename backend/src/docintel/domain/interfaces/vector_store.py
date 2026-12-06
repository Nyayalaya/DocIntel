"""Port for optional tenant-scoped vector storage and similarity search."""

from abc import ABC, abstractmethod
from typing import Any


class IVectorStore(ABC):
    """Abstract contract for tenant-isolated, portable vector stores."""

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

    async def delete_by_document(self, tenant_id: str, document_id: str) -> None:
        """Remove all indexed chunks for a document within a tenant."""
        return

    async def query_hybrid(
        self,
        tenant_id: str,
        query_text: str,
        query_vector: list[float],
        top_k: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Execute hybrid (vector + lexical) search; defaults to vector-only similarity."""
        return await self.query_similar(
            tenant_id=tenant_id,
            query_vector=query_vector,
            top_k=top_k,
            filters=filters,
        )
