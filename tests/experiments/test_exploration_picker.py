"""Readable dataset discovery without loading judgment rows or renaming old files."""

import os
import json
from decimal import Decimal
from pathlib import Path
import runpy
from types import ModuleType, SimpleNamespace
from datetime import datetime, timezone
import sys

import pytest
import pyarrow.parquet as pq
import pyarrow as pa

pytest.importorskip("marimo")

from saos_dataset.storage.parquet import FULL_TEXT_SCHEMA, LEGACY_SCHEMA, PREVIOUS_SCHEMA, SCHEMA, SPLIT_SCHEMA, write_rows


def test_picker_labels_sort_and_preserve_duplicate_and_legacy_files(tmp_path):
    """Show metadata labels newest first while retaining every matching file.

    args:
        tmp_path: Isolated nested artifact directory.
    returns:
        None.
    """
    provenance = {
        "created_at": "2026-11-29T12:34:56+00:00", "storage_type": "local", "stage": "collect_cases",
        "parameters": {"start_date": "2020-01-01", "end_date": "2020-12-31"},
    }
    files = []
    for version in ("opaque-first", "opaque-second"):
        path = tmp_path / "collect_cases_step" / version / "data.parquet"
        path.parent.mkdir(parents=True)
        write_rows(path, [], metadata=provenance)
        files.append(path)
    legacy = tmp_path / "find_targets_step" / "old-id" / "data.parquet"
    legacy.parent.mkdir(parents=True)
    write_rows(legacy, [])
    os.utime(legacy, (1, 1))
    files.append(legacy)
    app = runpy.run_path(Path(__file__).resolve().parents[2] / "notebooks/explore_dataset.py")["app"]
    _, definitions = app.run(defs={"directory_form": SimpleNamespace(value=None), "initial_directory": str(tmp_path)})
    choices = definitions["dataset_files"]
    labels = list(choices)
    assert len(choices) == 3
    assert set(choices.values()) == {str(path) for path in files}
    assert "2026-11-29 12:34:56 UTC | local | collect_cases | 0 rows" in labels[0]
    assert "judgments 2020-01-01 to 2020-12-31" in labels[0]
    assert labels[1] == labels[0] + " (#2)"
    assert "(file time) | local | find_targets | 0 rows" in labels[2]
    assert not any("opaque" in label or "old-id" in label for label in labels)
    assert definitions["overview"].value is None
    assert all(path.exists() for path in files)


def test_s3_picker_waits_for_browse_and_preserves_exact_object_uri(tmp_path, monkeypatch):
    """List remote files and read their footers only after explicit Browse.

    args:
        tmp_path: Local fixture returned by the controlled S3 filesystem.
        monkeypatch: S3 filesystem replacement with no network access.
    returns:
        None.
    """
    path = tmp_path / "cases.parquet"
    write_rows(path, [])
    root = "s3://fixture/outputs"
    key = "fixture/outputs/collect_cases_step/version/cases.parquet"
    calls = []

    def find(prefix, *, detail):
        """Return one Parquet object and an unrelated file within the prefix.

        args:
            prefix: Submitted S3 URI.
            detail: Request for object metadata as well as keys.
        returns:
            Object keys and modification metadata.
        """
        calls.append(prefix)
        assert prefix == root and detail
        return {key: {"LastModified": datetime(2026, 11, 29, tzinfo=timezone.utc)},
                "fixture/outputs/other.log": {}}

    def open_remote(uri, mode, *, cache_type):
        """Open the controlled Parquet object for footer inspection.

        args:
            uri: Exact object URI.
            mode: Binary read mode.
            cache_type: s3fs read-cache mode.
        returns:
            Seekable file simulating the S3 object.
        """
        calls.append(uri)
        assert uri == f"s3://{key}" and mode == "rb" and cache_type == "none"
        return path.open(mode)

    s3fs = ModuleType("s3fs")
    s3fs.S3FileSystem = lambda **kwargs: SimpleNamespace(find=find, open=open_remote)
    monkeypatch.setitem(sys.modules, "s3fs", s3fs)
    app = runpy.run_path(Path(__file__).resolve().parents[2] / "notebooks/explore_dataset.py")["app"]
    app.run(defs={"directory_form": SimpleNamespace(value=None), "initial_directory": root})
    assert calls == []
    _, definitions = app.run(defs={"directory_form": SimpleNamespace(value=root), "initial_directory": root})
    assert calls == [root, f"s3://{key}"]
    assert list(definitions["dataset_files"].values()) == [f"s3://{key}"]
    assert "(file time) | s3 | collect_cases | 0 rows" in next(iter(definitions["dataset_files"]))


