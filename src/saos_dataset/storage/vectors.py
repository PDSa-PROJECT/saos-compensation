"""Atomic persistence of reusable text vectors, keyed without storing source texts."""

from io import BytesIO
from pathlib import Path

import numpy as np

from .files import write_bytes


def load_vectors(path):
    """Read saved vectors, treating a missing file as an empty cache.

    args:
        path: Vector file for one encoder identity.

    returns:
        Mapping from text digest to its float32 vector.
    """
    path = Path(path)
    if not path.exists():
        return {}
    with np.load(path, allow_pickle=False) as saved:
        return dict(zip(saved["keys"].tolist(), saved["vectors"]))


def save_vectors(path, vectors):
    """Replace the vector file without exposing a partial write.

    args:
        path: Vector file for one encoder identity.
        vectors: Nonempty mapping from text digest to an equally sized vector.

    returns:
        None.
    """
    content = BytesIO()
    np.savez(content, keys=np.array(list(vectors)), vectors=np.stack(list(vectors.values())))
    write_bytes(path, content.getvalue())
