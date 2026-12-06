"""Port for replaceable LLM completion providers."""

from abc import ABC, abstractmethod
from typing import Any


class ILlmProvider(ABC):
    """Abstract contract for LLM providers (structured extraction & RAG chat)."""

    @abstractmethod
    async def generate_structured(
        self,
        prompt: str,
        json_schema: dict[str, Any],
        model_override: str | None = None,
    ) -> dict[str, Any]: ...

    async def generate_chat(
        self,
        messages: list[dict[str, str]],
        *,
        model_override: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
    ) -> str:
        """Generate a natural-language response from chat messages (used by RAG/Copilot)."""
        raise NotImplementedError(f"{self.__class__.__name__} does not implement generate_chat.")
