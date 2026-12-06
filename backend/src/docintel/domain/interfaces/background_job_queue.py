"""Port for asynchronous job dispatching."""

from abc import ABC, abstractmethod
from typing import Any


class IBackgroundJobQueue(ABC):
    """Abstract contract for background job queue adapters."""

    @abstractmethod
    async def enqueue(self, job_type: str, payload: dict[str, Any]) -> str: ...
