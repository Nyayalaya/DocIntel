"""Portable Qdrant REST implementation of IVectorStore for large-scale vector workloads."""

from __future__ import annotations

import uuid
from typing import Any

import httpx

from docintel.domain.exceptions import ProviderError
from docintel.domain.interfaces.vector_store import IVectorStore


class QdrantVectorStore(IVectorStore):
    """Tenant-isolated Qdrant vector store adapter over HTTP REST API."""

    def __init__(
        self,
        *,
        url: str = "http://localhost:6333",
        api_key: str = "",
        collection: str = "docintel_chunks",
        timeout_seconds: float = 30.0,
    ) -> None:
        self.url = url.rstrip("/")
        self.api_key = api_key.strip()
        self.collection = collection
        self.timeout_seconds = timeout_seconds

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["api-key"] = self.api_key
        return headers

    async def upsert_chunks(self, tenant_id: str, chunks: list[dict[str, Any]]) -> None:
        if not chunks:
            return
        points = [
            {
                "id": str(chunk.get("id") or uuid.uuid4()),
                "vector": chunk["embedding"],
                "payload": {
                    "tenant_id": str(tenant_id),
                    "workspace_id": str(chunk["workspace_id"]) if chunk.get("workspace_id") else None,
                    "document_id": str(chunk["document_id"]),
                    "page_number": int(chunk.get("page_number", 1)),
                    "chunk_index": int(chunk.get("chunk_index", 0)),
                    "section_title": chunk.get("section_title"),
                    "chunk_type": chunk.get("chunk_type", "text"),
                    "content_text": chunk.get("content_text", ""),
                    "bbox_json": chunk.get("bbox_json"),
                    "metadata": chunk.get("metadata") or {},
                },
            }
            for chunk in chunks
        ]
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                res = await client.put(
                    f"{self.url}/collections/{self.collection}/points",
                    headers=self._headers(),
                    json={"points": points},
                )
        except httpx.HTTPError as exc:
            raise ProviderError(
                code="VECTOR_STORE_UNREACHABLE",
                message=f"Qdrant endpoint unreachable at {self.url}.",
            ) from exc
        if res.status_code >= 400:
            raise ProviderError(
                code="VECTOR_STORE_FAILED",
                message=f"Qdrant upsert failed with HTTP {res.status_code}.",
            )

    async def delete_by_document(self, tenant_id: str, document_id: str) -> None:
        body = {
            "filter": {
                "must": [
                    {"key": "tenant_id", "match": {"value": str(tenant_id)}},
                    {"key": "document_id", "match": {"value": str(document_id)}},
                ]
            }
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                res = await client.post(
                    f"{self.url}/collections/{self.collection}/points/delete",
                    headers=self._headers(),
                    json=body,
                )
        except httpx.HTTPError as exc:
            raise ProviderError(
                code="VECTOR_STORE_UNREACHABLE",
                message=f"Qdrant endpoint unreachable at {self.url}.",
            ) from exc
        if res.status_code >= 400:
            raise ProviderError(
                code="VECTOR_STORE_FAILED",
                message=f"Qdrant delete failed with HTTP {res.status_code}.",
            )

    async def query_similar(
        self,
        tenant_id: str,
        query_vector: list[float],
        top_k: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        must: list[dict[str, Any]] = [{"key": "tenant_id", "match": {"value": str(tenant_id)}}]
        if filters:
            for key in ("workspace_id", "document_id"):
                if filters.get(key):
                    must.append({"key": key, "match": {"value": str(filters[key])}})

        body = {
            "vector": query_vector,
            "limit": max(1, min(top_k, 50)),
            "with_payload": True,
            "filter": {"must": must},
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                res = await client.post(
                    f"{self.url}/collections/{self.collection}/points/search",
                    headers=self._headers(),
                    json=body,
                )
        except httpx.HTTPError as exc:
            raise ProviderError(
                code="VECTOR_STORE_UNREACHABLE",
                message=f"Qdrant endpoint unreachable at {self.url}.",
            ) from exc
        if res.status_code >= 400:
            raise ProviderError(
                code="VECTOR_STORE_FAILED",
                message=f"Qdrant search failed with HTTP {res.status_code}.",
            )

        hits = res.json().get("result") or []
        results: list[dict[str, Any]] = []
        for hit in hits:
            payload = hit.get("payload") or {}
            results.append(
                {
                    "id": str(hit.get("id")),
                    "document_id": payload.get("document_id"),
                    "workspace_id": payload.get("workspace_id"),
                    "page_number": payload.get("page_number"),
                    "chunk_index": payload.get("chunk_index"),
                    "section_title": payload.get("section_title"),
                    "chunk_type": payload.get("chunk_type", "text"),
                    "content_text": payload.get("content_text", ""),
                    "bbox_json": payload.get("bbox_json"),
                    "metadata": payload.get("metadata") or {},
                    "score": float(hit.get("score") or 0.0),
                }
            )
        return results
