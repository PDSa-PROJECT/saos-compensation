"""Judgment row schema, validation and Parquet serialization."""

import json
from datetime import date

import pyarrow as pa
import pyarrow.parquet as pq

SCHEMA = pa.schema([
    ("saos_id", pa.int64()),
    ("source_json", pa.large_string()),
    ("selected_record_json", pa.large_string()),
    ("judgment_text", pa.large_string()),
    ("selection_status", pa.string()),
    ("rejection_reason", pa.string()),
    ("target_json", pa.large_string()),
    ("features_json", pa.large_string()),
    ("target_total_pln", pa.decimal128(38, 2)),
    ("eligible", pa.bool_()),
])

LEGACY_SCHEMA = pa.schema([
    ("selection_reason" if field.name == "rejection_reason" else field.name, field.type)
    for field in SCHEMA
])


def judgment_date_range(rows):
    """Find actual judgment date bounds among the rows being published.

    args:
        rows: Source-backed judgment dictionaries.
    returns:
        ISO start/end dates, or null bounds when no dated rows exist.
    """
    dates = []
    for row in rows:
        value = json.loads(row["source_json"])["data"].get("judgmentDate")
        if value is not None:
            dates.append(date.fromisoformat(value).isoformat())
    return {"start_date": min(dates) if dates else None, "end_date": max(dates) if dates else None}


def write_rows(path, rows, *, metadata=None):
    """Write complete source-backed rows to a new local Parquet file.

    args:
        path: New version's local Parquet path.
        rows: Stage rows using the shared column names.
        metadata: Optional JSON-compatible run provenance stored in the footer.

    returns:
        None.
    """
    rows = list(rows)
    seen = set()
    for row in rows:
        identifier = row.get("saos_id")
        if type(identifier) is not int or identifier <= 0 or identifier >= 2**63 or identifier in seen:
            raise ValueError("Invalid or duplicate SAOS ID")
        seen.add(identifier)
        if set(row) != set(SCHEMA.names):
            raise ValueError("Judgment row columns do not match the pipeline layout")
        source = json.loads(row["source_json"])
        if (not isinstance(source, dict) or not isinstance(source.get("data"), dict)
                or type(source["data"].get("id")) is not int or source["data"]["id"] != identifier):
            raise ValueError("Judgment row does not match its complete source response")
    schema = SCHEMA
    if metadata is not None:
        schema = schema.with_metadata({
            b"saos.provenance": json.dumps(
                metadata, ensure_ascii=False, allow_nan=False, sort_keys=True
            ).encode("utf-8")
        })
    with open(path, "xb") as output:
        pq.write_table(pa.Table.from_pylist(rows, schema=schema), output)


def read_rows(path):
    """Validate a Parquet schema and return judgment rows.

    args:
        path: Parquet path or readable seekable artifact-store stream.

    returns:
        List of judgment row dictionaries in source order.
    """
    table = pq.read_table(path)
    if table.schema.equals(LEGACY_SCHEMA, check_metadata=False):
        table = table.rename_columns(SCHEMA.names)
    if not table.schema.equals(SCHEMA, check_metadata=False):
        raise ValueError("Input judgment artifact has an incompatible column layout")
    return table.to_pylist()
