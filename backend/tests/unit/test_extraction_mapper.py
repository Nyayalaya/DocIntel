"""Unit tests for generic schema-driven extraction mapper and OpenAPI routes."""

from docintel.infrastructure.providers.easy_ocr_processor import (
    _normalize_ocr_units,
    extract_tables_from_ocr_blocks,
)
from docintel.main import app
from docintel.modules.extraction.mapper import map_document_to_schema


def test_mapper_maps_header_fields_and_table_line_items() -> None:
    pages = [
        {
            "page_number": 1,
            "text": (
                "ACME TRADING CO.\n"
                "Invoice No. : INV-2026-001\n"
                "Date : 30-11-2026\n"
                "Grand Total 391.00\n"
            ),
            "tables": [
                {
                    "table_index": 0,
                    "rows": [
                        ["S.No", "Item Description", "Batch No.", "Qty", "Rate", "Amount"],
                        ["1", "ITEM ALPHA", "B001", "4", "54.91", "219.64"],
                        ["SALES RETURN", "", "", "", "", ""],
                        ["1", "ITEM BETA", "B002", "3", "19.22", "57.66"],
                    ],
                }
            ],
        }
    ]
    schema_def = {
        "headerFields": [
            {"attributeName": "invoiceNumber", "dataType": "string", "sourceLabel": "Invoice No."},
            {"attributeName": "invoiceDate", "dataType": "string", "sourceLabel": "Date"},
            {"attributeName": "totals.grandTotal", "dataType": "number", "sourceLabel": "Grand Total"},
        ],
        "lineItems": {
            "arrayAttributeName": "items",
            "sectionMarkers": [
                {
                    "marker": "SALES RETURN",
                    "attributeName": "transactionType",
                    "value": "SALES_RETURN",
                    "defaultValue": "SALE",
                }
            ],
            "columns": [
                {"attributeName": "lineNo", "sourceHeader": "S.No", "dataType": "integer"},
                {"attributeName": "itemName", "sourceHeader": "Item Description", "dataType": "string"},
                {"attributeName": "batchNumber", "sourceHeader": "Batch No.", "dataType": "string"},
                {"attributeName": "quantity", "sourceHeader": "Qty", "dataType": "integer"},
                {"attributeName": "rate", "sourceHeader": "Rate", "dataType": "number"},
                {"attributeName": "amount", "sourceHeader": "Amount", "dataType": "number"},
            ],
        },
    }

    result = map_document_to_schema(pages, schema_def)
    assert result["invoiceNumber"] == "INV-2026-001"
    assert result["invoiceDate"] == "30-11-2026"
    assert result["totals"]["grandTotal"] == 391.0
    assert len(result["items"]) == 2
    assert result["items"][0]["transactionType"] == "SALE"
    assert result["items"][0]["itemName"] == "ITEM ALPHA"
    assert result["items"][0]["quantity"] == 4
    assert result["items"][1]["transactionType"] == "SALES_RETURN"
    assert result["items"][1]["amount"] == 57.66


def test_mapper_handles_defaults_and_regex() -> None:
    pages = [{"page_number": 1, "text": "Ref# XY-9988\nActive: yes\nInvoice No\nA007767", "tables": []}]
    schema_def = {
        "headerFields": [
            {"attributeName": "refCode", "dataType": "string", "regex": r"Ref#\s*([A-Z0-9\-]+)"},
            {"attributeName": "isActive", "dataType": "boolean", "sourceLabel": "Active"},
            {"attributeName": "invoiceNumber", "dataType": "string", "sourceLabel": "Invoice No."},
            {"attributeName": "missingField", "dataType": "integer", "defaultValue": 0},
        ]
    }
    result = map_document_to_schema(pages, schema_def)
    assert result == {
        "refCode": "XY-9988",
        "isActive": True,
        "invoiceNumber": "A007767",
        "missingField": 0,
    }


