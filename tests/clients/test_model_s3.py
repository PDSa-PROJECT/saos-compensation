"""Verify S3 model integrity, interrupted downloads and isolated cache reuse."""

import hashlib
import io
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from saos_dataset.clients.basal import load_model
from saos_dataset.extraction.model.configuration import load_config


@pytest.fixture
def snapshot(monkeypatch):
    """Provide versioned S3 objects through the normal boto3 client interface.

    args:
        monkeypatch: Scoped replacement of the network client.
    returns:
        Model settings, mutable object bodies, manifest and recorded requests.
    """
    boto3 = pytest.importorskip("boto3")
    from botocore.response import StreamingBody

    monkeypatch.setenv("BASAL_S3_URI", "s3://example-models/weights")
    model = load_config()["system_one"]
    objects = {
        "config.json": b"{}", "basal.json": b"{}", "tokenizer_config.json": b"{}",
        "tokenizer.json": b"{}", "model.safetensors": b"weights",
    }
    manifest = {"model": model["model"], "revision": model["revision"], "files": {
        name: hashlib.sha256(body).hexdigest() for name, body in objects.items()
    }}
    calls = []

    def get_object(*, Bucket, Key):
        """Serve fixture bytes and enforce the expected bucket and revision prefix.

        args:
            Bucket: Requested S3 bucket.
            Key: Requested versioned object key.
        returns:
            S3-compatible streaming body.
        """
        assert Bucket == "example-models"
        prefix = f"weights/{model['model']}/{model['revision']}/"
        assert Key.startswith(prefix)
        name = Key.removeprefix(prefix)
        calls.append(name)
        body = json.dumps(manifest).encode() if name == "manifest.json" else objects[name]
        if isinstance(body, Exception):
            raise body
        return {"Body": StreamingBody(io.BytesIO(body), len(body))}

    client = Mock(get_object=get_object)
    monkeypatch.setattr(boto3, "client", Mock(return_value=client))
    return model, objects, manifest, calls


def test_verified_cache_reused_and_corruption_repaired(snapshot, tmp_path):
    """Reuse valid weights, repair corruption and preserve earlier HF caches.

    args:
        snapshot: Versioned model object fixture.
        tmp_path: Isolated local cache.
    returns:
        None.
    """
    model, objects, _, calls = snapshot
    old = tmp_path / "models--existing"
    old.mkdir()
    path = Path(load_model(model, tmp_path))
    assert (path / "model.safetensors").read_bytes() == objects["model.safetensors"]
    calls.clear()
    assert load_model(model, tmp_path) == str(path)
    assert calls == ["manifest.json"]
    (path / "model.safetensors").write_bytes(b"corrupt")
    calls.clear()
    load_model(model, tmp_path)
    assert calls == ["manifest.json", "model.safetensors"]
    assert old.is_dir()


@pytest.mark.parametrize("failure", [b"corrupt transfer", OSError("connection interrupted")])
def test_failed_download_is_not_published(snapshot, tmp_path, failure):
    """Retain verified files and resume after corruption or a transport failure.

    args:
        snapshot: Mutable S3 fixture.
        tmp_path: Local cache directory.
        failure: Invalid content or propagated network failure.
    returns:
        None.
    """
    model, objects, _, _ = snapshot
    original = objects["model.safetensors"]
    objects["model.safetensors"] = failure
    with pytest.raises((ValueError, OSError)):
        load_model(model, tmp_path)
    assert not list(tmp_path.rglob("model.safetensors"))
    assert {path.name for path in tmp_path.rglob("*") if path.is_file()} <= set(objects)
    objects["model.safetensors"] = original
    assert (Path(load_model(model, tmp_path)) / "model.safetensors").read_bytes() == original


@pytest.mark.parametrize("invalid", ["identity", "traversal", "missing", "shards"])
def test_invalid_snapshot_rejected(snapshot, tmp_path, invalid):
    """Reject mismatched identities, unsafe names and incomplete snapshots.

    args:
        snapshot: Mutable S3 fixture.
        tmp_path: Local cache directory.
        invalid: Manifest defect to inject.
    returns:
        None.
    """
    model, objects, manifest, _ = snapshot
    if invalid == "identity":
        manifest["revision"] = "wrong"
    elif invalid == "traversal":
        manifest["files"]["../config.json"] = "0" * 64
    elif invalid == "missing":
        del manifest["files"]["tokenizer.json"]
    else:
        name = "model.safetensors.index.json"
        objects[name] = json.dumps({"weight_map": {"layer": "missing.safetensors"}}).encode()
        manifest["files"][name] = hashlib.sha256(objects[name]).hexdigest()
    with pytest.raises(ValueError):
        load_model(model, tmp_path)
