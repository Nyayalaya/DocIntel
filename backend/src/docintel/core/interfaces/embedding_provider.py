"""Port for optional vector embedding generation."""

from abc import ABC, abstractmethod


class IEmbeddingProvider(ABC):
    """Abstract contract for embedding providers."""

    @abstractmethod
    async def embed_texts(self, texts: list[str]) -> list[list[float]]: ...
