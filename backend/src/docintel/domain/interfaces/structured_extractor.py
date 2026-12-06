"""Port for schema-driven structured field extraction."""

from abc import ABC, abstractmethod
from typing import Any


class IStructuredExtractor(ABC):
    """Abstract contract for schema-driven structured extraction."""

    @abstractmethod
    async def extract(
        self,
        normalized_content: dict[str, Any],
        schema_definition: dict[str, Any],
        instructions: str | None = None,
    ) -> dict[str, Any]: ...
