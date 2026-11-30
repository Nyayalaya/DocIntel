"""Port for replaceable LLM completion providers."""

from abc import ABC, abstractmethod
from typing import Any


class ILlmProvider(ABC):
    """Abstract contract for LLM providers."""

    @abstractmethod
    async def generate_structured(
        self,
        prompt: str,
        json_schema: dict[str, Any],
        model_override: str | None = None,
    ) -> dict[str, Any]: ...
