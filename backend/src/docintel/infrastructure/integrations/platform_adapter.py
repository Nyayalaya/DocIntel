"""Platform-agnostic outbound response formatting and connector registry."""

from __future__ import annotations

from typing import Any

from docintel.domain.interfaces.connector import IConnector


class PlatformResponseAdapter(IConnector):
    """Formats standardized DocIntel™ IDP results into a consuming-platform envelope."""

    def __init__(self, platform_code: str = "generic_rest") -> None:
        self._platform_code = platform_code.strip().lower() or "generic_rest"

    @property
    def system_code(self) -> str:
        return self._platform_code

    async def map_outbound_result(self, extraction_result: dict[str, Any]) -> dict[str, Any]:
        """Map internal processing output into a clean, platform-ready response envelope."""
        idp_data = extraction_result.get("idp_data") or {}
        return {
            "platform": self._platform_code,
            "document_id": str(extraction_result.get("document_id") or ""),
            "job_id": str(extraction_result.get("job_id") or ""),
            "external_document_id": extraction_result.get("external_document_id"),
            "status": extraction_result.get("status"),
            "job_status": extraction_result.get("job_status"),
            "page_count": extraction_result.get("page_count", 0),
            "duration_ms": extraction_result.get("duration_ms", 0),
            "structured_data": {
                "document_metadata": idp_data.get("document_metadata", {}),
                "entities": idp_data.get("entities", []),
                "line_items": idp_data.get("line_items", []),
                "financials": idp_data.get("financials", {}),
                "business_data": idp_data.get("business_data", {}),
                "custom_fields": idp_data.get("custom_fields", {}),
                "mapped_schema_data": extraction_result.get("mapped_data"),
            },
            "validation": idp_data.get(
                "validation",
                {
                    "is_valid": extraction_result.get("status") == "processed",
                    "warnings": extraction_result.get("ocr_warnings", []),
                    "errors": (
                        [extraction_result["error_message"]]
                        if extraction_result.get("error_message")
                        else []
                    ),
                },
            ),
            "audit": idp_data.get("audit", {}),
            "callback_delivery": extraction_result.get("callback_delivery"),
        }


SUPPORTED_PLATFORMS: tuple[dict[str, str], ...] = (
    {
        "code": "generic_rest",
        "name": "Generic REST / Webhook Platform",
        "description": "Standardized Enterprise IDP JSON envelope for any consuming system.",
    },
    {
        "code": "erp",
        "name": "ERP / Procurement / Financial Systems",
        "description": "Invoices, POs, GRNs, and financial statements with line-item and tax totals.",
    },
    {
        "code": "judiciary",
        "name": "Judiciary & Legal Case Systems",
        "description": "Multilingual petitions, court orders, and affidavits routed into business_data.",
    },
    {
        "code": "lims",
        "name": "Pharma / Healthcare / LIMS",
        "description": "Lab reports, batch/expiry certificates, and QA tolerances with strict numeric integrity.",
    },
    {
        "code": "mes",
        "name": "Manufacturing / Factory / Utilities",
        "description": "Shift logbooks, inspection sheets, and utility compliance reports.",
    },
)


def get_platform_connector(platform_code: str | None) -> IConnector:
    """Resolve an outbound platform connector by code."""
    return PlatformResponseAdapter(platform_code or "generic_rest")