def test_mapper_parses_ocr_sequential_line_items_when_tables_empty() -> None:
    ocr_text = (
        "Invoice No\nA007767\nDate\n30-11-2026\n"
        "S.No\nItem Description\nPacking\nBatch No\nEXP.\nQty\nRATE\nMRP\nDIS%\nAmount\n"
        "CEFTUM 500MG\n1*10\nGUTC26002\n12/27\n4\n54.91\n549.11\n0.00\n219.64\n"
        "SALES RETURN\n"
        "PODOPROX -200DT TAB\n1*10\nTCPOC6008\n7/28\n3\n19.22\n192.19\n0.00\n57.66\n"
        "Sub Total\n391.22\nGRAND TOTAL\n391.00\n"
    )
    schema_def = {
        "headerFields": [
            {"attributeName": "invoiceNumber", "dataType": "string", "sourceLabel": "Invoice No."},
            {"attributeName": "invoiceDate", "dataType": "string", "sourceLabel": "Date"},
            {"attributeName": "totals.grandTotal", "dataType": "number", "sourceLabel": "GRAND TOTAL"},
        ],
        "lineItems": {
            "arrayAttributeName": "items",
            "sectionMarkers": [
                {
                    "marker": "SALES RETURN",
                    "attributeName": "transactionType",
                    "value": "SALES_RETURN",
                    "defaultValue": "SALE",
                }
            ],
            "columns": [
                {"attributeName": "lineNo", "sourceHeader": "S.No", "dataType": "integer"},
                {"attributeName": "itemName", "sourceHeader": "Item Description", "dataType": "string"},
                {"attributeName": "packing", "sourceHeader": "Packing", "dataType": "string"},
                {"attributeName": "batchNumber", "sourceHeader": "Batch No.", "dataType": "string"},
                {"attributeName": "expiryDate", "sourceHeader": "EXP.", "dataType": "string"},
                {"attributeName": "quantity", "sourceHeader": "Qty", "dataType": "integer"},
                {"attributeName": "rate", "sourceHeader": "RATE", "dataType": "number"},
                {"attributeName": "mrp", "sourceHeader": "MRP", "dataType": "number"},
                {"attributeName": "discountPercent", "sourceHeader": "DIS%", "dataType": "number"},
                {"attributeName": "amount", "sourceHeader": "Amount", "dataType": "number"},
            ],
        },
    }
    result = map_document_to_schema([{"page_number": 1, "text": ocr_text, "tables": []}], schema_def)
    assert result["invoiceNumber"] == "A007767"
    assert result["totals"]["grandTotal"] == 391.0
    assert len(result["items"]) == 2
    assert result["items"][0]["lineNo"] == 1
    assert result["items"][0]["transactionType"] == "SALE"
    assert result["items"][0]["itemName"] == "CEFTUM 500MG"
    assert result["items"][0]["quantity"] == 4
    assert result["items"][0]["amount"] == 219.64
    assert result["items"][1]["lineNo"] == 1
    assert result["items"][1]["transactionType"] == "SALES_RETURN"
    assert result["items"][1]["itemName"] == "PODOPROX -200DT TAB"
    assert result["items"][1]["amount"] == 57.66


