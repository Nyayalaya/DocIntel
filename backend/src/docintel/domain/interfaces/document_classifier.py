"""Port for classifying documents against a configured taxonomy."""

from abc import ABC, abstractmethod
from typing import Any


class IDocumentClassifier(ABC):
    """Abstract contract for document classification providers."""

    @abstractmethod
    async def classify(self, text_sample: str, candidate_types: list[str]) -> dict[str, Any]: ...
