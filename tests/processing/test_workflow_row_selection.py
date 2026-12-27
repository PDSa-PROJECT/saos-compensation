"""Input-prefix and stage-specific output filtering for local workflows."""

from copy import deepcopy
from decimal import Decimal
from importlib import import_module
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from saos_workflows.artifacts import ParquetArtifact


@pytest.mark.parametrize("stage", ["find_targets", "extract_features"])
@pytest.mark.parametrize("max_rows", [None, 1, 4, 20])
@pytest.mark.parametrize("drop_rejected", [False, True])
def test_extraction_limits_before_work_and_filters_afterward(monkeypatch, stage, max_rows, drop_rejected):
    """Bound worker input and preserve zeros, order, source rows and empty output.

    args:
        monkeypatch: Controlled artifact IO and extraction worker.
        stage: Target or feature stage under test.
        max_rows: Input prefix length, including an oversized limit.
        drop_rejected: Whether to omit unsuccessful rows from the completed prefix.
    returns:
        None.
    """
    module = import_module(f"saos_workflows.pipelines.{stage}")
    source = [{"saos_id": identifier} for identifier in range(1, 7)]
    original = deepcopy(source)
    processed = []
    published = {}
    outcomes = [
        ("filtered", None, False),
        ("selected", Decimal("0.00"), True),
        ("selected", None, False),
        ("selected", Decimal("100.00"), False),
        ("selected", Decimal("200.00"), True),
        ("rejected", None, False),
    ]

    async def extract(rows, config):
        """Record worker input and return distinct target/admission outcomes.

        args:
            rows: Input prefix provided to inference.
            config: Effective controlled debug configuration.
        returns:
            Completed rows including a confirmed zero and invalid debug attempt.
        """
        assert config["processing"]["debug"] is True
        processed.extend(row["saos_id"] for row in rows)
        return [
            {**row, "selection_status": outcomes[row["saos_id"] - 1][0],
             "target_total_pln": outcomes[row["saos_id"] - 1][1],
             "eligible": outcomes[row["saos_id"] - 1][2]}
            for row in rows
        ]

    def publish(rows, **kwargs):
        """Capture output rows and the parameters sent to footer serialization.

        args:
            rows: Completed and optionally filtered output prefix.
            kwargs: Stage provenance inputs.
        returns:
            Controlled output reference.
        """
        published.update(rows=rows, **kwargs)
        return ParquetArtifact("output")

    monkeypatch.setattr(module, "load_config", lambda directory: {"processing": {"debug": True}})
    monkeypatch.setattr(module, "read_artifact", lambda artifact: source)
    monkeypatch.setattr(module, "write_artifact", publish)
    helper = "find_target_rows" if stage == "find_targets" else "extract_with_worker"
    monkeypatch.setattr(module, helper, extract)
    result = getattr(module, f"{stage}_step").entrypoint(
        ParquetArtifact("input"), max_rows=max_rows, drop_rejected=drop_rejected,
    )

    prefix = list(range(1, 7))[:max_rows]
    successes = {2, 4, 5} if stage == "find_targets" else {2, 5}
    expected = [identifier for identifier in prefix if not drop_rejected or identifier in successes]
    assert processed == prefix
    assert [row["saos_id"] for row in published["rows"]] == expected
    assert published["parameters"] == {
        "max_rows": max_rows, "drop_rejected": drop_rejected,
    }
    assert source == original
    assert result.uri == "output"


@pytest.mark.parametrize("drop_rejected", [False, True])
def test_collection_drops_after_the_acquisition_cap(monkeypatch, tmp_path, drop_rejected):
    """Keep acquisition limits independent of the number of selected output rows.

    args:
        monkeypatch: Controlled collection and publication boundaries.
        tmp_path: Isolated checkpoint directory.
        drop_rejected: Whether to omit unselected records.
    returns:
        None.
    """
    module = import_module("saos_workflows.pipelines.collect_cases")
    rows = [{"saos_id": identifier, "selection_status": status, "judgment_date": None} for identifier, status in
            enumerate(["filtered", "selected", "rejected"], start=1)]
    calls = []

    def collect(*args, **kwargs):
        """Return three records after one bounded collection call.

        args:
            args: Effective collection parameters.
            kwargs: Durable collection journal.
        returns:
            Selected and unselected records within the requested cap.
        """
        calls.append(args)
        return rows

    def publish(output, **kwargs):
        """Check post-collection filtering and saved parameters.

        args:
            output: Rows selected for publication.
            kwargs: Stage provenance inputs.
        returns:
            Controlled output reference.
        """
        assert [row["saos_id"] for row in output] == ([2] if drop_rejected else [1, 2, 3])
        assert kwargs["parameters"]["max_records"] == 3
        assert kwargs["parameters"]["drop_rejected"] is drop_rejected
        return ParquetArtifact("output")

    monkeypatch.setattr(module, "collect_case_rows", collect)
    monkeypatch.setattr(module, "write_artifact", publish)
    monkeypatch.setattr(module, "get_step_context", lambda: SimpleNamespace(
        get_output_materializer=lambda: SimpleNamespace(artifact_store=SimpleNamespace(path=str(tmp_path), open=open)),
        add_output_metadata=lambda metadata: None,
    ))
    module.collect_cases_step.entrypoint(
        "2020-01-01", "2020-12-31", ["zadośćuczynienie"], max_records=3, drop_rejected=drop_rejected,
    )
    assert len(calls) == 1
    assert calls[0][4] == 3
    assert len(rows) == 3


@pytest.mark.parametrize("stage", ["find_targets", "extract_features"])
@pytest.mark.parametrize("max_rows", [0, -1, True, 1.5, "10"])
def test_invalid_limit_fails_before_loading_data(stage, max_rows):
    """Reject invalid limits before configuration, artifact IO or worker startup.

    args:
        stage: Extraction stage under test.
        max_rows: Invalid or coercible non-integer input.
    returns:
        None.
    """
    module = import_module(f"saos_workflows.pipelines.{stage}")
    with pytest.raises(ValidationError):
        getattr(module, f"{stage}_step").entrypoint(
            ParquetArtifact("missing"), config_dir="missing", max_rows=max_rows,
        )


@pytest.mark.parametrize("stage", ["collect_cases", "find_targets", "extract_features"])
def test_drop_flag_requires_a_boolean(stage):
    """Reject string flags before running collection or extraction.

    args:
        stage: Pipeline stage under test.
    returns:
        None.
    """
    module = import_module(f"saos_workflows.pipelines.{stage}")
    kwargs = ({"start_date": "2020-01-01", "end_date": "2020-12-31", "phrases": ["test"]}
              if stage == "collect_cases" else {"cases": ParquetArtifact("missing")})
    with pytest.raises(ValidationError):
        getattr(module, f"{stage}_step").entrypoint(**kwargs, drop_rejected="false")
