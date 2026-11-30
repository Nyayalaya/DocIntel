"""Port for external consuming-application connectors."""

from abc import ABC, abstractmethod
from typing import Any


class IConnector(ABC):
    """Abstract contract for external consuming-application connectors."""

    @property
    @abstractmethod
    def system_code(self) -> str: ...

    @abstractmethod
    async def map_outbound_result(self, extraction_result: dict[str, Any]) -> dict[str, Any]: ...
