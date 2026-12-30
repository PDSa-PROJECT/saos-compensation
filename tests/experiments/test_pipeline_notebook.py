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
    stages = ("collect_cases", "find_targets", "build_case_dataset", "extract_features", "prepare_training_data")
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
        steps = {f"{stage}_step": SimpleNamespace(outputs={"output": [version]})}
        if stage == "prepare_training_data":
            steps["create_splits_step"] = SimpleNamespace(outputs={"output": [SimpleNamespace(id=uuid4())]})
        return SimpleNamespace(id=str(uuid4()), name=stage, steps=steps)

    for stage in stages:
        module = import_module(f"saos_workflows.pipelines.{stage}")
        monkeypatch.setattr(module, stage, partial(pipeline, stage))
    def run_local(pipeline, parameters, output_directory):
        """Check the shared directory without registering real test stacks.

        args:
            pipeline: Controlled stage callable.
            parameters: Submitted pipeline arguments.
            output_directory: Directory selected at the top of the notebook.
        returns:
            Controlled completed run.
        """
        assert output_directory == "saos_datasets"
        return pipeline(**parameters)

    monkeypatch.setattr("saos_workflows.execution.run_local_stage", run_local)
    monkeypatch.setattr("saos_workflows.catalogue.list_stage_datasets", lambda stage: ({}, []))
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
    assert all(definitions[f"{stage}_result"] is None for stage in ("collection", "target", "case", "feature", "training"))
    assert definitions["target_form"].value is None
    assert definitions["feature_form"].value is None
    assert definitions["workflow_form"].value is None


@pytest.mark.parametrize("review_model", ["", "controlled-review"])
def test_run_all_passes_exact_artifacts_in_order(runner, review_model):
    """Run each stage once in order and reuse the split for the optional text pass.

    args:
        runner: Notebook and controlled pipeline calls.
        review_model: Optional model ID selected by the user.
    returns:
        None.
    """
    app, calls, identifiers = runner
    values = {"start_date": date(2020, 1, 1), "end_date": date(2020, 12, 31), "phrases": "zadośćuczynienie",
              "max_records": 200, "timeout": 30.0, "drop_rejected": False, "config_dir": "configs/dataset/processing",
              "forecast_path": "", "review_model": review_model}
    _, definitions = app.run(defs={"workflow_form": SimpleNamespace(value=values),
                                  "workflow_directory": ("Local", "saos_datasets")})
    stages = ["collect_cases", "find_targets", "build_case_dataset", "extract_features", "prepare_training_data"]
    assert [stage for stage, _ in calls] == stages + (stages[-2:] if review_model else [])
    assert [parameters["artifact_id"] for _, parameters in calls[1:5]] == [identifiers[name] for name in stages[:-1]]
    assert calls[1][1].get("max_rows") is None and not calls[1][1].get("drop_rejected")
    if review_model:
        assert calls[-2][1]["artifact_id"] == identifiers["build_case_dataset"]
        assert calls[-1][1]["include_text"] is True
        assert calls[-1][1]["split_artifact_id"] == definitions["workflow_results"][4]["split_artifact_id"]


def test_run_all_stops_at_failed_stage(runner, monkeypatch):
    """A failure must not trigger downstream work or hide earlier artifacts.

    args:
        runner: Notebook and controlled pipeline calls.
        monkeypatch: Controlled stage failure.
    returns:
        None.
    """
    app, calls, _ = runner

    def fail(**parameters):
        """Simulate a target-stage failure after collection.

        args:
            parameters: Unused target inputs.
        returns:
            None; raises RuntimeError.
        """
        raise RuntimeError("controlled target failure")

    monkeypatch.setattr("saos_workflows.pipelines.find_targets.find_targets", fail)
    values = {"start_date": date(2020, 1, 1), "end_date": date(2020, 12, 31), "phrases": "zadośćuczynienie",
              "max_records": 200, "timeout": 30.0, "drop_rejected": False, "config_dir": "configs/dataset/processing",
              "forecast_path": "", "review_model": ""}
    outputs, definitions = app.run(defs={"workflow_form": SimpleNamespace(value=values),
                                        "workflow_directory": ("Local", "saos_datasets")})
    assert [stage for stage, _ in calls] == ["collect_cases"]
    assert [result["stage"] for result in definitions["workflow_results"]] == ["collect_cases"]
    assert "controlled target failure" in "".join(getattr(output, "text", "") for output in outputs)


def test_saved_dataset_dropdowns_keep_exact_ids_without_running(runner, monkeypatch):
    """Offer stage-specific saved datasets and keep selection separate from submission.

    args:
        runner: Notebook and controlled pipeline calls.
        monkeypatch: Saved dataset catalogue replacement.
    returns:
        None.
    """
    app, calls, identifiers = runner
    monkeypatch.setattr("saos_workflows.catalogue.list_stage_datasets",
                        lambda stage: ({f"2026-11-29 | local | {stage} | 30 rows": identifiers[stage]}, []))
    _, definitions = app.run()
    selector, _ = definitions["dataset_selector"]("collect_cases", None)
    selector._update(["2026-11-29 | local | collect_cases | 30 rows"])
    assert selector.value == identifiers["collect_cases"]
    assert definitions["target_form"].value is None
    assert definitions["feature_form"].value is None
    assert calls == []


