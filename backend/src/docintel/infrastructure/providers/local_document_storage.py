"""Local filesystem implementation of IDocumentStorage."""

from pathlib import Path

from docintel.core.exceptions import NotFoundError, ValidationDomainError
from docintel.core.interfaces.document_storage import IDocumentStorage


class LocalDocumentStorage(IDocumentStorage):
    """Stores immutable documents in a configured local root directory."""

    def __init__(self, root_path: str | Path) -> None:
        self.root = Path(root_path).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve_safe_path(self, storage_key: str) -> Path:
        candidate = (self.root / storage_key.lstrip("/\\")).resolve()
        if not candidate.is_relative_to(self.root):
            raise ValidationDomainError(
                code="INVALID_STORAGE_KEY",
                message="Storage key resolves outside configured storage root.",
            )
        return candidate

    async def put_object(self, storage_key: str, data: bytes, content_type: str) -> str:
        target = self._resolve_safe_path(storage_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return storage_key

    async def get_object(self, storage_key: str) -> bytes:
        target = self._resolve_safe_path(storage_key)
        if not target.is_file():
            raise NotFoundError(code="DOCUMENT_NOT_FOUND", message="Stored object not found.")
        return target.read_bytes()

    async def delete_object(self, storage_key: str) -> None:
        target = self._resolve_safe_path(storage_key)
        if target.is_file():
            target.unlink()
