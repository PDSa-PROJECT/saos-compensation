"""Verify S3 downloads become visible only as complete local Parquet files."""

from pathlib import Path
from shutil import copyfile
from types import SimpleNamespace

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from saos_dataset.storage.local_datasets import dataset_footer, dataset_locations, scan_dataset
from saos_dataset.storage.s3_download import download_s3_parquet


def test_download_keeps_local_copy_and_distinguishes_same_filename(tmp_path):
    """Preserve the basename and cache each exact object separately.

    args:
        tmp_path: Isolated download root.
    returns:
        None.
    """
    fixture = tmp_path / 'fixture.parquet'
    pq.write_table(pa.table({'value': [1]}), fixture)
    root = tmp_path / 'local'
    calls = []

    def download(bucket, key, destination):
        """Copy the fixture to the invisible staging path.

        args:
            bucket: Source bucket.
            key: Source object key.
            destination: Temporary local destination.
        returns:
            None.
        """
        assert not list(Path(destination).parent.glob('*.parquet'))
        calls.append((bucket, key))
        copyfile(fixture, destination)

    client = SimpleNamespace(download_file=download)
    first = download_s3_parquet('s3://example/run-a/data.parquet', root, client=client)
    second = download_s3_parquet('s3://example/run-b/data.parquet', root, client=client)
    assert first.name == second.name == 'data.parquet' and first != second
    assert download_s3_parquet('s3://example/run-a/data.parquet', root, client=client) == first
    assert calls == [('example', 'run-a/data.parquet'), ('example', 'run-b/data.parquet')]
    assert {location for location, _ in dataset_locations(root)} == {str(first), str(second)}
    assert dataset_footer(first).num_rows == 1


def test_failed_download_leaves_no_selectable_or_partial_files(tmp_path):
    """Remove incomplete staging files when Parquet validation fails.

    args:
        tmp_path: Isolated download root.
    returns:
        None.
    """
    client = SimpleNamespace(download_file=lambda bucket, key, destination: Path(destination).write_bytes(b'invalid'))
    with pytest.raises(pa.ArrowInvalid):
        download_s3_parquet('s3://example/data.parquet', tmp_path, client=client)
    assert not [path for path in tmp_path.rglob('*') if path.is_file()]


@pytest.mark.parametrize('open_dataset', [dataset_locations, dataset_footer, scan_dataset])
def test_dataset_readers_reject_remote_uris(open_dataset):
    """Never pass an S3 URI to a reader or lazy scan.

    args:
        open_dataset: Dataset reader under test.
    returns:
        None.
    """
    with pytest.raises(ValueError, match='Download S3 files'):
        open_dataset('s3://example/data.parquet')
