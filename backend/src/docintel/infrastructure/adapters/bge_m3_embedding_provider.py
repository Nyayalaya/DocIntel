"""Portable BAAI/bge-m3 embedding provider (HF TEI / OpenAI-compatible / Ollama)."""

from __future__ import annotations

import httpx

from docintel.domain.exceptions import ProviderError
from docintel.domain.interfaces.embedding_provider import IEmbeddingProvider


class RemoteBgeM3EmbeddingProvider(IEmbeddingProvider):
    """Calls a remote BGE-M3 inference server (TEI, vLLM, or Ollama) over HTTP."""

    def __init__(
        self,
        *,
        base_url: str = "http://localhost:8080",
        api_key: str = "",
        model: str = "BAAI/bge-m3",
        dimensions: int = 1024,
        timeout_seconds: float = 60.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key.strip()
        self._model_name = model
        self._dimensions = dimensions
        self.timeout_seconds = timeout_seconds

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def dimensions(self) -> int:
        return self._dimensions

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        # Support OpenAI-compatible /v1/embeddings (vLLM/LiteLLM), HF TEI /embed, or Ollama /api/embed
        is_ollama = ":11434" in self.base_url or self.base_url.endswith("/api")
        if is_ollama:
            url = f"{self.base_url}/api/embed"
            payload: dict[str, object] = {"model": self._model_name, "input": texts}
        elif self.base_url.endswith("/v1"):
            url = f"{self.base_url}/embeddings"
            payload = {"model": self._model_name, "input": texts}
        else:
            url = f"{self.base_url}/embed"
            payload = {"inputs": texts, "truncate": True}

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                res = await client.post(url, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise ProviderError(
                code="EMBEDDING_PROVIDER_UNREACHABLE",
                message=f"BGE-M3 embedding endpoint unreachable at {self.base_url}.",
            ) from exc

        if res.status_code >= 400:
            raise ProviderError(
                code="EMBEDDING_PROVIDER_FAILED",
                message=f"BGE-M3 embedding endpoint returned HTTP {res.status_code}.",
            )

        data = res.json()
        if isinstance(data, list):
            return [[float(x) for x in vec] for vec in data]
        if isinstance(data, dict):
            if "embeddings" in data:
                return [[float(x) for x in vec] for vec in data["embeddings"]]
            if "data" in data and isinstance(data["data"], list):
                items = sorted(data["data"], key=lambda item: int(item.get("index", 0)))
                return [[float(x) for x in item["embedding"]] for item in items]

        raise ProviderError(
            code="EMBEDDING_RESPONSE_INVALID",
            message="Unrecognized response payload from BGE-M3 embedding service.",
        )
