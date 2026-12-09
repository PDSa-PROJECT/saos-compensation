"""Managed Parquet publication and reference-only artifact loading."""

from types import SimpleNamespace
from pathlib import Path
from contextlib import nullcontext
from importlib import import_module
import json
from glob import glob
import subprocess
from uuid import uuid4

import pytest
import pyarrow.parquet as pq
import pyarrow as pa

from saos_workflows import artifacts
from saos_workflows.artifacts import ParquetArtifact, ParquetMaterializer
from saos_dataset.storage.parquet import LEGACY_SCHEMA, SCHEMA, read_rows, write_rows
from saos_dataset.extraction.model.configuration import load_config


def test_actual_date_bounds_and_legacy_reason_readback(tmp_path, monkeypatch):
    """Name outputs with actual row dates and normalize old reason columns on read.

    args:
        tmp_path: Isolated artifact directory.
        monkeypatch: Controlled step context and execution identity.
    returns:
        None.
    """
    rows = []
    for identifier, value in enumerate(["2020-12-01", "2020-02-03", None], start=1):
        row = dict.fromkeys(SCHEMA.names)
        row.update(saos_id=identifier, judgment_date=value,
                   selection_status="rejected", rejection_reason="Missing judgment text")
        rows.append(row)
    materializer = SimpleNamespace(get_temporary_directory=lambda **kwargs: nullcontext(str(tmp_path)))
    monkeypatch.setattr(artifacts, "get_step_context", lambda: SimpleNamespace(
        inputs={}, get_output_materializer=lambda: materializer,
    ))
    monkeypatch.setattr(artifacts, "execution_identity", lambda: {"git_commit_sha": "a" * 40})
    reference = artifacts.write_artifact(rows, stage="find_targets", parameters={})
    assert reference.uri.endswith("_local_find_targets_2020-02-03_to_2020-12-01.parquet")
    table = pq.read_table(reference.uri)
    metadata = json.loads(table.schema.metadata[b"saos.provenance"])
    assert metadata["judgment_date_range"] == {"start_date": "2020-02-03", "end_date": "2020-12-01"}
    assert read_rows(reference.uri) == rows
    legacy = tmp_path / "legacy.parquet"
    old_rows = []
    for row in rows:
        old = dict.fromkeys(LEGACY_SCHEMA.names)
        old.update(saos_id=row["saos_id"], source_json=json.dumps({"data": {
            "id": row["saos_id"], "judgmentDate": row["judgment_date"],
        }}), selection_status="rejected", selection_reason="Missing judgment text")
        old_rows.append(old)
    pq.write_table(pa.Table.from_pylist(old_rows, schema=LEGACY_SCHEMA), legacy)
    assert read_rows(legacy) == rows


@pytest.mark.parametrize("metadata", [None, {"metadata_version": 1, "stage": "collect_cases"}])
def test_materializer_publishes_bytes_and_loads_only_reference(tmp_path, metadata):
    """Keep a durable managed copy and avoid table reads during resolution.

    args:
        tmp_path: Isolated staging and managed file locations.
        metadata: Optional provenance, including legacy files without metadata.
    returns:
        None.
    """
    source = tmp_path / "2026-11-29_12-00-00Z_local_collect_cases.parquet"
    write_rows(source, [], metadata=metadata)
    original = source.read_bytes()
    destination = tmp_path / "artifact"
    destination.mkdir()
    store = SimpleNamespace(exists=lambda uri: Path(uri).exists(), open=open, glob=glob)
    materializer = ParquetMaterializer(str(destination), artifact_store=store)
    materializer.save(ParquetArtifact(str(source)))
    source.unlink()
    reference = materializer.load(ParquetArtifact)
    assert reference.uri == str(destination / source.name)
    assert (destination / source.name).read_bytes() == original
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


def test_upstream_read_uses_the_producing_store(tmp_path, monkeypatch):
    """Read an S3 reference by its registered store, independent of output configuration.

    args:
        tmp_path: Fixture Parquet file location.
        monkeypatch: Controlled upstream version and store resolution.
    returns:
        None.
    """
    path = tmp_path / "data.parquet"
    write_rows(path, [])
    reference = ParquetArtifact("s3://fixture/input/data.parquet")
    store_id = uuid4()
    monkeypatch.setattr(artifacts, "get_step_context", lambda: SimpleNamespace(
        inputs={"cases": [SimpleNamespace(artifact_store_id=store_id)]},
    ))

    def load_store(identifier):
        """Check the exact originating artifact-store ID.

        args:
            identifier: Store ID selected from the upstream artifact.
        returns:
            Store with a controlled seekable input.
        """
        assert identifier == store_id
        return SimpleNamespace(open=open_file)

    def open_file(uri, mode):
        """Open the fixture for the expected S3 reference.

        args:
            uri: Version's Parquet URI.
            mode: Binary read mode.
        returns:
            Local file stream representing S3 data.
        """
        assert uri == reference.uri and mode == "rb"
        return path.open(mode)

    monkeypatch.setattr(artifacts, "load_artifact_store", load_store)
    assert artifacts.read_artifact(reference) == []