def test_mapper_reorders_columns_by_header_and_splits_merged_expiry() -> None:
    ocr_text = (
        "Invoice No\nA007767\nDate\n30-11-2026\n"
        "S.No\nItem Description\nPacking\nBatch No\nEXP.\nQty\nRATE\nMRP\nDIS%\nAmount\n"
        "CEFTUM 500MG\n1*10\nGUTC2600212/27\n4\n54.91\n549.11\n0.00\n219.64\n"
        "Sub Total\n219.64\n"
        "2. Bills not paid due date will attract 24% interest\n"
    )
    # Intentionally put packing and disc at the end of schema columns
    schema_def = {
        "headerFields": [
            {"attributeName": "invoiceDate", "dataType": "string", "sourceLabel": "Date"},
        ],
        "lineItems": {
            "arrayAttributeName": "items",
            "columns": [
                {"attributeName": "itemName", "sourceHeader": "Item Description", "dataType": "string"},
                {"attributeName": "batchNumber", "sourceHeader": "Batch No.", "dataType": "string"},
                {"attributeName": "expiryDate", "sourceHeader": "EXP.", "dataType": "string"},
                {"attributeName": "quantity", "sourceHeader": "Qty", "dataType": "integer"},
                {"attributeName": "rate", "sourceHeader": "RATE", "dataType": "number"},
                {"attributeName": "mrp", "sourceHeader": "MRP", "dataType": "number"},
                {"attributeName": "amount", "sourceHeader": "Amount", "dataType": "number"},
                {"attributeName": "disc", "sourceHeader": "DIS%", "dataType": "number"},
                {"attributeName": "packing", "sourceHeader": "Packing", "dataType": "string"},
            ],
        },
    }
    result = map_document_to_schema([{"page_number": 1, "text": ocr_text, "tables": []}], schema_def)
    assert result["invoiceDate"] == "30-11-2026"
    assert len(result["items"]) == 1
    item = result["items"][0]
    assert item["itemName"] == "CEFTUM 500MG"
    assert item["packing"] == "1*10"
    assert item["batchNumber"] == "GUTC26002"
    assert item["expiryDate"] == "12/27"
    assert item["quantity"] == 4
    assert item["rate"] == 54.91
    assert item["mrp"] == 549.11
    assert item["disc"] == 0.0
    assert item["amount"] == 219.64


def test_mapper_supports_single_column_ocr_items() -> None:
    ocr_text = (
        "Item Description\nPacking\nBatch No.\nAmount\n"
        "CEFTUM 500MG\n1*10\nGUTC26002\n54.91\n219.64\n"
        "CALPOL 650MG TAB\n1*15\nEC26264\n2.14\n8.54\n"
        "Sub Total\n"
    )
    schema_def = {
        "lineItems": {
            "arrayAttributeName": "items",
            "columns": [
                {"attributeName": "item_description", "sourceHeader": "Item Description", "dataType": "string"},
            ],
        }
    }
    result = map_document_to_schema([{"page_number": 1, "text": ocr_text, "tables": []}], schema_def)
    assert result["items"] == [
        {"item_description": "CEFTUM 500MG"},
        {"item_description": "CALPOL 650MG TAB"},
    ]


def test_mapper_partial_columns_no_phantom_null_rows() -> None:
    ocr_text = (
        "S.No\nItem Description\nPacking\nBatch No.\nEXP.\nQty\nRATE\nMRP\nDIS%\nAmount\n"
        "CEFTUM 500MG\n1*10\nGUTC2600212/27\n4\n54.91\n549.11\n0.00\n219.64\n"
        "2\nCALPOL 650MG TAB\n1*15\nEC26264\n7/28\n1\n2.14\n32.04\n0.00\n8.54\n"
        "5\nBETHADOXIN-12 SYP\n1*250ML\nD4503426\n11/27\n181,50\n181.0\n0.00\n181.50\n"
        "Sub Total\n"
    )
    schema_def = {
        "lineItems": {
            "arrayAttributeName": "items",
            "columns": [
                {"attributeName": "itemName", "sourceHeader": "Item Description", "dataType": "string"},
                {"attributeName": "rate", "sourceHeader": "RATE", "dataType": "number"},
                {"attributeName": "amount", "sourceHeader": "Amount", "dataType": "number"},
            ],
        }
    }
    result = map_document_to_schema([{"page_number": 1, "text": ocr_text, "tables": []}], schema_def)
    assert result["items"] == [
        {"itemName": "CEFTUM 500MG", "rate": 54.91, "amount": 219.64},
        {"itemName": "CALPOL 650MG TAB", "rate": 2.14, "amount": 8.54},
        {"itemName": "BETHADOXIN-12 SYP", "rate": 181.5, "amount": 181.5},
    ]


