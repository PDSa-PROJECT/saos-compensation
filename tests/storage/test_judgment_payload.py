"""Preserve full judgment text and extraction results without full API responses."""

import asyncio
import json
from decimal import Decimal

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from saos_dataset.storage.parquet import SCHEMA, SPLIT_SCHEMA, normalize_legacy_row, read_rows, write_rows
from saos_workflows.pipelines.find_targets import find_target_rows


@pytest.mark.parametrize("text, ruling, reasoning", [
    ("Sygnatura\nWYROK W IMIENIU RP\n100 zł.\nUZASADNIENIE\nPowody.",
     "WYROK W IMIENIU RP\n100 zł.\n", "UZASADNIENIE\nPowody."),
    ("Sygnatura\nZasądza 100 zł.\nOpis bez nagłówków.", None, None),
    ("Sygnatura\nWYROK ZAOCZNY\nZasądza 100 zł.", "WYROK ZAOCZNY\nZasądza 100 zł.", None),
    ("  wyrok\n100 zł.\n", "  wyrok\n100 zł.\n", None),
    ("UZASADNIENIE\nPowody.", None, None),
    ("UZASADNIENIE\nPowody.\nWYROK\n100 zł.", None, None),
    ("Opis WYROK oraz UZASADNIENIE w środku zdania.", None, None),
])
def test_legacy_conversion_preserves_full_text_and_results(tmp_path, text, ruling, reasoning):
    """Add sections while preserving full text, selected metadata and saved results.

    args:
        tmp_path: Isolated destination for current-format publication.
        text: Complete source with present, absent or reversed section headings.
        ruling: Expected additional ruling column.
        reasoning: Expected additional reasoning column.
    returns:
        None.
    """
    record = {"id": 42, "text": text, "source_payload": {"textContent": "Full HTML"}}
    old = {"saos_id": 42, "source_json": json.dumps({"data": {"id": 42, "judgmentDate": "2020-01-02"}}),
           "judgment_text": text, "selected_record_json": json.dumps(record),
           "selection_status": "selected", "selection_reason": None,
           "target_json": '{"confirmed": true}', "target_total_pln": Decimal("100.00"),
           "features_json": '{"evidence": []}', "eligible": True}
    row = normalize_legacy_row(old)
    assert "source_json" not in row
    assert json.loads(row["selected_record_json"]) == {"id": 42, "text": text}
    assert row["ruling_text"] == ruling
    assert row["reasoning_text"] == reasoning
    for field in ("judgment_text", "target_json", "target_total_pln", "features_json", "eligible"):
        assert row[field] == old[field]
    path = tmp_path / "full-text.parquet"
    write_rows(path, [row])
    assert read_rows(path) == [row]
    if ruling is not None and reasoning is None:
        stale = {**row, "ruling_text": None}
        stored = tmp_path / "earlier-null-sections.parquet"
        pq.write_table(pa.Table.from_pylist([stale], schema=SCHEMA), stored)
        assert read_rows(stored) == [row]
        assert pq.read_table(stored)["ruling_text"].to_pylist() == [None]
    assert "source_payload" in json.loads(old["selected_record_json"])


def test_split_artifact_recovers_canonical_text(tmp_path):
    """Recover preambles and unheaded text from existing split-format artifacts.

    args:
        tmp_path: Isolated historical artifact location.
    returns:
        None.
    """
    rows = []
    for identifier, text in enumerate(["Preamble\nWYROK\nUZASADNIENIE", "No headings"], start=1):
        row = dict.fromkeys(SPLIT_SCHEMA.names)
        row.update(saos_id=identifier, selected_record_json=json.dumps({"id": identifier, "text": text}))
        if identifier == 1:
            row.update(ruling_text="WYROK\n", reasoning_text="UZASADNIENIE")
        rows.append(row)
    path = tmp_path / "historical-split.parquet"
    pq.write_table(pa.Table.from_pylist(rows, schema=SPLIT_SCHEMA), path)
    converted = read_rows(path)
    assert [row["judgment_text"] for row in converted] == ["Preamble\nWYROK\nUZASADNIENIE", "No headings"]
    assert all(row["target_total_pln"] is None for row in converted)
    assert pq.read_schema(path).equals(SPLIT_SCHEMA)


def test_target_extraction_does_not_require_section_headings():
    """Pass full text through to the target extractor without a section gate.

    args:
        None.
    returns:
        None.
    """
    text = "Zasądza 100 zł tytułem zadośćuczynienia."
    row = {"saos_id": 42, "selection_status": "selected", "judgment_text": text,
           "selected_record_json": json.dumps({"id": 42, "text": text}),
           "target_json": None, "target_total_pln": None}
    calls = []

    async def extractor(server, source, fields, config):
        """Confirm a controlled target from the unchanged full text.

        args:
            server: Unused inference server.
            source: Complete judgment text.
            fields: Unused predictor fields.
            config: Effective extraction settings.
        returns:
            Confirmed target result.
        """
        calls.append(source)
        return {"suma": "100", "confirmed": True, "target_matches": {"judgment": {"similarity": 0.95}}}

    result = asyncio.run(find_target_rows([row], {"embedding": {"minimum_cosine_similarity": 0.85}}, extractor=extractor))
    assert calls == [text]
    assert result[0]["target_total_pln"] == Decimal("100")