def test_missing_managed_file_fails():
    """Surface a missing stored object instead of returning a dangling reference.

    args:
        None.
    returns:
        None.
    """
    store = SimpleNamespace(exists=lambda uri: False, glob=lambda pattern: [])
    with pytest.raises(FileNotFoundError):
        ParquetMaterializer("missing", artifact_store=store).load(ParquetArtifact)


@pytest.mark.parametrize("count", [1, 2])
def test_named_remote_reference_requires_one_file(count):
    """Resolve named remote outputs without table reads and reject ambiguity.

    args:
        count: Number of files reported in one managed output directory.
    returns:
        None.
    """
    files = [f"s3://bucket/run/2026-11-29_12-00-0{index}Z_s3_find_targets.parquet" for index in range(count)]
    store = SimpleNamespace(exists=lambda uri: False, glob=lambda pattern: files)
    materializer = ParquetMaterializer("s3://bucket/run", artifact_store=store)
    if count == 1:
        assert materializer.load(ParquetArtifact).uri == files[0]
    else:
        with pytest.raises(ValueError, match="Expected one Parquet file"):
            materializer.load(ParquetArtifact)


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
    monkeypatch.setattr(artifacts.subprocess, "run", lambda command, **kwargs: subprocess.CompletedProcess(
        command, 0, stdout="a" * 40 if "--verify" in command else "feature/test",
    ))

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
        materializer.artifact_store = SimpleNamespace(path=str(tmp_path), open=open)
        output_metadata = {}
        context.add_output_metadata = output_metadata.update
        monkeypatch.setattr(module, "get_step_context", lambda: context)
        monkeypatch.setattr(module, "collect_case_rows", lambda *args, **kwargs: [])
        reference = module.collect_cases_step.entrypoint(**parameters)
        parameters.pop("timeout")
        assert output_metadata["failed_judgments"] == 0
        assert output_metadata["collection_id"]
        parameters.update(output_metadata)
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
    assert Path(reference.uri).name.endswith(f"Z_local_{stage}_dates_unknown.parquet")
    assert provenance["judgment_date_range"] == {"start_date": None, "end_date": None}
    assert provenance["storage_type"] == "local"
    assert provenance["created_at"].endswith("+00:00")
    assert schema.equals(SCHEMA, check_metadata=False)
    assert read_rows(reference.uri) == []
    assert provenance["metadata_version"] == 2
    assert provenance["implementation"] == {
        "docker_image_tag": "saos-processing:test", "git_commit_sha": "a" * 40, "git_branch": "feature/test",
    }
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


def test_execution_identity_keeps_image_without_git(tmp_path, monkeypatch):
    """Retain the runtime image tag when a container has no Git executable.

    args:
        tmp_path: Isolated dotenv directory.
        monkeypatch: Controlled environment and unavailable Git.
    returns:
        None.
    """
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("DOCKER_IMAGE_TAG=saos:dotenv\n")
    monkeypatch.setenv("DOCKER_IMAGE_TAG", "saos:runtime")

    def unavailable_git(*args, **kwargs):
        """Simulate a container without Git metadata support.

        args:
            args: Unexpected subprocess arguments.
            kwargs: Unexpected subprocess options.
        returns:
            None; raises a missing executable error.
        """
        raise FileNotFoundError("git")

    monkeypatch.setattr(artifacts.subprocess, "run", unavailable_git)
    assert artifacts.execution_identity() == {"docker_image_tag": "saos:runtime"}
    monkeypatch.delenv("DOCKER_IMAGE_TAG")
    assert artifacts.execution_identity() == {"docker_image_tag": "saos:dotenv"}


@pytest.mark.parametrize("tag, branch", [(None, "feature/test"), ("saos:runtime", "feature/test"), (None, "HEAD")])
def test_execution_identity_records_commit_and_branch(tmp_path, monkeypatch, tag, branch):
    """Record Git identity alongside an optional image, including detached HEAD.

    args:
        tmp_path: Directory without dotenv overrides.
        monkeypatch: Controlled environment and Git response.
        tag: Optional image identity.
        branch: Named branch or detached HEAD response.
    returns:
        None.
    """
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("DOCKER_IMAGE_TAG", raising=False)
    if tag:
        monkeypatch.setenv("DOCKER_IMAGE_TAG", tag)
    sha = "a" * 40

    def git_run(command, **kwargs):
        """Verify bounded read-only Git discovery and return a full SHA.

        args:
            command: Git command to execute.
            kwargs: Subprocess execution options.
        returns:
            Successful Git response.
        """
        assert command in (["git", "rev-parse", "--verify", "HEAD"], ["git", "rev-parse", "--abbrev-ref", "HEAD"])
        assert kwargs == {"check": True, "capture_output": True, "text": True, "timeout": 10}
        return subprocess.CompletedProcess(command, 0, stdout=(sha if "--verify" in command else branch) + "\n")

    monkeypatch.setattr(artifacts.subprocess, "run", git_run)
    expected = {"git_commit_sha": sha, "git_branch": None if branch == "HEAD" else branch}
    if tag:
        expected["docker_image_tag"] = tag
    assert artifacts.execution_identity() == expected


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
