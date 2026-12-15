"""Basic coverage for settings sources, model overrides and checkpoint compatibility."""

from pathlib import Path

import pytest
import yaml

from saos_dataset.extraction.model.configuration import load_config, read_config
from saos_dataset.settings import RuntimeSettings


def test_source_precedence(config_directory, monkeypatch):
    """Prefer CLI over environment, dotenv and YAML, in that order.

    args:
        config_directory: Editable acquisition YAML directory.
        monkeypatch: Scoped environment overrides.

    returns:
        None.
    """
    path = config_directory / "process.yaml"
    api = {**read_config(path), "timeout": 5}
    path.write_text(yaml.safe_dump(api))
    assert load_config(config_directory)["processing"]["timeout"] == 5
    Path(RuntimeSettings.model_config["env_file"]).write_text(
        "PROCESSING_TIMEOUT=40\nPROCESSING_DEBUG=false\n"
    )
    assert load_config(config_directory)["processing"]["timeout"] == 40
    assert load_config(config_directory)["processing"]["debug"] is False
    monkeypatch.setenv("PROCESSING_TIMEOUT", "60")
    assert load_config(config_directory)["processing"]["timeout"] == 60
    assert load_config(config_directory, {"timeout": 80})["processing"]["timeout"] == 80


def test_model_overrides(config_directory, monkeypatch):
    """Override both models and require a revision for a changed embedding model.

    args:
        config_directory: Explicit YAML directory.
        monkeypatch: Scoped model/revision overrides.

    returns:
        None.
    """
    monkeypatch.setenv("BASAL_MODEL", "Remek/basal-2.0-mini")
    monkeypatch.setenv("EMBEDDING_MODEL", "example/encoder")
    with pytest.raises(ValueError, match="EMBEDDING_REVISION"):
        load_config(config_directory)
    monkeypatch.setenv("EMBEDDING_REVISION", "pinned-example")
    config = load_config(config_directory)
    assert config["system_one"]["model"] == "Remek/basal-2.0-mini"
    assert config["embedding"]["model"] == "example/encoder"
    assert config["embedding"]["revision"] == "pinned-example"


def test_s3_model_location_precedence(config_directory, monkeypatch):
    """Resolve S3 model roots from YAML and environment without real bucket names.

    args:
        config_directory: Editable processing configuration.
        monkeypatch: Scoped model-root override.
    returns:
        None.
    """
    path = config_directory / "basal.yaml"
    values = {**read_config(path), "s3_uri": "s3://example-models/yaml"}
    path.write_text(yaml.safe_dump(values))
    assert load_config(config_directory)["system_one"]["s3_uri"] == values["s3_uri"]
    monkeypatch.setenv("BASAL_S3_URI", "s3://example-models/environment")
    assert load_config(config_directory)["system_one"]["s3_uri"].endswith("/environment")
    monkeypatch.setenv("BASAL_S3_URI", "https://example.com/model")
    with pytest.raises(ValueError, match="s3_uri"):
        load_config(config_directory)


def test_invalid_runtime_value(config_directory, monkeypatch):
    """Reject malformed environment values before acquisition starts.

    args:
        config_directory: Explicit YAML directory.
        monkeypatch: Scoped environment overrides.

    returns:
        None.
    """
    monkeypatch.setenv("PROCESSING_TIMEOUT", "invalid")
    with pytest.raises(ValueError):
        load_config(config_directory)


def test_example_env_preserves_defaults(project_root):
    """Keep the example dotenv equivalent to built-in runtime defaults.

    args:
        project_root: Repository root containing the non-secret example.

    returns:
        None.
    """
    assert RuntimeSettings(_env_file=project_root / ".env.example").model_dump() == (
        RuntimeSettings(_env_file=None).model_dump()
    )


def test_checkpoint_compatibility(config_directory, monkeypatch, output_root):
    """Allow operational changes but reject a different model/device signature.

    args:
        config_directory: Explicit YAML directory.
        monkeypatch: Scoped checkpoint root and environment overrides.
        output_root: Isolated raw snapshot and processing output root.

    returns:
        None.
    """
    from saos_dataset.storage import checkpoints

    overrides = {"output_path": "dataset"}
    config = load_config(config_directory, overrides)
    legacy_config = {key: value for key, value in config.items() if key != "paths"}
    checkpoint = checkpoints.load_checkpoint(legacy_config)
    checkpoints.save_checkpoint(output_root / "dataset", checkpoint)
    monkeypatch.setenv("PROCESSING_TIMEOUT", "99")
    monkeypatch.setenv("PROCESSING_DEBUG", "false")
    monkeypatch.setenv("MODEL_CACHE_PATH", str(output_root / "other-model-cache"))
    monkeypatch.setenv("ENCODER_CACHE_PATH", str(output_root / "other-encoder-cache"))
    monkeypatch.setenv("LOCALITIES_PATH", str(output_root / "other-localities"))
    assert checkpoints.load_checkpoint(load_config(config_directory, overrides)) == checkpoint
    device = "cpu" if config["system_one"]["device"] != "cpu" else "mps"
    monkeypatch.setenv("BASAL_DEVICE", device)
    with pytest.raises(ValueError, match="Extraction settings changed"):
        checkpoints.load_checkpoint(load_config(config_directory, overrides))


def test_paths_are_supplied_without_checkout_discovery(config_directory, tmp_path, monkeypatch):
    """Load explicit config and runtime cache paths from an unrelated launch directory.

    args:
        config_directory: Explicit processing YAML directory.
        tmp_path: Isolated filesystem location.
        monkeypatch: Scoped working-directory and dotenv configuration.

    returns:
        None.
    """
    working = tmp_path / "launch"
    working.mkdir()
    monkeypatch.chdir(working)
    monkeypatch.setitem(RuntimeSettings.model_config, "env_file", ".env")
    (working / ".env").write_text(
        "MODEL_CACHE_PATH=cache/basal\nENCODER_CACHE_PATH=cache/encoder\n"
        "LOCALITIES_PATH=cache/localities\n"
    )
    config = load_config(config_directory)
    assert config["paths"] == {
        "model_cache_path": "cache/basal",
        "encoder_cache_path": "cache/encoder",
        "localities_path": "cache/localities",
    }
    with pytest.raises(FileNotFoundError):
        load_config()
    monkeypatch.setenv("ENCODER_CACHE_PATH", " ")
    with pytest.raises(ValueError):
        load_config(config_directory)