def test_ocr_blocks_reconstruct_2d_table_preserving_missing_cells() -> None:
    blocks = [
        {"bbox": [10, 100, 40, 120], "text": "S.No", "confidence": 0.99},
        {"bbox": [60, 100, 200, 120], "text": "Item Description", "confidence": 0.99},
        {"bbox": [300, 100, 350, 120], "text": "Qty", "confidence": 0.99},
        {"bbox": [370, 100, 420, 120], "text": "RATE", "confidence": 0.99},
        {"bbox": [440, 100, 490, 120], "text": "DIS%", "confidence": 0.99},
        {"bbox": [510, 100, 580, 120], "text": "Amount", "confidence": 0.99},
        # Row 1: Qty is missing, DIS% and Amount must stay in their columns
        {"bbox": [10, 140, 30, 160], "text": "1", "confidence": 0.95},
        {"bbox": [60, 140, 180, 160], "text": "ITEM ALPHA", "confidence": 0.95},
        {"bbox": [370, 140, 420, 160], "text": "54.91", "confidence": 0.95},
        {"bbox": [440, 140, 490, 160], "text": "0.00", "confidence": 0.95},
        {"bbox": [510, 140, 580, 160], "text": "219.64", "confidence": 0.95},
    ]
    tables = extract_tables_from_ocr_blocks(blocks)
    assert len(tables) == 1
    assert tables[0]["rows"][0] == ["S.No", "Item Description", "Qty", "RATE", "DIS%", "Amount"]
    assert tables[0]["rows"][1] == ["1", "ITEM ALPHA", "", "54.91", "0.00", "219.64"]


def test_table_mapper_recovers_missing_sno_qty_and_merged_expiry() -> None:
    pages = [
        {
            "page_number": 1,
            "text": "",
            "tables": [
                {
                    "table_index": 0,
                    "rows": [
                        ["S.No", "Item Description", "Batch No.", "EXP.", "Qty", "RATE", "Amount"],
                        ["", "CEFTUM 500MG", "GUTC2600212/27", "", "", "54.91", "219.64"],
                        ["2", "CALPOL 650MG", "EC26264", "7/28", "", "2.14", "8.54"],
                    ],
                }
            ],
        }
    ]
    schema_def = {
        "lineItems": {
            "arrayAttributeName": "items",
            "columns": [
                {"attributeName": "lineNo", "sourceHeader": "S.No", "dataType": "integer"},
                {"attributeName": "itemName", "sourceHeader": "Item Description", "dataType": "string"},
                {"attributeName": "batchNumber", "sourceHeader": "Batch No.", "dataType": "string"},
                {"attributeName": "expiryDate", "sourceHeader": "EXP.", "dataType": "string"},
                {"attributeName": "quantity", "sourceHeader": "Qty", "dataType": "integer"},
                {"attributeName": "rate", "sourceHeader": "RATE", "dataType": "number"},
                {"attributeName": "amount", "sourceHeader": "Amount", "dataType": "number"},
            ],
        }
    }
    result = map_document_to_schema(pages, schema_def)
    assert result["items"][0]["lineNo"] == 1
    assert result["items"][0]["batchNumber"] == "GUTC26002"
    assert result["items"][0]["expiryDate"] == "12/27"
    assert result["items"][0]["quantity"] == 4
    assert result["items"][1]["lineNo"] == 2
    assert result["items"][1]["quantity"] == 4


