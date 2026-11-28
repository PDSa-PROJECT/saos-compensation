"""Explicit notebook submissions, artifact handoff and inference isolation."""

import asyncio
from datetime import date
from functools import partial
from importlib import import_module
from pathlib import Path
import runpy
from types import SimpleNamespace
from uuid import uuid4

import pytest

pytest.importorskip("marimo")


@pytest.fixture
def runner(monkeypatch):
    """Load the real notebook with controlled pipelines that never contact services.

    args:
        monkeypatch: Pipeline replacements scoped to each test.
    returns:
        Notebook app, recorded calls and stage output UUIDs.
    """
    stages = ("collect_cases", "find_targets", "extract_features")
    identifiers = {stage: str(uuid4()) for stage in stages}
    calls = []

    async def complete():
        """Represent an async extraction step used by the synchronous pipeline.

        args:
            None.
        returns:
            None.
        """
        return None

    def pipeline(stage, **parameters):
        """Record a submitted run and return a reference-only artifact output.

        args:
            stage: Explicit pipeline name.
            parameters: Submitted arguments.
        returns:
            Controlled completed ZenML run response.
        """
        asyncio.run(complete())
        calls.append((stage, parameters))
        version = SimpleNamespace(
            id=identifiers[stage], load=lambda: SimpleNamespace(uri=f"/artifacts/{stage}/data.parquet"),
        )
        return SimpleNamespace(
            id=str(uuid4()), name=stage,
            steps={f"{stage}_step": SimpleNamespace(outputs={"output": [version]})},
        )

    for stage in stages:
        module = import_module(f"saos_workflows.pipelines.{stage}")
        monkeypatch.setattr(module, stage, partial(pipeline, stage))
    app = runpy.run_path(Path(__file__).resolve().parents[2] / "notebooks/run_pipeline.py")["app"]
    return app, calls, identifiers


def test_opening_notebook_does_not_run_pipelines(runner):
    """Render all controls without acquisition, inference or an implicit stage chain.

    args:
        runner: Notebook and controlled pipeline calls.
    returns:
        None.
    """
    app, calls, _ = runner
    _, definitions = app.run()
    assert calls == []
    assert all(definitions[name] is None for name in ("collection_result", "target_result", "feature_result"))
    assert definitions["target_form"].value is None
    assert definitions["feature_form"].value is None


def test_collection_submission_prefills_but_does_not_run_targets(runner):
    """Run exactly one collection and expose the actual created filename and UUID.

    args:
        runner: Notebook and controlled pipeline calls.
    returns:
        None.
    """
    app, calls, identifiers = runner
    form = SimpleNamespace(value={
        "start_date": date(2020, 1, 1), "end_date": date(2020, 12, 31),
        "phrases": "zadośćuczynienie\n\nodszkodowanie", "max_records": 4,
        "timeout": 20.0, "drop_rejected": True,
    })
    _, definitions = app.run(defs={"collection_form": form})
    assert calls == [("collect_cases", {
        "start_date": "2020-01-01", "end_date": "2020-12-31",
        "phrases": ["zadośćuczynienie", "odszkodowanie"], "max_records": 4,
        "timeout": 20.0, "drop_rejected": True,
    })]
    result = definitions["collection_result"]
    assert result["artifact_id"] == identifiers["collect_cases"]
    assert result["parquet_path"] == "/artifacts/collect_cases/data.parquet"
    assert result["filename"] == "data.parquet"
    assert definitions["target_form"].element.value["artifact_id"] == identifiers["collect_cases"]
    assert definitions["target_form"].value is None
    assert definitions["target_result"] is None


@pytest.mark.parametrize("stage, form_name, result_name", [
    ("find_targets", "target_form", "target_result"),
    ("extract_features", "feature_form", "feature_result"),
])
def test_existing_artifact_can_start_an_independent_stage(runner, stage, form_name, result_name):
    """Submit an existing input ID without rerunning its preceding stage.

    args:
        runner: Notebook and controlled pipeline calls.
        stage: Explicitly submitted pipeline.
        form_name: Notebook form to submit.
        result_name: Notebook output to inspect.
    returns:
        None.
    """
    app, calls, identifiers = runner
    input_id = str(uuid4())
    config_dir = Path("configs/dataset/processing").resolve()
    form = SimpleNamespace(value={
        "artifact_id": input_id, "config_dir": str(config_dir), "max_rows": "10", "drop_rejected": True,
    })
    _, definitions = app.run(defs={form_name: form})
    assert calls == [(stage, {
        "artifact_id": input_id, "config_dir": str(config_dir), "max_rows": 10, "drop_rejected": True,
    })]
    assert definitions[result_name]["artifact_id"] == identifiers[stage]
    if stage == "find_targets":
        values = definitions["feature_form"].element.value
        assert values["artifact_id"] == identifiers[stage]
        assert values["config_dir"] == str(config_dir)
        assert definitions["feature_form"].value is None


@pytest.mark.parametrize("changes", [
    {"artifact_id": "not-a-uuid"}, {"config_dir": "missing-config-directory"}, {"max_rows": "0"},
])
def test_invalid_submission_does_not_execute_or_offer_a_success(runner, changes):
    """Reject invalid inputs without starting work or filling downstream inputs.

    args:
        runner: Notebook and controlled pipeline calls.
        changes: Invalid form values.
    returns:
        None.
    """
    app, calls, _ = runner
    values = {"artifact_id": str(uuid4()), "config_dir": "configs/dataset/processing",
              "max_rows": "10", "drop_rejected": False, **changes}
    _, definitions = app.run(defs={"target_form": SimpleNamespace(value=values)})
    assert calls == []
    assert definitions["target_result"] is None
    assert definitions["feature_form"].element.value["artifact_id"] == ""


def test_pipeline_failure_has_no_successful_handoff(runner, monkeypatch):
    """Surface pipeline failures without automatically running downstream work.

    args:
        runner: Notebook and controlled pipeline calls.
        monkeypatch: Failing target pipeline replacement.
    returns:
        None.
    """
    app, calls, _ = runner

    def fail(**parameters):
        """Simulate a pipeline failure before artifact publication.

        args:
            parameters: Unused submitted arguments.
        returns:
            None; raises an operational error.
        """
        raise RuntimeError("controlled inference failure")

    module = import_module("saos_workflows.pipelines.find_targets")
    monkeypatch.setattr(module, "find_targets", fail)
    form = SimpleNamespace(value={
        "artifact_id": str(uuid4()), "config_dir": "configs/dataset/processing",
        "max_rows": "", "drop_rejected": False,
    })
    outputs, definitions = app.run(defs={"target_form": form})
    assert calls == []
    assert definitions["target_result"] is None
    assert "controlled inference failure" in "".join(getattr(output, "text", "") for output in outputs)
