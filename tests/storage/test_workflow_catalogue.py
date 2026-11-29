"""Readable registered input choices with exact identity and explicit failures."""

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

from saos_dataset.storage.parquet import write_rows
from saos_workflows import catalogue


@pytest.mark.parametrize("stage", ["collect_cases", "find_targets"])
def test_catalogue_paginates_preserves_ids_and_reports_unavailable(tmp_path, monkeypatch, stage):
    """Keep duplicate readable labels selectable across pages and expose missing files.

    args:
        tmp_path: Controlled artifact files.
        monkeypatch: Registered ZenML version discovery replacement.
        stage: Required producing pipeline.
    returns:
        None.
    """
    path = tmp_path / "data.parquet"
    write_rows(path, [], metadata={"stage": stage, "parameters": {"start_date": "2020-01-01", "end_date": "2020-12-31"}})
    created = datetime(2026, 11, 29, 12, 30, tzinfo=timezone.utc)
    versions = [SimpleNamespace(id=uuid4(), created=created, load=lambda: SimpleNamespace(uri=str(path))) for _ in range(2)]
    missing = SimpleNamespace(id=uuid4(), created=created, load=lambda: SimpleNamespace(uri=str(tmp_path / "missing.parquet")))
    calls = []

    def list_versions(**kwargs):
        """Provide two pages with exact producing-stage query validation.

        args:
            kwargs: Catalogue query parameters.
        returns:
            Registered artifact page.
        """
        calls.append(kwargs)
        assert kwargs["name"] == f"{stage}::{stage}_step::output"
        assert kwargs["sort_by"] == "desc:created"
        return SimpleNamespace(items=[versions[0]] if kwargs["page"] == 1 else [versions[1], missing], total_pages=2)

    monkeypatch.setattr(catalogue, "Client", lambda: SimpleNamespace(list_artifact_versions=list_versions))
    monkeypatch.setattr(catalogue, "open_artifact_file", lambda version, reference: open(reference.uri, "rb"))
    choices, errors = catalogue.list_stage_datasets(stage)
    assert list(choices.values()) == [str(version.id) for version in versions]
    labels = list(choices)
    assert labels[0] == f"2026-11-29 12:30:00 UTC | local | {stage} | 0 rows | judgments 2020-01-01 to 2020-12-31"
    assert labels[1] == labels[0] + " (#2)"
    assert len(errors) == 1 and "missing.parquet" in errors[0]
    assert [call["page"] for call in calls] == [1, 2]
