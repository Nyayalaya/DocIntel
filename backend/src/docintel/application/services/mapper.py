"""Generic, industry-independent rule-based mapper from extracted text/tables to custom JSON."""

from __future__ import annotations

import re
from typing import Any


def _coerce_value(raw: Any, data_type: str) -> Any:
    """Convert raw extracted value to the configured JSON target type."""
    if raw is None:
        return None
    if isinstance(raw, (int, float, bool)) and data_type == "string":
        return str(raw)

    text = str(raw).strip()
    if text == "":
        return None

    if data_type == "number":
        if re.fullmatch(r"-?\d+,\d{1,2}", text):
            cleaned = text.replace(",", ".")
        else:
            cleaned = text.replace(",", "")
        try:
            return float(cleaned)
        except ValueError:
            return None
    if data_type == "integer":
        cleaned = text.replace(",", "")
        try:
            return int(float(cleaned))
        except ValueError:
            return None
    if data_type == "boolean":
        lowered = text.lower()
        if lowered in {"true", "yes", "1", "y"}:
            return True
        if lowered in {"false", "no", "0", "n"}:
            return False
        return None
    return text


def _set_nested(target: dict[str, Any], dotted_path: str, value: Any) -> None:
    """Set a value inside a nested dictionary using dot-separated attribute names."""
    parts = [p.strip() for p in dotted_path.split(".") if p.strip()]
    if not parts:
        return
    cursor = target
    for part in parts[:-1]:
        existing = cursor.get(part)
        if not isinstance(existing, dict):
            existing = {}
            cursor[part] = existing
        cursor = existing
    cursor[parts[-1]] = value


def _extract_by_label(text: str, label: str) -> str | None:
    """Extract value following a label on the same line or the next line."""
    if not label:
        return None
    # Make dots optional so OCR text like 'Invoice No' matches 'Invoice No.'
    tokens = [re.escape(part) for part in label.strip().split(".") if part]
    if not tokens:
        return None
    label_pattern = r"\.?\s*".join(tokens)

    # 1. Prefer a line starting with the label (same-line value or next-line value)
    line_start_same = re.compile(rf"(?im)^[ \t]*{label_pattern}[ \t]*[\.:\- \t]*([^\r\n]+)")
    match = line_start_same.search(text)
    if match:
        val = match.group(1).strip()
        if val and val.strip(".:- \t"):
            return val

    line_start_next = re.compile(
        rf"(?im)^[ \t]*{label_pattern}[ \t]*[\.:\- \t]*\r?\n[ \t]*([^\r\n]+)"
    )
    next_match = line_start_next.search(text)
    if next_match:
        return next_match.group(1).strip()

    # 2. Fallback: label anywhere on a line with a same-line value
    inline_pattern = re.compile(rf"(?im)\b{label_pattern}[ \t]*[\.:\- \t]*([^\r\n]+)")
    inline_match = inline_pattern.search(text)
    if inline_match:
        val = inline_match.group(1).strip()
        if val and val.strip(".:- \t"):
            return val
    return None


def _extract_by_regex(text: str, regex_pattern: str) -> str | None:
    """Extract first capturing group (or full match) for a regex pattern."""
    if not regex_pattern:
        return None
    try:
        compiled = re.compile(regex_pattern, re.IGNORECASE | re.MULTILINE)
    except re.error:
        return None
    match = compiled.search(text)
    if not match:
        return None
    if match.groups():
        return (match.group(1) or "").strip()
    return match.group(0).strip()


