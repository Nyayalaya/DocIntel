"""Port for optional vector embedding generation."""

from abc import ABC, abstractmethod


class IEmbeddingProvider(ABC):
    """Abstract contract for embedding providers (e.g., BGE-M3)."""

    @property
    def model_name(self) -> str:
        """Identifier of the embedding model (e.g., BAAI/bge-m3)."""
        return "unknown"

    @property
    def dimensions(self) -> int:
        """Vector dimensionality produced by this provider."""
        return 1024

    @abstractmethod
    async def embed_texts(self, texts: list[str]) -> list[list[float]]: ...
