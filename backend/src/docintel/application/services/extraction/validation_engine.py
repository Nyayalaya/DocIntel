"""Deterministic validation rule engine for structured extraction results."""

from __future__ import annotations

import re
from typing import Any


def _get_nested(data: dict[str, Any], path: str) -> Any:
    cursor: Any = data
    for part in path.split("."):
        if not isinstance(cursor, dict):
            return None
        cursor = cursor.get(part)
    return cursor


def validate_extraction_result(
    result_json: dict[str, Any],
    schema_definition: dict[str, Any] | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    """Evaluate deterministic rules on extracted JSON and return (status, issues)."""
    issues: list[dict[str, Any]] = []
    schema_def = schema_definition or {}

    # 1. Schema-defined field rules (required, regex, min_value, max_value)
    fields = schema_def.get("fields") or schema_def.get("attributes") or []
    if isinstance(fields, list):
        for field in fields:
            if not isinstance(field, dict):
                continue
            path = str(field.get("path") or field.get("name") or "").strip()
            if not path:
                continue
            val = _get_nested(result_json, path)
            is_empty = val is None or (isinstance(val, str) and not val.strip())

            if field.get("required") and is_empty:
                issues.append(
                    {
                        "field_path": path,
                        "code": "REQUIRED_FIELD_MISSING",
                        "severity": "error",
                        "message": f"Required field '{path}' is missing or empty.",
                    }
                )
                continue

            if is_empty:
                continue

            pattern = field.get("regex") or field.get("pattern")
            if pattern and isinstance(val, str):
                try:
                    if not re.search(str(pattern), val):
                        issues.append(
                            {
                                "field_path": path,
                                "code": "REGEX_MISMATCH",
                                "severity": "warning",
                                "message": f"Field '{path}' value does not match expected pattern.",
                            }
                        )
                except re.error:
                    pass

            if isinstance(val, (int, float)):
                if field.get("min_value") is not None and val < float(field["min_value"]):
                    issues.append(
                        {
                            "field_path": path,
                            "code": "VALUE_BELOW_MIN",
                            "severity": "error",
                            "message": f"Field '{path}' ({val}) is below minimum {field['min_value']}.",
                        }
                    )
                if field.get("max_value") is not None and val > float(field["max_value"]):
                    issues.append(
                        {
                            "field_path": path,
                            "code": "VALUE_ABOVE_MAX",
                            "severity": "error",
                            "message": f"Field '{path}' ({val}) exceeds maximum {field['max_value']}.",
                        }
                    )

    # 2. Cross-field financial consistency check (when IDP line_items + grand_total exist)
    financials = result_json.get("financials")
    line_items = result_json.get("line_items")
    if isinstance(financials, dict) and isinstance(line_items, list) and line_items:
        grand_total = financials.get("grand_total") or financials.get("total_amount")
        item_amounts = [
            float(item["amount"])
            for item in line_items
            if isinstance(item, dict) and isinstance(item.get("amount"), (int, float))
        ]
        if isinstance(grand_total, (int, float)) and item_amounts:
            subtotal = sum(item_amounts)
            if subtotal > float(grand_total) * 1.05 and float(grand_total) > 0:
                issues.append(
                    {
                        "field_path": "financials.grand_total",
                        "code": "LINE_ITEM_SUM_EXCEEDS_TOTAL",
                        "severity": "warning",
                        "message": (
                            f"Sum of line item amounts ({subtotal:.2f}) exceeds grand total ({grand_total})."
                        ),
                    }
                )

    has_error = any(i["severity"] == "error" for i in issues)
    has_warning = any(i["severity"] == "warning" for i in issues)
    if has_error:
        status = "invalid"
    elif has_warning:
        status = "warning"
    else:
        status = "valid"
    return status, issues