def _enrich_mapped_row(
    item: dict[str, Any],
    columns: list[dict[str, Any]],
    section_row_seq: int,
) -> dict[str, Any]:
    """Apply deterministic fallbacks: auto row numbering, merged expiry split, and Qty = Amount/Rate."""
    row_idx_headers = {"sr", "sno", "slno", "srno", "lineno"}
    qty_headers = {"qty", "quantity"}
    batch_attr: str | None = None
    exp_attr: str | None = None
    rate_val: float | None = None
    amount_val: float | None = None
    qty_attr: str | None = None

    for col in columns:
        attr = col.get("attributeName", "")
        if not attr:
            continue
        h_norm = _norm_header(str(col.get("sourceHeader") or ""))
        if h_norm in row_idx_headers and col.get("dataType") == "integer" and item.get(attr) is None:
            item[attr] = section_row_seq
        if "batch" in h_norm:
            batch_attr = attr
        if h_norm in {"exp", "expiry", "expirydate"}:
            exp_attr = attr
        if h_norm in qty_headers and col.get("dataType") == "integer":
            qty_attr = attr
        if h_norm == "rate" and isinstance(item.get(attr), (int, float)):
            rate_val = float(item[attr])
        if h_norm in {"amount", "amt"} and isinstance(item.get(attr), (int, float)):
            amount_val = float(item[attr])

    # Split merged Batch + MM/YY (e.g. GUTC2600212/27 -> GUTC26002 + 12/27) if expiry is empty
    if batch_attr and exp_attr and item.get(batch_attr) and not item.get(exp_attr):
        m = re.fullmatch(r"([A-Za-z][A-Za-z0-9\-]{3,}?)(\d{1,2}/\d{2})", str(item[batch_attr]).strip())
        if m:
            item[batch_attr] = m.group(1)
            item[exp_attr] = m.group(2)

    # Derive missing integer Qty from Amount / Rate when within 2% rounding tolerance
    if qty_attr and item.get(qty_attr) is None and rate_val and rate_val > 0 and amount_val and amount_val > 0:
        est = round(amount_val / rate_val)
        if est >= 1 and abs(amount_val - (rate_val * est)) <= max(0.05, amount_val * 0.02):
            item[qty_attr] = int(est)

    return item


