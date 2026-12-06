"""Tenant-isolated in-memory implementation of IVectorStore."""

import math
from typing import Any

from docintel.domain.interfaces.vector_store import IVectorStore


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


class InMemoryVectorStore(IVectorStore):
    """Tenant-scoped in-memory vector store for local development and tests."""

    def __init__(self) -> None:
        self._store: dict[str, list[dict[str, Any]]] = {}

    async def upsert_chunks(self, tenant_id: str, chunks: list[dict[str, Any]]) -> None:
        bucket = self._store.setdefault(tenant_id, [])
        bucket.extend(chunks)

    async def query_similar(
        self,
        tenant_id: str,
        query_vector: list[float],
        top_k: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        bucket = self._store.get(tenant_id, [])
        scored: list[tuple[float, dict[str, Any]]] = []
        for chunk in bucket:
            if filters and any(chunk.get("metadata", {}).get(k) != v for k, v in filters.items()):
                continue
            vec = chunk.get("embedding") or []
            scored.append((_cosine_similarity(query_vector, vec), chunk))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [{**item[1], "score": item[0]} for item in scored[:top_k]]
