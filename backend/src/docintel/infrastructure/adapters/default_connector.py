"""Default generic pass-through IConnector implementation."""

from typing import Any

from docintel.domain.interfaces.connector import IConnector


class DefaultConnector(IConnector):
    """Generic pass-through connector returning canonical extraction payloads."""

    def __init__(self, code: str = "generic") -> None:
        self._system_code = code

    @property
    def system_code(self) -> str:
        return self._system_code

    async def map_outbound_result(self, extraction_result: dict[str, Any]) -> dict[str, Any]:
        return extraction_result