@pytest.mark.parametrize("metadata", [None, {
    "implementation": {"docker_image_tag": "saos:test", "git_commit_sha": "a" * 40, "git_branch": "saved-branch"},
    "stage": "collect_cases", "parameters": {"max_records": 51},
}])
@pytest.mark.parametrize("legacy", ["current", "previous", "original", "split", "full_text"])
def test_overview_shows_all_columns_without_expanding_text_or_json(tmp_path, metadata, legacy):
    """Keep the compact overview bounded and defer complete records to inspection.

    args:
        tmp_path: Isolated judgment Parquet destination.
        metadata: Recorded provenance or a legacy file without it.
        legacy: Whether the file uses the original reason column name.
    returns:
        None.
    """
    path = tmp_path / "cases.parquet"
    rows = [{
        "saos_id": identifier,
        "judgment_date": "2020-01-01",
        "selected_record_json": json.dumps({"id": identifier, "text": "Zażółć gęślą jaźń " * 20}, ensure_ascii=False),
        "judgment_text": "Zażółć gęślą jaźń " * 20,
        "ruling_text": None, "reasoning_text": None,
        "selection_status": "selected", "rejection_reason": None,
        "target_json": None, "features_json": None, "target_total_pln": None, "eligible": None,
    } for identifier in range(1, 52)]
    rows[0].update(target_json=json.dumps({"target_matches": {"judgment": {"text": "Award"}}}),
                   target_total_pln=Decimal("100.00"))
    rows[1]["target_json"] = json.dumps({"target_matches": {"judgment": {"text": "Unresolved total"}}})
    rows[2].update(target_json=json.dumps({"target_matches": {"judgment-denial": {"text": "Dismissal"}}}),
                   target_total_pln=Decimal("0.00"))
    rows[3]["target_json"] = json.dumps({"target_matches": {"judgment": None, "judgment-denial": None}})
    write_rows(path, rows, metadata=metadata)
    if legacy == "split":
        old_rows = [{**{key: value for key, value in row.items() if key != "judgment_text"},
                     "ruling_text": None, "reasoning_text": None} for row in rows]
        pq.write_table(pa.Table.from_pylist(old_rows, schema=SPLIT_SCHEMA).replace_schema_metadata(
            {b"saos.provenance": json.dumps(metadata).encode()} if metadata is not None else None,
        ), path)
    elif legacy == "full_text":
        old_rows = [{key: value for key, value in row.items() if key not in {"ruling_text", "reasoning_text"}}
                    for row in rows]
        pq.write_table(pa.Table.from_pylist(old_rows, schema=FULL_TEXT_SCHEMA).replace_schema_metadata(
            {b"saos.provenance": json.dumps(metadata).encode()} if metadata is not None else None,
        ), path)
    elif legacy != "current":
        old_rows = []
        for row in rows:
            old = {key: value for key, value in row.items() if key not in {"judgment_date", "ruling_text", "reasoning_text"}}
            old.update(source_json=json.dumps({"data": {"id": row["saos_id"], "judgmentDate": row["judgment_date"]}}))
            if legacy == "original":
                old["selection_reason"] = old.pop("rejection_reason")
            old_rows.append(old)
        table = pa.Table.from_pylist(old_rows, schema=LEGACY_SCHEMA if legacy == "original" else PREVIOUS_SCHEMA)
        if metadata is not None:
            table = table.replace_schema_metadata({b"saos.provenance": json.dumps(metadata).encode()})
        pq.write_table(table, path)
    filters = {"path": str(path), "selection": "Any", "eligibility": "Any", "amount": "Any", "reason": ""}
    app = runpy.run_path(Path(__file__).resolve().parents[2] / "notebooks/explore_dataset.py")["app"]
    _, definitions = app.run(defs={
        "directory_form": SimpleNamespace(value=None), "initial_directory": str(tmp_path),
        "overview": SimpleNamespace(value=filters),
    })
    sample = definitions["overview_queries"](definitions["dataset"], filters)[3].collect()
    assert definitions["dataset_metadata"] == (metadata or {})
    assert sample.columns == SCHEMA.names
    assert sample.height == 50
    assert sample["judgment_text"][0] == rows[0]["judgment_text"][:100] + "…"
    assert sample["ruling_text"][0] == sample["reasoning_text"][0] == ""
    assert sample["selected_record_json"][0] == rows[0]["selected_record_json"][:100] + "…"
    assert sample["target_json"][4] == ""
    assert definitions["judgment"].value is None
    assert definitions["get_judgment_id"]() is None
    assert definitions["navigation_ids"] == [str(identifier) for identifier in range(1, 52)]
    for navigation_filters, expected in [
        ({"page": 2}, definitions["navigation_ids"]),
        ({"amount": "Zero"}, ["3"]),
        ({"amount": "Found"}, ["1", "3"]),
        ({"target_match": "Found"}, ["1", "2", "3"]),
        ({"target_match": "Not found"}, [str(identifier) for identifier in range(4, 52)]),
        ({"target_match": "Found", "amount": "Not found"}, ["2"]),
        ({"amount": "Not found"}, [str(identifier) for identifier in range(1, 52) if identifier not in (1, 3)]),
        ({"reason": "absent reason"}, []),
    ]:
        identifiers = definitions["overview_queries"](
            definitions["dataset"], {**filters, **navigation_filters},
        )[4].collect()["saos_id"].to_list()
        assert identifiers == expected
    assert definitions["dataset"].limit(1).collect()["judgment_text"][0] == rows[0]["judgment_text"]
    next_page = definitions["overview_queries"](definitions["dataset"], {**filters, "page": 2})[3].collect()
    assert next_page["saos_id"].to_list() == ["51"]
    larger_page = definitions["overview_queries"](definitions["dataset"], {**filters, "page_size": 100})[3].collect()
    assert larger_page.height == 51
    counts = definitions["overview_queries"](definitions["dataset"], {**filters, "page": 2})[0].collect().row(0, named=True)
    assert counts["judgments"] == 51
    assert counts["matched_targets"] == 3
    assert counts["amounts_present"] == 2
    zero_counts = definitions["overview_queries"](definitions["dataset"], {**filters, "amount": "Zero"})[0].collect().row(0, named=True)
    assert zero_counts["judgments"] == zero_counts["matched_targets"] == zero_counts["amounts_present"] == 1
    empty_counts = definitions["overview_queries"](definitions["dataset"], {**filters, "reason": "absent reason"})[0].collect().row(0, named=True)
    assert empty_counts["judgments"] == empty_counts["matched_targets"] == empty_counts["amounts_present"] == 0
    assert "percentage unavailable" in definitions["percentage_chart"]("Empty", 0, 0).text