def test_shared_output_selection_prepares_all_stages_without_running(runner, tmp_path):
    """Route a custom root to all forms without implicitly executing stages.

    args:
        runner: Notebook and controlled pipeline calls.
        tmp_path: Custom local root containing a space.
    returns:
        None.
    """
    app, calls, _ = runner
    directory = str(tmp_path / "chosen output")
    _, definitions = app.run(defs={
        "output_backend": SimpleNamespace(value="Local"), "output_directory": SimpleNamespace(value=directory),
        "s3_stack": SimpleNamespace(value=""),
    })
    assert calls == []
    for stage in ("collection", "target", "case", "feature", "training"):
        assert definitions[f"{stage}_directory"] == ("Local", directory)
        assert definitions[f"{stage}_form"].value is None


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
    _, definitions = app.run(defs={"collection_form": form, "collection_directory": ("Local", "saos_datasets")})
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


@pytest.mark.parametrize("stage, form, next_form, parameters", [
    ("find_targets", "target", "case", {"max_rows": "", "drop_rejected": False}),
    ("build_case_dataset", "case", "feature", {}),
    ("extract_features", "feature", "training", {"review_model": ""}),
    ("prepare_training_data", "training", None, {"forecast_path": "", "split_artifact_id": "", "include_text": False, "same_text_subset": False}),
])
def test_existing_artifact_can_start_an_independent_stage(runner, stage, form, next_form, parameters):
    """Submit an existing input ID without rerunning its preceding stage.

    args:
        runner: Notebook and controlled pipeline calls.
        stage: Explicitly submitted pipeline.
        form: Notebook form to submit.
        next_form: Following form to prefill without running.
        parameters: Remaining submitted values.
    returns:
        None.
    """
    app, calls, identifiers = runner
    input_id = str(uuid4())
    config_dir = Path("configs/dataset/processing").resolve()
    values = {"artifact_id": input_id, **parameters}
    if form in {"target", "feature"}:
        values["config_dir"] = str(config_dir)
    _, definitions = app.run(defs={f"{form}_form": SimpleNamespace(value=values),
                                  f"{form}_directory": ("Local", "saos_datasets")})
    assert calls == [(stage, {key: value if value != "" else None for key, value in values.items()})]
    assert definitions[f"{form}_result"]["artifact_id"] == identifiers[stage]
    if next_form:
        downstream = definitions[f"{next_form}_form"]
        assert downstream.element.value["artifact_id"] == identifiers[stage]
        assert downstream.value is None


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
    _, definitions = app.run(defs={"target_form": SimpleNamespace(value=values), "target_directory": ("Local", "saos_datasets")})
    assert calls == []
    assert definitions["target_result"] is None
    assert definitions["feature_form"].element.value["artifact_id"] is None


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
    outputs, definitions = app.run(defs={"target_form": form, "target_directory": ("Local", "saos_datasets")})
    assert calls == []
    assert definitions["target_result"] is None
    assert "controlled inference failure" in "".join(getattr(output, "text", "") for output in outputs)


def test_s3_destination_requires_stage_submission(runner, monkeypatch):
    """Selecting S3 only prepares forms; submitting routes to the exact stack.

    args:
        runner: Notebook and controlled pipeline calls.
        monkeypatch: Substitute the scoped S3 runner.
    returns:
        None.
    """
    app, calls, _ = runner
    runs = []

    def run_s3(pipeline, parameters, stack_name):
        """Route one submitted pipeline to its selected S3 stack.

        args:
            pipeline: Controlled stage.
            parameters: Submitted stage arguments.
            stack_name: Exact registered stack name.
        returns:
            Controlled completed run.
        """
        runs.append(stack_name)
        return pipeline(**parameters)

    monkeypatch.setattr("saos_workflows.execution.run_s3_stage", run_s3)
    selection = {"output_backend": SimpleNamespace(value="S3"), "s3_stack": SimpleNamespace(value="saos-s3"),
                 "output_directory": SimpleNamespace(value="saos_datasets")}
    _, definitions = app.run(defs=selection)
    assert runs == calls == []
    assert all(definitions[f"{stage}_directory"] == ("S3", "saos-s3")
               for stage in ("collection", "target", "feature"))
    form = SimpleNamespace(value={
        "start_date": date(2020, 1, 1), "end_date": date(2020, 12, 31), "phrases": "zadośćuczynienie",
        "max_records": 4, "timeout": 20.0, "drop_rejected": False,
    })
    app.run(defs={**selection, "collection_form": form, "collection_directory": ("S3", "saos-s3")})
    assert runs == ["saos-s3"]
    assert [stage for stage, _ in calls] == ["collect_cases"]
