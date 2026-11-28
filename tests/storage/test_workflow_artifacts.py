"""Managed Parquet publication and reference-only artifact loading."""

from types import SimpleNamespace
from pathlib import Path
from contextlib import nullcontext
from importlib import import_module
import json
import subprocess
from uuid import uuid4

import pytest
import pyarrow.parquet as pq

from saos_workflows import artifacts
from saos_workflows.artifacts import ParquetArtifact, ParquetMaterializer
from saos_dataset.storage.parquet import SCHEMA, read_rows, write_rows
from saos_dataset.extraction.model.configuration import load_config


@pytest.mark.parametrize("metadata", [None, {"metadata_version": 1, "stage": "collect_cases"}])
def test_materializer_publishes_bytes_and_loads_only_reference(tmp_path, metadata):
    """Keep a durable managed copy and avoid table reads during resolution.

    args:
        tmp_path: Isolated staging and managed file locations.
        metadata: Optional provenance, including legacy files without metadata.
    returns:
        None.
    """
    source = tmp_path / "staging.parquet"
    write_rows(source, [], metadata=metadata)
    original = source.read_bytes()
    destination = tmp_path / "artifact"
    destination.mkdir()
    store = SimpleNamespace(exists=lambda uri: Path(uri).exists(), open=open)
    materializer = ParquetMaterializer(str(destination), artifact_store=store)
    materializer.save(ParquetArtifact(str(source)))
    source.unlink()
    reference = materializer.load(ParquetArtifact)
    assert reference.uri == str(destination / "data.parquet")
    assert (destination / "data.parquet").read_bytes() == original
    assert read_rows(reference.uri) == []
    schema = pq.read_schema(reference.uri)
    assert schema.equals(SCHEMA, check_metadata=False)
    if metadata is not None:
        assert json.loads(schema.metadata[b"saos.provenance"]) == metadata
    with open(reference.uri, "rb") as stream:
        assert read_rows(stream) == []
    with pytest.raises(FileExistsError):
        materializer.save(reference)


def test_materializer_resolves_s3_uri_without_opening_data():
    """Use the configured store for URI existence without downloading a table.

    args:
        None.
    returns:
        None.
    """
    checked = []
    store = SimpleNamespace(exists=lambda uri: checked.append(uri) or True)
    materializer = ParquetMaterializer("s3://bucket/version", artifact_store=store)
    reference = materializer.load(ParquetArtifact)
    assert reference.uri == "s3://bucket/version/data.parquet"
    assert checked == [reference.uri]


def test_missing_managed_file_fails():
    """Surface a missing stored object instead of returning a dangling reference.

    args:
        None.
    returns:
        None.
    """
    store = SimpleNamespace(exists=lambda uri: False)
    with pytest.raises(FileNotFoundError):
        ParquetMaterializer("missing", artifact_store=store).load(ParquetArtifact)


@pytest.mark.parametrize("stage", ["collect_cases", "find_targets", "extract_features"])
def test_stage_saves_effective_provenance(tmp_path, monkeypatch, stage):
    """Persist stage inputs and effective settings without serializing the environment.

    args:
        tmp_path: Isolated staged output directory.
        monkeypatch: Controlled services, settings and ZenML step context.
        stage: Real step entrypoint to execute without network or model calls.
    returns:
        None.
    """
    module = import_module(f"saos_workflows.pipelines.{stage}")
    upstream_id = uuid4()
    inputs = {} if stage == "collect_cases" else {"cases": [SimpleNamespace(id=upstream_id)]}
    materializer = SimpleNamespace(get_temporary_directory=lambda **kwargs: nullcontext(str(tmp_path)))
    context = SimpleNamespace(inputs=inputs, get_output_materializer=lambda: materializer)
    monkeypatch.setattr(artifacts, "get_step_context", lambda: context)
    monkeypatch.setenv("EMBEDDING_BATCH_SIZE", "7")
    monkeypatch.setenv("PROCESSING_DEBUG", "true")
    monkeypatch.setenv("UNRELATED_API_TOKEN", "must-not-be-saved")
    monkeypatch.setenv("DOCKER_IMAGE_TAG", "saos-processing:test")

    async def extracted_rows(*args):
        """Return controlled rows without invoking inference.

        args:
            args: Unused stage inputs.
        returns:
            Empty judgment rows.
        """
        return []

    if stage == "collect_cases":
        parameters = {
            "start_date": "2020-01-01", "end_date": "2020-12-31",
            "phrases": ["zadośćuczynienie", "odszkodowanie"],
            "selected_phrases": ["zadośćuczynienie"], "max_records": 4, "timeout": 12.0,
            "drop_rejected": False,
        }
        monkeypatch.setattr(module, "collect_case_rows", lambda *args: [])
        reference = module.collect_cases_step.entrypoint(**parameters)
        parameters.pop("timeout")
    else:
        config = load_config()
        config["unrelated_secret"] = "must-not-be-saved"
        config["paths"] = {key: "/local-only-cache" for key in config["paths"]}
        config["processing"]["input_path"] = "/local-only-input"
        config["processing"]["output_path"] = "/local-only-output"
        monkeypatch.setattr(module, "load_config", lambda directory: config)
        monkeypatch.setattr(module, "read_artifact", lambda artifact: [])
        helper = "find_target_rows" if stage == "find_targets" else "extract_with_worker"
        monkeypatch.setattr(module, helper, extracted_rows)
        parameters = {"max_rows": None, "drop_rejected": False}
        reference = getattr(module, f"{stage}_step").entrypoint(
            ParquetArtifact("unused"), config_dir="/local-only-config",
        )

    schema = pq.read_schema(reference.uri)
    provenance = json.loads(schema.metadata[b"saos.provenance"])
    assert schema.equals(SCHEMA, check_metadata=False)
    assert read_rows(reference.uri) == []
    assert provenance["metadata_version"] == 2
    assert provenance["implementation"] == {"docker_image_tag": "saos-processing:test"}
    assert provenance["stage"] == stage
    assert provenance["parameters"] == parameters
    assert "must-not-be-saved" not in json.dumps(provenance)
    assert "/local-only" not in json.dumps(provenance)
    if stage == "collect_cases":
        assert provenance["upstream_artifact_ids"] == {}
        assert provenance["extraction_settings"] is None
    else:
        assert provenance["upstream_artifact_ids"] == {"cases": [str(upstream_id)]}
        settings = provenance["extraction_settings"]
        assert settings["embedding"]["batch_size"] == 7
        assert settings["processing"]["debug"] is True
        assert settings["system_one"]["revision"] == config["system_one"]["revision"]
        assert settings["target_patterns"] == config["target_patterns"]
        assert "paths" not in settings
        assert "input_path" not in settings["processing"]
        assert settings["processing"] == {"debug": True}
        expected = {key: value for key, value in config.items()
                    if key not in {"paths", "processing", "unrelated_secret"}}
        assert settings == {**expected, "processing": {"debug": True}}


