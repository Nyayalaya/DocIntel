"""Facade re-exporting document application services for backward-compatible imports."""

from docintel.application.services.documents.ingest_service import process_and_ingest_document
from docintel.application.services.documents.lifecycle_service import (
    confirm_document_upload,
    delete_document,
    re_extract_document,
)
from docintel.application.services.documents.preview_service import preview_extract_document
from docintel.application.services.documents.validation import (
    ALLOWED_CONTENT_TYPES,
    validate_upload_file,
)

__all__ = [
    "ALLOWED_CONTENT_TYPES",
    "confirm_document_upload",
    "delete_document",
    "preview_extract_document",
    "process_and_ingest_document",
    "re_extract_document",
    "validate_upload_file",
]