def _map_table_line_items(
    pages: list[dict[str, Any]],
    line_items_cfg: dict[str, Any],
) -> list[dict[str, Any]]:
    """Map extracted table rows (or regex-matched text lines) to custom JSON objects."""
    columns: list[dict[str, Any]] = line_items_cfg.get("columns") or []
    section_markers: list[dict[str, Any]] = line_items_cfg.get("sectionMarkers") or []
    row_regex_str: str | None = line_items_cfg.get("rowRegex")
    mapped_rows: list[dict[str, Any]] = []

    active_markers: dict[str, Any] = {}
    for marker in section_markers:
        attr = marker.get("attributeName")
        if attr and "defaultValue" in marker:
            active_markers[attr] = marker["defaultValue"]

    # 1. Try structured tables first
    for page in pages:
        for table in page.get("tables") or []:
            rows: list[list[str]] = table.get("rows") or []
            if not rows:
                continue

            header_row = [str(cell or "").strip().lower() for cell in rows[0]]
            col_indices: dict[str, int] = {}
            for col in columns:
                attr = col.get("attributeName", "")
                if not attr:
                    continue
                if col.get("columnIndex") is not None:
                    col_indices[attr] = int(col["columnIndex"])
                    continue
                src_header = str(col.get("sourceHeader") or "").strip().lower()
                src_norm = _norm_header(src_header)
                if src_header:
                    for idx, h in enumerate(header_row):
                        h_norm = _norm_header(h)
                        if (
                            src_header == h
                            or (src_norm and src_norm == h_norm)
                            or (len(src_norm) >= 3 and src_norm in h_norm)
                        ):
                            col_indices[attr] = idx
                            break

            start_idx = 1 if col_indices else 0
            section_seq = 0
            for raw_row in rows[start_idx:]:
                row_text = " ".join(str(c or "") for c in raw_row).strip()
                if not row_text:
                    continue

                marker_matched = False
                for marker in section_markers:
                    token = str(marker.get("marker") or "").strip()
                    if token and token.lower() in row_text.lower():
                        attr = marker.get("attributeName")
                        if attr:
                            active_markers[attr] = marker.get("value", token)
                        if len([c for c in raw_row if str(c or "").strip()]) <= 2:
                            marker_matched = True
                            section_seq = 0
                if marker_matched:
                    continue

                item: dict[str, Any] = dict(active_markers)
                has_value = False
                for col in columns:
                    attr = col.get("attributeName", "")
                    if not attr:
                        continue
                    idx = col_indices.get(attr)
                    raw_val = raw_row[idx] if idx is not None and idx < len(raw_row) else None
                    coerced = _coerce_value(raw_val, col.get("dataType", "string"))
                    if coerced is not None:
                        has_value = True
                    item[attr] = coerced if coerced is not None else col.get("defaultValue")
                if has_value:
                    section_seq += 1
                    mapped_rows.append(_enrich_mapped_row(item, columns, section_seq))

    # 2. Fallback to line-by-line regex if no table rows were mapped and rowRegex is configured
    if not mapped_rows and row_regex_str:
        try:
            row_re = re.compile(row_regex_str, re.IGNORECASE)
        except re.error:
            return mapped_rows

        for page in pages:
            text = str(page.get("text") or "")
            for line in text.splitlines():
                stripped = line.strip()
                if not stripped:
                    continue
                for marker in section_markers:
                    token = str(marker.get("marker") or "").strip()
                    if token and token.lower() in stripped.lower():
                        attr = marker.get("attributeName")
                        if attr:
                            active_markers[attr] = marker.get("value", token)

                match = row_re.search(stripped)
                if not match:
                    continue
                groups = match.groupdict()
                item = dict(active_markers)
                for col in columns:
                    attr = col.get("attributeName", "")
                    if not attr:
                        continue
                    raw_val = groups.get(attr)
                    coerced = _coerce_value(raw_val, col.get("dataType", "string"))
                    item[attr] = coerced if coerced is not None else col.get("defaultValue")
                mapped_rows.append(item)

    # 3. Fallback to generic sequential OCR line-item block parsing when tables is empty
    if not mapped_rows and not row_regex_str:
        mapped_rows = _map_ocr_text_line_items(pages, columns, section_markers, active_markers)

    return mapped_rows


_FOOTER_STOP_MARKERS = (
    "sub total",
    "subtotal",
    "grand total",
    "tax details",
    "terms & conditions",
    "authorised",
    "authorized",
    "scan & book",
)


