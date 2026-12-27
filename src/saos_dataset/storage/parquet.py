"""Judgment row schema, validation and Parquet serialization."""

import json
import re
from datetime import date
from itertools import batched
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

PREVIOUS_SCHEMA = pa.schema([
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
    for field in PREVIOUS_SCHEMA
])

FULL_TEXT_SCHEMA = pa.schema([
    ("saos_id", pa.int64()),
    ("judgment_date", pa.string()),
    ("selected_record_json", pa.large_string()),
    ("judgment_text", pa.large_string()),
    *[(field.name, field.type) for field in PREVIOUS_SCHEMA if field.name not in {
        "saos_id", "source_json", "selected_record_json", "judgment_text",
    }],
])

SPLIT_SCHEMA = pa.schema([
    *[(field.name, field.type) for field in FULL_TEXT_SCHEMA][:3],
    ("ruling_text", pa.large_string()),
    ("reasoning_text", pa.large_string()),
    *[(field.name, field.type) for field in FULL_TEXT_SCHEMA][4:],
])

SCHEMA = pa.schema([
    *[(field.name, field.type) for field in FULL_TEXT_SCHEMA][:4],
    ("ruling_text", pa.large_string()),
    ("reasoning_text", pa.large_string()),
    *[(field.name, field.type) for field in FULL_TEXT_SCHEMA][4:],
])

HISTORICAL_SCHEMAS = (LEGACY_SCHEMA, PREVIOUS_SCHEMA, SPLIT_SCHEMA, FULL_TEXT_SCHEMA)


def split_judgment(text):
    """Derive additional section slices without replacing the full source text.

    args:
        text: Full normalized judgment text, or None.
    returns:
        Heading-inclusive slices; a lone ruling extends to the end with null reasoning.
    """
    if not text:
        return None, None
    ruling = re.search(r"^[ \t]*WYROK\b", text, re.I | re.M)
    reasoning = re.search(r"^[ \t]*UZASADNIENIE\b", text, re.I | re.M)
    if ruling is None:
        return None, None
    if reasoning is None:
        return text[ruling.start():], None
    if ruling.start() >= reasoning.start():
        return None, None
    return text[ruling.start():reasoning.start()], text[reasoning.start():]


def normalize_legacy_row(row):
    """Refresh derived sections and adapt saved rows without retaining API responses.

    args:
        row: Row using a current or historical supported schema.
    returns:
        Current row preserving full text and saved results without the API response.
    """
    result = dict(row)
    if "source_json" in result:
        source = json.loads(result.pop("source_json"))["data"]
        result["judgment_date"] = source.get("judgmentDate")
    if "selection_reason" in result:
        result["rejection_reason"] = result.pop("selection_reason")
    record = json.loads(result["selected_record_json"]) if result["selected_record_json"] is not None else None
    if record is not None:
        record.pop("source_payload", None)
        result["selected_record_json"] = json.dumps(record, ensure_ascii=False)
    if "judgment_text" not in result:
        ruling, reasoning = result["ruling_text"], result["reasoning_text"]
        result["judgment_text"] = record["text"] if record is not None else (
            ruling + reasoning if ruling is not None and reasoning is not None else None
        )
    result["ruling_text"], result["reasoning_text"] = split_judgment(result["judgment_text"])
    return {name: result[name] for name in SCHEMA.names}


def selected_record(row):
    """Validate selected metadata against the full normalized judgment text.

    args:
        row: Current row with selected-record metadata and full text.
    returns:
        Selected metadata and original normalized text used for evidence offsets.
    """
    record = json.loads(row["selected_record_json"])
    if record["id"] != row["saos_id"] or record["text"] != row["judgment_text"]:
        raise ValueError(f"Selected record does not match source row {row['saos_id']}")
    if "source_payload" in record:
        raise ValueError("Selected record must not contain a complete SAOS response")
    return record


def judgment_date_range(rows):
    """Find actual judgment date bounds among the rows being published.

    args:
        rows: Source-backed judgment dictionaries.
    returns:
        ISO start/end dates, or null bounds when no dated rows exist.
    """
    dates = []
    for row in rows:
        value = row["judgment_date"]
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
    schema = SCHEMA
    if metadata is not None:
        schema = schema.with_metadata({
            b"saos.provenance": json.dumps(
                metadata, ensure_ascii=False, allow_nan=False, sort_keys=True
            ).encode("utf-8")
        })
    seen = set()
    output = open(path, "xb")
    try:
        with output, pq.ParquetWriter(output, schema) as writer:
            for batch in batched(rows, 128):
                _validate_row_batch(batch, seen)
                writer.write_table(pa.Table.from_pylist(batch, schema=schema))
    except BaseException:
        Path(path).unlink(missing_ok=True)
        raise


def _validate_row_batch(batch, seen):
    """Validate complete rows and preserve ID uniqueness across batches.

    args:
        batch: One bounded group of rows to serialize.
        seen: Set of IDs already checked for this output.
    returns:
        None.
    """
    for row in batch:
        identifier = row.get("saos_id")
        if type(identifier) is not int or identifier <= 0 or identifier >= 2**63 or identifier in seen:
            raise ValueError("Invalid or duplicate SAOS ID")
        seen.add(identifier)
        if set(row) != set(SCHEMA.names):
            raise ValueError("Judgment row columns do not match the pipeline layout")
        if row["judgment_date"] is not None:
            date.fromisoformat(row["judgment_date"])
        if (row["ruling_text"], row["reasoning_text"]) != split_judgment(row["judgment_text"]):
            raise ValueError("Judgment sections do not match the full text")
        if row["selected_record_json"] is not None:
            selected_record(row)


def read_rows(path):
    """Validate a Parquet schema and return judgment rows.

    args:
        path: Parquet path or readable seekable artifact-store stream.

    returns:
        List of judgment row dictionaries in source order.
    """
    table = pq.read_table(path)
    if any(table.schema.equals(schema, check_metadata=False) for schema in HISTORICAL_SCHEMAS):
        return [normalize_legacy_row(row) for row in table.to_pylist()]
    if not table.schema.equals(SCHEMA, check_metadata=False):
        raise ValueError("Input judgment artifact has an incompatible column layout")
    return [normalize_legacy_row(row) for row in table.to_pylist()]