def test_swagger_exposes_extraction_and_export_routes() -> None:
    openapi = app.openapi()
    paths = openapi["paths"]
    assert "/api/v1/document-types" in paths
    assert "/api/v1/document-types/{type_id}/schemas" in paths
    assert "/api/v1/schemas/{schema_id}" in paths
    assert "/api/v1/documents/{document_id}/extraction/map" in paths
    assert "/api/v1/documents/{document_id}/extraction" in paths
    assert "/api/v1/documents/{document_id}/export" in paths
    assert "delete" in paths["/api/v1/documents/{document_id}"]
    assert "/api/v1/documents/{document_id}/re-extract" in paths


def test_ocr_unit_normalization_fixes_sml_without_breaking_words() -> None:
    assert _normalize_ocr_units("GEMSOFINE D3 NANO SHOT SML") == "GEMSOFINE D3 NANO SHOT 5ML"
    assert _normalize_ocr_units("TAB SMG / SMALL PACK") == "TAB 5MG / SMALL PACK"
    assert _normalize_ocr_units("DIAMICRON XR 6OMG TAB ]STabs") == "DIAMICRON XR 60MG TAB 15Tabs"
    assert _normalize_ocr_units("DIAMICRON XR 60MG TAB [STabs") == "DIAMICRON XR 60MG TAB 15Tabs"
    assert _normalize_ocr_units("ONDERO 5MG TAB ISTAB") == "ONDERO 5MG TAB 15TAB"


def test_table_mapper_recovers_missing_sr_dot_first_row() -> None:
    pages = [
        {
            "page_number": 1,
            "text": "",
            "tables": [
                {
                    "table_index": 0,
                    "rows": [
                        ["Sr.", "Description", "Rate", "Amount"],
                        ["", "GEMSOFINE D3 NANO SHOT 5ML", "81.66", "622.18"],
                        ["2", "DIAMICRON XR 60MG TAB", "288.24", "549.02"],
                    ],
                }
            ],
        }
    ]
    schema_def = {
        "lineItems": {
            "arrayAttributeName": "items",
            "columns": [
                {"attributeName": "srNo", "sourceHeader": "Sr.", "dataType": "integer"},
                {"attributeName": "description", "sourceHeader": "Description", "dataType": "string"},
                {"attributeName": "rate", "sourceHeader": "Rate", "dataType": "number"},
                {"attributeName": "amount", "sourceHeader": "Amount", "dataType": "number"},
            ],
        }
    }
    result = map_document_to_schema(pages, schema_def)
    assert result["items"][0]["srNo"] == 1
    assert result["items"][1]["srNo"] == 2


def test_mapper_extracts_next_line_after_dot_label_and_full_12_col_ocr_table() -> None:
    ocr_text = "\n".join(
        [
            "JAIN MEDICALS",
            "Invoice No.",
            "A41719",
            "Sr",
            "Description",
            "HSN",
            "Qty+FQty",
            "Batch",
            "ExpDt",
            "MRP",
            "Per Tab",
            "Disc %",
            "Rate",
            "GST%",
            "Amount",
            "GEMSOFINE D3 NANO SHOT 5ML",
            "3004",
            "8",
            "AAGOIAAB",
            "10/27",
            "81.66",
            "81.66",
            "0.00",
            "81.66",
            "5",
            "622.18",
            "2",
            "DIAMICRON XR 60MG TAB",
            "3004",
            "30",
            "ME462533",
            "08/28",
            "288.24",
            "19.22",
            "0.00",
            "288.24",
            "5",
            "549.02",
            "Tax Details",
        ]
    )
    schema_def = {
        "headerFields": [
            {"attributeName": "inv_no", "sourceLabel": "Invoice No", "dataType": "string"},
        ],
        "lineItems": {
            "arrayAttributeName": "items",
            "columns": [
                {"attributeName": "sr", "sourceHeader": "Sr", "dataType": "integer"},
                {"attributeName": "description", "sourceHeader": "Description", "dataType": "string"},
                {"attributeName": "hsn", "sourceHeader": "HSN", "dataType": "string"},
                {"attributeName": "qty", "sourceHeader": "Qty+FQty", "dataType": "integer"},
                {"attributeName": "batch", "sourceHeader": "Batch", "dataType": "string"},
                {"attributeName": "exp", "sourceHeader": "ExpDt", "dataType": "string"},
                {"attributeName": "mrp", "sourceHeader": "MRP", "dataType": "number"},
                {"attributeName": "perTab", "sourceHeader": "Per Tab", "dataType": "number"},
                {"attributeName": "disc", "sourceHeader": "Disc %", "dataType": "number"},
                {"attributeName": "rate", "sourceHeader": "Rate", "dataType": "number"},
                {"attributeName": "gst", "sourceHeader": "GST%", "dataType": "number"},
                {"attributeName": "amount", "sourceHeader": "Amount", "dataType": "number"},
            ],
        },
    }
    result = map_document_to_schema([{"page_number": 1, "text": ocr_text, "tables": []}], schema_def)
    assert result["inv_no"] == "A41719"
    assert len(result["items"]) == 2
    assert result["items"][0]["sr"] == 1
    assert result["items"][0]["qty"] == 8
    assert result["items"][0]["gst"] == 5.0
    assert result["items"][0]["amount"] == 622.18
    assert result["items"][1]["sr"] == 2
    assert result["items"][1]["amount"] == 549.02


