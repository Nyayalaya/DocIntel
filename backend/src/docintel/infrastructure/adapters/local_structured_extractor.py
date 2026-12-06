"""Deterministic schema-driven implementation of IStructuredExtractor."""

import re
from typing import Any

from docintel.domain.interfaces.structured_extractor import IStructuredExtractor


class LocalStructuredExtractor(IStructuredExtractor):
    """Extracts schema fields from normalized text using key-label matching without an LLM."""

    async def extract(
        self,
        normalized_content: dict[str, Any],
        schema_definition: dict[str, Any],
        instructions: str | None = None,
    ) -> dict[str, Any]:
        combined_text = str(normalized_content.get("combined_text") or "")
        properties: dict[str, Any] = schema_definition.get("properties") or {}
        extracted: dict[str, Any] = {}

        for field_name in properties:
            label = field_name.replace("_", r"[\s_-]+")
            pattern = re.compile(rf"(?im)^\s*{label}\s*[:\-]\s*(.+?)\s*$")
            match = pattern.search(combined_text)
            extracted[field_name] = match.group(1).strip() if match else None

        return {
            "fields": extracted,
            "tables": normalized_content.get("tables", []),
            "engine": "local_structured_extractor",
        }
