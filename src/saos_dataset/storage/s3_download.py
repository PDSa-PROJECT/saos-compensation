"""Copy one S3 Parquet object locally before exposing it to a dataset picker."""

import os
from hashlib import sha256
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile
from urllib.parse import unquote, urlsplit

from saos_dataset.storage.local_datasets import dataset_footer, local_path


def download_s3_parquet(uri, directory, *, client=None):
    """Download and validate one file without replacing an existing local copy.

    args:
        uri: Exact s3://bucket/key.parquet URI, not a bucket or prefix.
        directory: Local dataset root.
        client: Optional boto3-compatible client for controlled execution.
    returns:
        Completed local Parquet path.
    """
    source = urlsplit(uri.strip())
    key = unquote(source.path.removeprefix('/'))
    if (source.scheme != 's3' or not source.netloc or source.query or source.fragment
            or not key.endswith('.parquet') or '\x00' in key):
        raise ValueError('Enter an exact s3://bucket/key.parquet object URI.')
    # Distinct S3 objects may share a basename; preserve it for report version matching.
    identity = sha256(f'{source.netloc}/{key}'.encode()).hexdigest()
    target = local_path(directory) / 's3-downloads' / identity / PurePosixPath(key).name
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        dataset_footer(target)
        return target
    if client is None:
        try:
            import boto3
        except ImportError as error:
            raise ValueError('Install the s3 dependency group to download S3 objects.') from error
        client = boto3.client('s3')
    with NamedTemporaryFile(dir=target.parent, suffix='.part', delete=False) as pending:
        temporary = Path(pending.name)
    try:
        client.download_file(source.netloc, key, str(temporary))
        dataset_footer(temporary)
        try:
            os.link(temporary, target)
        except FileExistsError:
            dataset_footer(target)
    finally:
        temporary.unlink(missing_ok=True)
    return target