def test_mapper_projects_correctly_when_gst_omitted_and_sr_reordered() -> None:
    ocr_text = "\n".join(
        [
            "Sr",
            "Description",
            "HSN",
            "Qty+FQty",
            "Batch",
            "ExpDt",
            "MRP",
            "Per Tab",
            "Disc %",
            "Rate",
            "GST%",
            "Amount",
            "GEMSOFINE D3 NANO SHOT 5ML",
            "3004",
            "8",
            "AAGOIAAB",
            "10/27",
            "81.66",
            "81.66",
            "0.00",
            "81.66",
            "5",
            "622.18",
            "2",
            "DIAMICRON XR 60MG TAB",
            "3004",
            "30",
            "ME462533",
            "08/28",
            "288.24",
            "19.22",
            "0.00",
            "288.24",
            "5",
            "549.02",
            "Tax Details",
        ]
    )
    # Schema omits GST% and places Sr No at the end
    schema_def = {
        "lineItems": {
            "arrayAttributeName": "items",
            "columns": [
                {"attributeName": "description", "sourceHeader": "Description", "dataType": "string"},
                {"attributeName": "hsn", "sourceHeader": "HSN", "dataType": "string"},
                {"attributeName": "qty", "sourceHeader": "Qty", "dataType": "string"},
                {"attributeName": "batch", "sourceHeader": "Batch", "dataType": "string"},
                {"attributeName": "exp", "sourceHeader": "ExpDt", "dataType": "string"},
                {"attributeName": "mrp", "sourceHeader": "MRP", "dataType": "number"},
                {"attributeName": "per_tab", "sourceHeader": "Per Tab", "dataType": "number"},
                {"attributeName": "discount", "sourceHeader": "Disc %", "dataType": "number"},
                {"attributeName": "rate", "sourceHeader": "Rate", "dataType": "number"},
                {"attributeName": "amount", "sourceHeader": "Amount", "dataType": "number"},
                {"attributeName": "sr", "sourceHeader": "Sr No", "dataType": "integer"},
            ],
        }
    }
    result = map_document_to_schema([{"page_number": 1, "text": ocr_text, "tables": []}], schema_def)
    assert len(result["items"]) == 2
    assert result["items"][0]["sr"] == 1
    assert result["items"][0]["description"] == "GEMSOFINE D3 NANO SHOT 5ML"
    assert result["items"][0]["amount"] == 622.18
    assert result["items"][1]["sr"] == 2
    assert result["items"][1]["description"] == "DIAMICRON XR 60MG TAB"
    assert result["items"][1]["mrp"] == 288.24
    assert result["items"][1]["amount"] == 549.02
