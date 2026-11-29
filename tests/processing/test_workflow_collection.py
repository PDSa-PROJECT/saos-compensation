"""Collection retains valid empty-text responses as inspectable rejected cases."""

from copy import deepcopy
from importlib import import_module
import json

import pytest

from saos_dataset.storage.parquet import read_rows, write_rows
from saos_workflows.artifacts import ParquetArtifact


@pytest.mark.parametrize("text", ["", " \n\t"])
@pytest.mark.parametrize("drop_rejected", [False, True])
@pytest.mark.parametrize("max_records", [1, 2])
def test_empty_text_rejection_preserves_cap_and_continues(
    monkeypatch, tmp_path, judgment_payload, text, drop_rejected, max_records,
):
    """Reject empty sources locally while retaining IDs and full text for later cases.

    args:
        monkeypatch: Controlled SAOS transport and output staging.
        tmp_path: Isolated Parquet destination.
        judgment_payload: Valid populated source used after the empty judgment.
        text: Empty or whitespace-only text matching the live boundary failure.
        drop_rejected: Whether rejected rows should be omitted after collection.
        max_records: Fetched-record cap, counting the rejected row.
    returns:
        None.
    """
    module = import_module("saos_workflows.pipelines.collect_cases")
    empty_id = 403892
    valid_id = judgment_payload["data"]["id"]
    empty = deepcopy(judgment_payload)
    empty["data"].update(id=empty_id, textContent=text)
    empty["links"] = [{"rel": "self", "href": "source"}]
    empty["unknown"] = {"retained": True}
    original = deepcopy(empty)
    division = judgment_payload["data"]["division"]
    courts = {"items": [{**division["court"], "divisions": [division]}],
              "links": [{"rel": "self", "href": "courts"}]}
    page = {"items": [{"id": empty_id}, {"id": valid_id}],
            "links": [{"rel": "self", "href": "search"}]}
    fetched = []
    destination = tmp_path / "cases.parquet"

    def fetch(url, directory=None, session=None, timeout=30):
        """Provide responses below the real shared full-judgment validator.

        args:
            url: Requested detail URL.
            directory: Unused optional raw-response destination.
            session: Shared HTTP session.
            timeout: Requested transport timeout.
        returns:
            Empty source first, then a valid complete source.
        """
        identifier = int(url.rsplit("/", 1)[-1])
        fetched.append(identifier)
        assert session is not None and timeout == 30.0
        return empty if identifier == empty_id else judgment_payload

    def publish(rows, **kwargs):
        """Serialize real collection rows for round-trip inspection.

        args:
            rows: Selected and optionally rejected collection rows.
            kwargs: Unused publication provenance parameters.
        returns:
            Local controlled artifact reference.
        """
        write_rows(destination, rows)
        return ParquetArtifact(str(destination))

    monkeypatch.setattr(module.api, "search_courts", lambda *args, **kwargs: courts)
    monkeypatch.setattr(module.api, "search_judgments_page", lambda *args, **kwargs: page)
    monkeypatch.setattr(module.api, "fetch_json", fetch)
    monkeypatch.setattr(module, "write_artifact", publish)
    result = module.collect_cases_step.entrypoint(
        "2020-01-01", "2020-12-31", ["zadośćuczynienie"],
        max_records=max_records, drop_rejected=drop_rejected,
    )
    rows = read_rows(result.uri)
    expected = [empty_id, valid_id][:max_records]
    assert fetched == expected
    assert [row["saos_id"] for row in rows] == (
        [identifier for identifier in expected if identifier != empty_id] if drop_rejected else expected
    )
    if not drop_rejected:
        assert rows[0]["selection_status"] == "rejected"
        assert rows[0]["rejection_reason"] == "Missing judgment text"
        assert rows[0]["judgment_text"] is None
        assert "source_json" not in rows[0]
        assert rows[0]["judgment_date"] == original["data"]["judgmentDate"]
    if max_records == 2:
        assert rows[-1]["selection_status"] == "selected"
        assert rows[-1]["judgment_text"] == "Zasądza 10 000 zł tytułem zadośćuczynienia."
        assert "source_payload" not in json.loads(rows[-1]["selected_record_json"])
    assert empty == original
