"""Deterministic local hash embedding implementation of IEmbeddingProvider."""

import hashlib
import math

from docintel.domain.interfaces.embedding_provider import IEmbeddingProvider


class LocalHashEmbeddingProvider(IEmbeddingProvider):
    """Lightweight deterministic embedding generator for offline/dev testing."""

    def __init__(self, dimensions: int = 64) -> None:
        self._dimensions = dimensions

    @property
    def model_name(self) -> str:
        return "local-hash"

    @property
    def dimensions(self) -> int:
        return self._dimensions

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vec = [0.0] * self._dimensions
            for token in text.lower().split():
                digest = hashlib.sha256(token.encode("utf-8")).digest()
                idx = int.from_bytes(digest[:2], "big") % self._dimensions
                vec[idx] += 1.0
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            vectors.append([v / norm for v in vec])
        return vectors
