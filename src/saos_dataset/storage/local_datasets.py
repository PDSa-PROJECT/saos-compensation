"""Local-only Parquet discovery and reads for interactive notebooks."""

from datetime import datetime, timezone
from pathlib import Path

import pyarrow.parquet as pq


def local_path(location, *, base=None):
    """Resolve an explicitly local path without accepting remote URIs.

    args:
        location: Local path supplied by a caller.
        base: Optional base directory for relative paths.
    returns:
        Absolute local path.
    """
    if '://' in str(location):
        raise ValueError('Choose a local path. Download S3 files before opening them.')
    path = Path(location).expanduser()
    return (Path(base) / path if base is not None else path).resolve()


def dataset_locations(directory):
    """List complete local Parquet files with their modification times.

    args:
        directory: Local directory root.
    returns:
        Pairs of absolute filenames and UTC modification timestamps.
    """
    root = local_path(directory)
    if not root.is_dir():
        raise ValueError(f'Dataset directory does not exist: {root}')
    return [(str(file), datetime.fromtimestamp(file.stat().st_mtime, timezone.utc))
            for file in sorted(root.rglob('*.parquet')) if file.is_file()]


def dataset_footer(location):
    """Read a local Parquet footer without loading judgment rows.

    args:
        location: Exact local Parquet path.
    returns:
        Parquet file metadata.
    """
    return pq.read_metadata(local_path(location))


def scan_dataset(location):
    """Create a lazy scan that can read only a local file.

    args:
        location: Exact local Parquet path.
    returns:
        Polars LazyFrame.
    """
    path = local_path(location)
    import polars as pl

    return pl.scan_parquet(path, glob=False)