def test_execution_identity_prefers_supplied_image_tag(tmp_path, monkeypatch):
    """Prefer the runtime image tag without invoking Git inside a container.

    args:
        tmp_path: Isolated dotenv directory.
        monkeypatch: Controlled environment and forbidden Git call.
    returns:
        None.
    """
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("DOCKER_IMAGE_TAG=saos:dotenv\n")
    monkeypatch.setenv("DOCKER_IMAGE_TAG", "saos:runtime")

    def unexpected_git(*args, **kwargs):
        """Reject unnecessary Git discovery when an image identity is available.

        args:
            args: Unexpected subprocess arguments.
            kwargs: Unexpected subprocess options.
        returns:
            None; fails the test.
        """
        pytest.fail("Git must not be called when an image tag is provided")

    monkeypatch.setattr(artifacts.subprocess, "run", unexpected_git)
    assert artifacts.execution_identity() == {"docker_image_tag": "saos:runtime"}
    monkeypatch.delenv("DOCKER_IMAGE_TAG")
    assert artifacts.execution_identity() == {"docker_image_tag": "saos:dotenv"}


def test_execution_identity_falls_back_to_full_commit(tmp_path, monkeypatch):
    """Record the checkout SHA without embedding its filesystem location.

    args:
        tmp_path: Directory without dotenv overrides.
        monkeypatch: Controlled environment and Git response.
    returns:
        None.
    """
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("DOCKER_IMAGE_TAG", raising=False)
    sha = "a" * 40

    def git_run(command, **kwargs):
        """Verify bounded read-only Git discovery and return a full SHA.

        args:
            command: Git command to execute.
            kwargs: Subprocess execution options.
        returns:
            Successful Git response.
        """
        assert command == ["git", "rev-parse", "--verify", "HEAD"]
        assert kwargs == {"check": True, "capture_output": True, "text": True, "timeout": 10}
        return subprocess.CompletedProcess(command, 0, stdout=sha + "\n")

    monkeypatch.setattr(artifacts.subprocess, "run", git_run)
    assert artifacts.execution_identity() == {"git_commit_sha": sha}


@pytest.mark.parametrize("error", [FileNotFoundError(), subprocess.CalledProcessError(128, "git")])
def test_missing_execution_identity_is_explicit(tmp_path, monkeypatch, error):
    """Reject unavailable code identity instead of publishing misleading provenance.

    args:
        tmp_path: Directory without dotenv overrides.
        monkeypatch: Controlled environment and Git failure.
        error: Missing Git executable or checkout failure.
    returns:
        None.
    """
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("DOCKER_IMAGE_TAG", raising=False)

    def fail(*args, **kwargs):
        """Simulate unavailable Git identity.

        args:
            args: Unused command arguments.
            kwargs: Unused subprocess options.
        returns:
            None; raises the controlled failure.
        """
        raise error

    monkeypatch.setattr(artifacts.subprocess, "run", fail)
    with pytest.raises(RuntimeError, match="Cannot identify execution code"):
        artifacts.execution_identity()
