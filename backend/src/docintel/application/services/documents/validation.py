"""Upload file validation helpers (size, extension, content type, and magic bytes)."""

from __future__ import annotations

from pathlib import Path

from docintel.domain.exceptions import ValidationDomainError

ALLOWED_CONTENT_TYPES = frozenset({"application/pdf", "image/png", "image/jpeg"})


def validate_upload_file(
    *,
    filename: str,
    content_type: str,
    data: bytes,
    max_upload_mb: int,
) -> str:
    """Validate file size, extension, content type, and magic bytes."""
    if not data:
        raise ValidationDomainError(code="FILE_INVALID", message="Uploaded file is empty.")

    max_bytes = max_upload_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise ValidationDomainError(
            code="FILE_TOO_LARGE",
            message=f"File exceeds maximum allowed size of {max_upload_mb} MB.",
        )

    ext = Path(filename).suffix.lower()
    if content_type not in ALLOWED_CONTENT_TYPES:
        if ext == ".pdf":
            content_type = "application/pdf"
        elif ext == ".png":
            content_type = "image/png"
        elif ext in (".jpg", ".jpeg"):
            content_type = "image/jpeg"
        else:
            raise ValidationDomainError(
                code="FILE_TYPE_UNSUPPORTED",
                message="Only PDF, PNG, and JPEG files are supported.",
            )

    if content_type == "application/pdf" and not data.startswith(b"%PDF-"):
        raise ValidationDomainError(code="FILE_INVALID", message="Invalid PDF file signature.")
    if content_type == "image/png" and not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValidationDomainError(code="FILE_INVALID", message="Invalid PNG file signature.")
    if content_type == "image/jpeg" and not data.startswith(b"\xff\xd8\xff"):
        raise ValidationDomainError(code="FILE_INVALID", message="Invalid JPEG file signature.")

    return content_type
