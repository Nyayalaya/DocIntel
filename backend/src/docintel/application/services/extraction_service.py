"""Facade re-exporting extraction schema registry and result services."""

from docintel.application.services.extraction.result_service import (
    get_document_extraction,
    map_and_save_document,
    map_document_with_schema,
    save_document_extraction,
    save_idp_extraction_result,
)
from docintel.application.services.extraction.schema_registry import (
    create_document_type,
    create_schema,
    ensure_enterprise_idp_schema,
    get_schema,
    list_document_types,
    list_schemas_for_type,
    update_schema,
)

__all__ = [
    "create_document_type",
    "create_schema",
    "ensure_enterprise_idp_schema",
    "get_document_extraction",
    "get_schema",
    "list_document_types",
    "list_schemas_for_type",
    "map_and_save_document",
    "map_document_with_schema",
    "save_document_extraction",
    "save_idp_extraction_result",
    "update_schema",
]
