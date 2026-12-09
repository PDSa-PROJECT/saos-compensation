"""Explicit notebook submissions, artifact handoff and inference isolation."""

import asyncio
from datetime import date
from functools import partial
from importlib import import_module
from pathlib import Path
import runpy
from threading import Event, Thread
from types import SimpleNamespace
from uuid import uuid4

import pytest

from saos_workflows.cancellation import check_stop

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
        metadata = ({"collection_id": parameters["resume_id"], "failed_judgments": 1}
                    if stage == "collect_cases" and "resume_id" in parameters else {})
        version = SimpleNamespace(
            id=identifiers[stage], load=lambda: SimpleNamespace(uri=f"/artifacts/{stage}/data.parquet"),
            run_metadata=metadata,
        )
        return SimpleNamespace(
            id=str(uuid4()), name=stage,
            steps={f"{stage}_step": SimpleNamespace(outputs={"output": [version]})},
        )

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
    assert all(definitions[name] is None for name in ("collection_result", "target_result", "feature_result"))
    assert definitions["target_form"].value is None
    assert definitions["feature_form"].value is None


def test_stop_signals_the_worker_and_blocks_overlapping_submissions(runner, monkeypatch):
    """Stop a submitted stage between operations without terminating the notebook.

    args:
        runner: Notebook and its controlled execution functions.
        monkeypatch: Substitute a browser-mode thread with deterministic synchronization.
    returns:
        None.
    """
    app, _, _ = runner
    _, definitions = app.run()
    entered, finish = Event(), Event()
    workers = []

    def create_worker(**kwargs):
        """Track the thread to verify the stop and cleanup before leaving the test.

        args:
            kwargs: Thread target and options.
        returns:
            Worker executing the real notebook submission handler.
        """
        worker = Thread(**kwargs)
        workers.append(worker)
        return worker

    def pipeline(**parameters):
        """Wait inside a controlled operation, then reach the next pipeline stop check.

        args:
            parameters: Unused stage inputs in the controlled pipeline.
        returns:
            None; raising once the active notebook requests a stop.
        """
        entered.set()
        assert finish.wait(3)
        check_stop()
        pytest.fail("The worker continued after the stop request")

    monkeypatch.setattr("marimo.Thread", create_worker)
    monkeypatch.setattr("marimo.app_meta", lambda: SimpleNamespace(mode="run"))
    start = definitions["start_stage"]
    report = definitions["set_collection_outcome"]
    start(pipeline, "collect_cases", {}, ("Local", "saos_datasets"), report)
    try:
        assert entered.wait(3)
        with pytest.raises(RuntimeError, match="current run"):
            start(pipeline, "find_targets", {}, ("Local", "saos_datasets"), report)
        definitions["request_stop"](None)
        assert definitions["get_run_status"]().startswith("Stopping")
    finally:
        finish.set()
        workers[0].join(3)
    assert not workers[0].is_alive()
    assert definitions["get_run_status"]() is None
    result, error, status = definitions["get_collection_outcome"]()
    assert result is error is None
    assert status.startswith("Stopped.") and "Collection ID" in status
    check_stop()  # A later invocation is not bound to the stopped run.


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
    for stage in ("collection", "target", "feature"):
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


def test_resume_form_forwards_id_and_does_not_prefill_an_incomplete_output(runner):
    """Keep the collection ID in the runner without treating partial data as complete.

    args:
        runner: Notebook and controlled pipeline calls.
    returns:
        None.
    """
    app, calls, _ = runner
    resume_id = str(uuid4())
    form = SimpleNamespace(value={
        "start_date": date(2020, 1, 1), "end_date": date(2020, 12, 31), "phrases": "zadośćuczynienie",
        "max_records": 4, "timeout": 30.0, "drop_rejected": False, "resume_id": f" {resume_id} ",
    })
    outputs, definitions = app.run(defs={
        "collection_form": form, "collection_directory": ("Local", "saos_datasets"),
    })
    assert [stage for stage, _ in calls] == ["collect_cases"]
    assert calls[0][1]["resume_id"] == resume_id
    assert definitions["collection_result"]["collection_id"] == resume_id
    assert definitions["target_form"].element.value["artifact_id"] is None
    assert "Incomplete collection: 1" in "".join(getattr(output, "text", "") for output in outputs)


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
    _, definitions = app.run(defs={form_name: form, form_name.replace("_form", "_directory"): ("Local", "saos_datasets")})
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