def _norm_header(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def _is_decimal_token(token: str) -> bool:
    return bool(re.fullmatch(r"-?\d[\d,]*[.,]\d{1,4}", token.strip()))


def _is_int_token(token: str) -> bool:
    return bool(re.fullmatch(r"\d{1,6}", token.strip()))


def _align_ocr_row_to_columns(
    tokens: list[str],
    columns: list[dict[str, Any]],
    active_markers: dict[str, Any],
) -> dict[str, Any]:
    """Align a list of OCR cell tokens to configured columns (strings left, numerics right)."""
    item: dict[str, Any] = dict(active_markers)
    cleaned = [t for t in tokens if t not in {'"', "'", "|", "-", ":"}]
    if not cleaned:
        return {}

    # Separate numeric columns (right-aligned in standard tables) vs leading columns
    numeric_indices = [
        i for i, col in enumerate(columns) if col.get("dataType") in {"number", "integer"}
    ]
    # If first column is an integer row index (e.g. lineNo/S.No) and first token is a small int
    first_is_row_idx = (
        len(columns) > 1
        and columns[0].get("dataType") == "integer"
        and _is_int_token(cleaned[0])
        and int(cleaned[0]) < 1000
    )

    col_values: dict[int, Any] = {}
    first_col_is_row_idx_def = (
        len(columns) > 1
        and columns[0].get("dataType") == "integer"
        and _norm_header(str(columns[0].get("sourceHeader") or ""))
        in {"sr", "sno", "slno", "srno", "lineno"}
    )
    first_is_row_idx = (
        len(columns) > 1
        and columns[0].get("dataType") == "integer"
        and _is_int_token(cleaned[0])
        and int(cleaned[0]) < 1000
    )

    if len(cleaned) == len(columns):
        for i, col in enumerate(columns):
            col_values[i] = _coerce_value(cleaned[i], col.get("dataType", "string"))
    elif first_col_is_row_idx_def and not first_is_row_idx and len(cleaned) == len(columns) - 1:
        for i, tok in enumerate(cleaned):
            col_values[i + 1] = _coerce_value(tok, columns[i + 1].get("dataType", "string"))
    else:
        cursor_left = 0
        cursor_right = len(cleaned) - 1

        if first_is_row_idx:
            col_values[0] = int(cleaned[0])
            cursor_left = 1

        last_string_idx = max(
            (i for i, c in enumerate(columns) if c.get("dataType", "string") not in {"number", "integer"}),
            default=-1,
        )
        # Assign trailing numeric columns from right to left (only columns after the last string column)
        right_numeric_cols = [
            i for i in numeric_indices if i > last_string_idx and not (first_is_row_idx and i == 0)
        ]
        for col_idx in reversed(right_numeric_cols):
            if cursor_right < cursor_left:
                break
            tok = cleaned[cursor_right]
            dtype = columns[col_idx].get("dataType", "string")
            if dtype == "number" and _is_decimal_token(tok):
                col_values[col_idx] = _coerce_value(tok, "number")
                cursor_right -= 1
            elif dtype == "integer" and _is_int_token(tok):
                col_values[col_idx] = _coerce_value(tok, "integer")
                cursor_right -= 1

        # Assign remaining tokens left-to-right to remaining unmapped columns
        remaining_tokens = cleaned[cursor_left : cursor_right + 1]
        remaining_cols = [i for i in range(len(columns)) if i not in col_values and not (first_col_is_row_idx_def and i == 0)]
        if len(remaining_tokens) < len(remaining_cols):
            expanded: list[str] = []
            for tok in remaining_tokens:
                m = re.fullmatch(r"([A-Za-z][A-Za-z0-9\-]{3,}?)(\d{1,2}/\d{2})", tok)
                if m and len(remaining_tokens) + (len(expanded) - len(remaining_tokens)) < len(remaining_cols):
                    expanded.extend([m.group(1), m.group(2)])
                else:
                    expanded.append(tok)
            remaining_tokens = expanded

        for tok, col_idx in zip(remaining_tokens, remaining_cols):
            dtype = columns[col_idx].get("dataType", "string")
            col_values[col_idx] = _coerce_value(tok, dtype)

    for i, col in enumerate(columns):
        attr = col.get("attributeName", "")
        if attr:
            val = col_values.get(i)
            item[attr] = val if val is not None else col.get("defaultValue")
    return item


_COMMON_HEADER_TOKENS = frozenset(
    {
        "sr",
        "sno",
        "slno",
        "srno",
        "lineno",
        "itemdescription",
        "description",
        "particulars",
        "hsn",
        "hsncode",
        "packing",
        "pack",
        "batchno",
        "batch",
        "exp",
        "expdt",
        "expiry",
        "expirydate",
        "qty",
        "quantity",
        "qtyfqty",
        "pertab",
        "rate",
        "mrp",
        "dis",
        "disc",
        "discount",
        "gst",
        "tax",
        "amount",
        "amt",
        "total",
    }
)

_HEADER_ALIAS_GROUPS: tuple[frozenset[str], ...] = (
    frozenset({"sr", "sno", "slno", "srno", "lineno"}),
    frozenset({"qty", "quantity", "qtyfqty", "qtyfree"}),
    frozenset({"dis", "disc", "discount"}),
    frozenset({"exp", "expdt", "expiry", "expirydate"}),
    frozenset({"gst", "gstpct"}),
    frozenset({"hsn", "hsncode"}),
)

_DOC_NUMBER_HEADERS = frozenset(
    {"pertab", "rate", "mrp", "dis", "disc", "discount", "gst", "gstpct", "amount", "amt", "total"}
)
_DOC_INT_HEADERS = frozenset({"sr", "sno", "slno", "srno", "lineno", "qty", "quantity", "qtyfqty"})


def _headers_match(doc_norm: str, schema_norm: str) -> bool:
    if not doc_norm or not schema_norm:
        return False
    if doc_norm == schema_norm:
        return True
    for group in _HEADER_ALIAS_GROUPS:
        if doc_norm in group and schema_norm in group:
            return True
    if len(schema_norm) >= 3 and (schema_norm in doc_norm or doc_norm in schema_norm):
        return True
    return False


def _map_ocr_text_line_items(
    pages: list[dict[str, Any]],
    columns: list[dict[str, Any]],
    section_markers: list[dict[str, Any]],
    active_markers: dict[str, Any],
) -> list[dict[str, Any]]:
    """Parse sequential OCR lines after detected table headers into structured items."""
    all_lines = [
        line.strip()
        for page in pages
        for line in str(page.get("text") or "").splitlines()
        if line.strip()
    ]
    if not all_lines or not columns:
        return []

    expected_headers = [
        (i, _norm_header(str(c.get("sourceHeader") or "")))
        for i, c in enumerate(columns)
        if c.get("sourceHeader")
    ]
    expected_headers = [(i, h) for i, h in expected_headers if h]
    if not expected_headers:
        return []

    matched_header_indices: list[int] = []
    col_header_pos: dict[int, int] = {}
    for idx, line in enumerate(all_lines):
        norm = _norm_header(line)
        if not norm:
            continue
        matched_col = next(
            (col_i for col_i, h in expected_headers if _headers_match(norm, h)),
            None,
        )
        if matched_col is not None:
            matched_header_indices.append(idx)
            col_header_pos.setdefault(matched_col, idx)
            if len(col_header_pos) >= len(expected_headers):
                break
        elif matched_header_indices and idx - matched_header_indices[-1] > 4:
            break

    min_required = 1 if len(expected_headers) == 1 else 2
    if len(matched_header_indices) < min_required:
        return []

    # Order columns by their actual position in the document's header block
    ordered_columns = sorted(
        enumerate(columns),
        key=lambda pair: (col_header_pos.get(pair[0], 10**9), pair[0]),
    )
    aligned_columns = [col for _, col in ordered_columns]

    first_hdr_idx = matched_header_indices[0]
    while first_hdr_idx > 0 and _norm_header(all_lines[first_hdr_idx - 1]) in _COMMON_HEADER_TOKENS:
        first_hdr_idx -= 1

    start_idx = matched_header_indices[-1] + 1
    # Collect any remaining header lines immediately following the matched header(s)
    full_header_lines: list[str] = list(all_lines[first_hdr_idx:start_idx])
    while start_idx < len(all_lines) and _norm_header(all_lines[start_idx]) in _COMMON_HEADER_TOKENS:
        full_header_lines.append(all_lines[start_idx])
        start_idx += 1

    # Build full document column specs when the document has extra unmapped columns
    # (e.g. user omitted GST% or Per Tab) so tokens never shift into wrong attributes.
    doc_columns: list[dict[str, Any]] = []
    doc_to_schema_col: list[dict[str, Any] | None] = []
    used_schema_indices: set[int] = set()
    for hdr_text in full_header_lines:
        h_norm = _norm_header(hdr_text)
        matched_schema_idx = next(
            (
                i
                for i, col in enumerate(columns)
                if i not in used_schema_indices
                and _headers_match(h_norm, _norm_header(str(col.get("sourceHeader") or "")))
            ),
            None,
        )
        if matched_schema_idx is not None:
            used_schema_indices.add(matched_schema_idx)
            scol = columns[matched_schema_idx]
            doc_columns.append(
                {
                    "attributeName": f"__doc_{len(doc_columns)}",
                    "sourceHeader": hdr_text,
                    "dataType": scol.get("dataType", "string"),
                }
            )
            doc_to_schema_col.append(scol)
        else:
            inferred_type = (
                "integer"
                if h_norm in _DOC_INT_HEADERS
                else "number"
                if h_norm in _DOC_NUMBER_HEADERS
                else "string"
            )
            doc_columns.append(
                {
                    "attributeName": f"__doc_{len(doc_columns)}",
                    "sourceHeader": hdr_text,
                    "dataType": inferred_type,
                }
            )
            doc_to_schema_col.append(None)

    use_doc_projection = (
        len(full_header_lines) > len(aligned_columns)
        and len(used_schema_indices) >= min_required
    )

    # Detect full decimal header positions (e.g. RATE, MRP, DIS%, Amount) so partial schemas
    # still pick the right decimal index from each physical row's trailing decimal block.
    decimal_header_norms = {"rate", "mrp", "dis", "disc", "discount", "amount", "amt", "total"}
    detected_decimal_headers = [
        _norm_header(h) for h in full_header_lines if _norm_header(h) in decimal_header_norms
    ]

    results: list[dict[str, Any]] = []
    current_tokens: list[str] = []
    in_trailing_decimals = False
    section_row_seq = 0
    row_index_col = next(
        (
            col.get("attributeName", "")
            for col in columns
            if col.get("dataType") == "integer"
            and _norm_header(str(col.get("sourceHeader") or ""))
            in {"sr", "sno", "slno", "srno", "lineno"}
        ),
        None,
    )
    row_index_attr = row_index_col or (
        aligned_columns[0].get("attributeName", "")
        if aligned_columns
        and aligned_columns[0].get("dataType") == "integer"
        and _norm_header(str(aligned_columns[0].get("sourceHeader") or ""))
        in {"sr", "sno", "slno", "srno", "lineno"}
        else None
    )

    def _flush_row(tokens: list[str]) -> None:
        nonlocal section_row_seq
        if not tokens:
            return
        if use_doc_projection:
            doc_mapped = _align_ocr_row_to_columns(tokens, doc_columns, active_markers)
            if not doc_mapped:
                return
            projected: dict[str, Any] = dict(active_markers)
            for doc_idx, scol in enumerate(doc_to_schema_col):
                if scol is None:
                    continue
                attr = scol.get("attributeName", "")
                if attr:
                    val = doc_mapped.get(f"__doc_{doc_idx}")
                    projected[attr] = val if val is not None else scol.get("defaultValue")
            for i, scol in enumerate(columns):
                if i not in used_schema_indices:
                    attr = scol.get("attributeName", "")
                    if attr and attr not in projected:
                        projected[attr] = scol.get("defaultValue")
            section_row_seq += 1
            if row_index_attr and projected.get(row_index_attr) is None:
                projected[row_index_attr] = section_row_seq
            results.append(projected)
            return
        # If user mapped a subset of decimal columns and we know all detected decimal headers,
        # map each configured number column to its exact offset in the trailing decimal block.
        trailing_decimals = []
        idx_rev = len(tokens) - 1
        while idx_rev >= 0 and _is_decimal_token(tokens[idx_rev]):
            trailing_decimals.append(tokens[idx_rev])
            idx_rev -= 1
        trailing_decimals.reverse()

        if (
            detected_decimal_headers
            and len(trailing_decimals) == len(detected_decimal_headers)
            and any(c.get("dataType") == "number" for c in aligned_columns)
            and sum(1 for c in aligned_columns if c.get("dataType") == "number")
            < len(detected_decimal_headers)
        ):
            non_decimal_tokens = tokens[: idx_rev + 1]
            # Strip leading S.No integer if user didn't map an integer first column
            if (
                non_decimal_tokens
                and _is_int_token(non_decimal_tokens[0])
                and int(non_decimal_tokens[0]) < 1000
                and aligned_columns[0].get("dataType") != "integer"
            ):
                non_decimal_tokens = non_decimal_tokens[1:]
            non_decimal_cols = [c for c in aligned_columns if c.get("dataType") != "number"]
            mapped = _align_ocr_row_to_columns(non_decimal_tokens, non_decimal_cols, active_markers)
            for col in aligned_columns:
                if col.get("dataType") == "number":
                    attr = col.get("attributeName", "")
                    h_norm = _norm_header(str(col.get("sourceHeader") or ""))
                    if h_norm in detected_decimal_headers:
                        d_idx = detected_decimal_headers.index(h_norm)
                        mapped[attr] = _coerce_value(trailing_decimals[d_idx], "number")
                    else:
                        mapped[attr] = col.get("defaultValue")
            if mapped:
                section_row_seq += 1
                if row_index_attr and mapped.get(row_index_attr) is None:
                    mapped[row_index_attr] = section_row_seq
                results.append(mapped)
            return

        mapped = _align_ocr_row_to_columns(tokens, aligned_columns, active_markers)
        if mapped:
            section_row_seq += 1
            if row_index_attr and mapped.get(row_index_attr) is None:
                mapped[row_index_attr] = section_row_seq
            results.append(mapped)

    for line_idx, line in enumerate(all_lines[start_idx:], start=start_idx):
        lowered = line.lower()
        if any(stop in lowered for stop in _FOOTER_STOP_MARKERS):
            break

        marker_hit = any(
            str(m.get("marker") or "").strip().lower() in lowered for m in section_markers if m.get("marker")
        )
        if marker_hit or lowered.strip() == "sales return":
            _flush_row(current_tokens)
            current_tokens = []
            in_trailing_decimals = False
            section_row_seq = 0
            for marker in section_markers:
                token = str(marker.get("marker") or "").strip()
                if token and token.lower() in lowered:
                    attr = marker.get("attributeName")
                    if attr:
                        active_markers[attr] = marker.get("value", token)
            continue

        if _is_decimal_token(line):
            in_trailing_decimals = True
            current_tokens.append(line)
            continue

        if (
            in_trailing_decimals
            and _is_int_token(line)
            and int(line) <= 100
            and line_idx + 1 < len(all_lines)
            and _is_decimal_token(all_lines[line_idx + 1])
        ):
            current_tokens.append(line)
            continue

        if in_trailing_decimals:
            _flush_row(current_tokens)
            current_tokens = []
            in_trailing_decimals = False

        current_tokens.append(line)

    _flush_row(current_tokens)
    return results


def map_document_to_schema(
    pages: list[dict[str, Any]],
    schema_definition: dict[str, Any],
) -> dict[str, Any]:
    """Map extracted document pages into custom JSON attributes defined by schema_definition."""
    combined_text = "\n".join(str(p.get("text") or "") for p in pages)
    output: dict[str, Any] = {}

    header_fields: list[dict[str, Any]] = schema_definition.get("headerFields") or []
    for field in header_fields:
        attr = str(field.get("attributeName") or "").strip()
        if not attr:
            continue
        data_type = str(field.get("dataType") or "string")
        raw_val: str | None = None

        if field.get("regex"):
            raw_val = _extract_by_regex(combined_text, str(field["regex"]))
        if raw_val is None and field.get("sourceLabel"):
            raw_val = _extract_by_label(combined_text, str(field["sourceLabel"]))

        coerced = _coerce_value(raw_val, data_type)
        if coerced is None and "defaultValue" in field:
            coerced = field["defaultValue"]

        _set_nested(output, attr, coerced)

    line_items_cfg = schema_definition.get("lineItems")
    if isinstance(line_items_cfg, dict) and line_items_cfg.get("columns"):
        array_attr = str(line_items_cfg.get("arrayAttributeName") or "items").strip()
        mapped_items = _map_table_line_items(pages, line_items_cfg)
        _set_nested(output, array_attr, mapped_items)

    return output
