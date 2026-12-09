"""Collection retains valid empty-text responses as inspectable rejected cases."""

from copy import deepcopy
from importlib import import_module
import json
from types import SimpleNamespace
from uuid import uuid4

import pytest
from requests import Response
from requests.exceptions import ConnectionError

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
    monkeypatch.setattr(module, "get_step_context", lambda: SimpleNamespace(
        get_output_materializer=lambda: SimpleNamespace(artifact_store=SimpleNamespace(path=str(tmp_path), open=open)),
        add_output_metadata=lambda metadata: None,
    ))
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


@pytest.mark.parametrize("interrupt_page", [False, True])
def test_s3_collection_saves_immediately_and_resumes(monkeypatch, tmp_path, judgment_payload, interrupt_page):
    """Keep successful rows on S3 after a bad response or interrupted page, then retry only missing work.

    args:
        monkeypatch: Controlled SAOS API and ZenML artifact store.
        tmp_path: Isolated disk backing for S3 commands and published fixtures.
        judgment_payload: Valid, source-backed fixture judgment.
        interrupt_page: Whether a downstream page fetch also interrupts the first run.
    returns:
        None.
    """
    module = import_module("saos_workflows.pipelines.collect_cases")
    root = "s3://example/collection"
    checkpoints = tmp_path / "_saos_collection"
    calls = []
    published = []
    metadata = {}
    first_run = True

    def open_object(uri, mode):
        """Mirror the S3 object boundary, preserving the key and binary mode.

        args:
            uri: Object URI in the selected store.
            mode: Binary stream mode.
        returns:
            Stream backed by the isolated fixture directory.
        """
        assert uri.startswith(root + "/_saos_collection/")
        path = tmp_path / uri.removeprefix(root + "/")
        if mode == "wb":
            path.parent.mkdir(parents=True, exist_ok=True)
        return path.open(mode)

    def search(params, **kwargs):
        """Return two pages, optionally failing after earlier records are committed.

        args:
            params: Effective page query.
            kwargs: Shared session and timeout.
        returns:
            Controlled search page.
        """
        page = params["pageNumber"]
        calls.append(("search", page))
        if page == 1 and first_run and interrupt_page:
            raise ConnectionError("search interrupted")
        return {"items": [{"id": identifier} for identifier in ([1, 2, 3] if page == 0 else [3, 4, 5])],
                "links": [{"rel": "next"}] if page == 0 else []}

    def fetch(identifier, **kwargs):
        """Fail judgment 2 once and prove judgment 1 was saved before that request.

        args:
            identifier: Judgment ID from the controlled search results.
            kwargs: Session settings passed by the workflow.
        returns:
            Valid judgment detail unless this is the first attempt at ID 2.
        """
        calls.append(("detail", identifier))
        if first_run and identifier == 2:
            saved, = checkpoints.glob("*/rows/1.json")
            assert json.loads(saved.read_text())["saos_id"] == 1
            response = Response()
            response.status_code = 200
            response.headers["Content-Type"] = "text/html"
            response.url = f"{module.api.BASE_URL}/judgments/2"
            response._content = b"<html>temporary error</html>"
            session = SimpleNamespace(get=lambda *args, **kwargs: response)
            return module.api.fetch_json(response.url, session=session)
        return {"data": {**judgment_payload["data"], "id": identifier}}

    def publish(rows, **kwargs):
        """Serialize published rows and their provenance into an isolated Parquet file.

        args:
            rows: Stream of saved rows.
            kwargs: Output parameters and date bounds.
        returns:
            Test artifact reference.
        """
        path = tmp_path / f"output-{len(published)}.parquet"
        write_rows(path, rows, metadata=kwargs["parameters"])
        published.append((path, kwargs["parameters"]))
        return ParquetArtifact(str(path))

    division = judgment_payload["data"]["division"]
    monkeypatch.setattr(module.api, "search_courts", lambda *args, **kwargs: {
        "items": [{**division["court"], "divisions": [division]}], "links": [],
    } if first_run else pytest.fail("Resume fetched an already checkpointed court page"))
    monkeypatch.setattr(module.api, "search_judgments_page", search)
    monkeypatch.setattr(module.api, "fetch_judgment", fetch)
    monkeypatch.setattr(module, "write_artifact", publish)
    monkeypatch.setattr(module, "get_step_context", lambda: SimpleNamespace(
        get_output_materializer=lambda: SimpleNamespace(artifact_store=SimpleNamespace(path=root, open=open_object)),
        add_output_metadata=metadata.update,
    ))
    args = ("2020-01-01", "2020-12-31", ["zadośćuczynienie"])
    run = module.collect_cases_step.entrypoint
    if interrupt_page:
        with pytest.raises(ConnectionError, match="search interrupted"):
            run(*args, max_records=4)
        assert published == []
    else:
        result = run(*args, max_records=4)
        assert [row["saos_id"] for row in read_rows(result.uri)] == [1, 3, 4]
        assert published[-1][1]["failed_judgments"] == metadata["failed_judgments"] == 1
    saved_root, = checkpoints.iterdir()
    assert "HTTP 200, Content-Type: text/html" in (saved_root / "errors/2.json").read_text()
    assert (saved_root / "rows/3.json").is_file()
    assert not (saved_root / "rows/5.json").exists()

    first_run = False
    calls.clear()
    with pytest.raises(ValueError, match="original dates"):
        run(*args, max_records=5, resume_id=saved_root.name)
    with pytest.raises(ValueError, match="not found in the selected store"):
        run(*args, max_records=4, resume_id=str(uuid4()))
    assert calls == []
    result = run(*args, max_records=4, resume_id=saved_root.name)
    assert calls == ([("detail", 2), ("search", 1), ("detail", 4)] if interrupt_page else [("detail", 2)])
    assert [row["saos_id"] for row in read_rows(result.uri)] == [1, 2, 3, 4]
    assert published[-1][1]["failed_judgments"] == metadata["failed_judgments"] == 0
    assert published[-1][1]["collection_id"] == saved_root.name
