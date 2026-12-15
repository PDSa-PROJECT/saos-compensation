"""Download immutable, checksum-verified Basal snapshots without public model hubs."""

import fnmatch
import hashlib
import json
import re
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

from saos_dataset.extraction.model.prompts import MODEL_FILES


def validate_manifest(payload, model):
    """Validate snapshot identity and root-level model files before any writes.

    args:
        payload: Decoded S3 manifest JSON.
        model: Selected model identifier and pinned revision.
    returns:
        Mapping of safe filenames to expected SHA-256 digests.
    """
    if (not isinstance(payload, dict) or set(payload) != {"model", "revision", "files"}
            or payload["model"] != model["model"] or payload["revision"] != model["revision"]):
        raise ValueError("S3 manifest does not match the selected model and pinned revision")
    files = payload["files"]
    if not isinstance(files, dict) or not files:
        raise ValueError("S3 model manifest must contain files")
    for name, digest in files.items():
        if (not isinstance(name, str) or "/" in name or "\\" in name
                or not any(fnmatch.fnmatchcase(name, pattern) for pattern in MODEL_FILES)
                or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)):
            raise ValueError("S3 model manifest contains an invalid filename or SHA-256")
    if (not {"config.json", "basal.json", "tokenizer_config.json"} <= files.keys()
            or not {"tokenizer.json", "tokenizer.model"}.intersection(files)
            or not any(name.endswith(".safetensors") for name in files)):
        raise ValueError("S3 model manifest is missing model, tokenizer or Basal files")
    return files


def file_digest(path):
    """Hash a model file without loading weights into memory.

    args:
        path: Local regular file to inspect.
    returns:
        SHA-256 hexadecimal digest.
    """
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def download_file(client, bucket, key, destination, digest):
    """Publish a downloaded file atomically only after checksum verification.

    args:
        client: Shared S3 client.
        bucket: Source bucket name.
        key: Exact source object key.
        destination: Local file destination.
        digest: Expected SHA-256 digest.
    returns:
        None.
    """
    temporary = None
    try:
        with closing(client.get_object(Bucket=bucket, Key=key)["Body"]) as body:
            with NamedTemporaryFile(dir=destination.parent, delete=False) as stream:
                temporary = Path(stream.name)
                for chunk in body.iter_chunks(chunk_size=1024 * 1024):
                    stream.write(chunk)
        if file_digest(temporary) != digest:
            raise ValueError(f"S3 model checksum mismatch: {destination.name}")
        temporary.replace(destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def load_snapshot(model, cache):
    """Fetch a manifest and prepare a verified local model directory from S3.

    args:
        model: Effective settings including S3 root, model name and pinned revision.
        cache: External model cache directory; historical caches remain intact.
    returns:
        Absolute local model directory for Basal's in-process engine.
    """
    try:
        import boto3
        from botocore.config import Config
    except ImportError as error:
        raise RuntimeError("Basal S3 loading requires the s3 dependency group") from error

    uri = urlsplit(model["s3_uri"])
    prefix = "/".join(part for part in (
        uri.path.strip("/"), model["model"], model["revision"]
    ) if part)
    with closing(boto3.client("s3", config=Config(
        connect_timeout=10, read_timeout=60, retries={"total_max_attempts": 1},
    ))) as client:
        with closing(client.get_object(Bucket=uri.netloc, Key=f"{prefix}/manifest.json")["Body"]) as body:
            manifest = body.read(1024 * 1024 + 1)
        if len(manifest) > 1024 * 1024:
            raise ValueError("S3 model manifest exceeds 1 MiB")
        files = validate_manifest(json.loads(manifest), model)
        identity = hashlib.sha256(manifest).hexdigest()
        directory = Path(cache).resolve() / "s3" / identity
        directory.mkdir(parents=True, exist_ok=True)
        for name, digest in files.items():
            destination = directory / name
            if destination.is_symlink():
                raise ValueError(f"Model cache file must not be a symlink: {name}")
            if not destination.is_file() or file_digest(destination) != digest:
                download_file(client, uri.netloc, f"{prefix}/{name}", destination, digest)
        index = directory / "model.safetensors.index.json"
        if index.exists():
            shards = json.loads(index.read_text())["weight_map"].values()
            if not set(shards) <= files.keys():
                raise ValueError("S3 model manifest is missing indexed weight shards")
    return str(directory)
