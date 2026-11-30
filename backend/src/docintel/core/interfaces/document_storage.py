"""Port for storing and retrieving immutable original documents and derived artifacts."""

from abc import ABC, abstractmethod


class IDocumentStorage(ABC):
    """Abstract contract for object/file storage providers."""

    @abstractmethod
    async def put_object(self, storage_key: str, data: bytes, content_type: str) -> str: ...

    @abstractmethod
    async def get_object(self, storage_key: str) -> bytes: ...

    @abstractmethod
    async def delete_object(self, storage_key: str) -> None: ...
