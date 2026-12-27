"""Text embeddings that reuse vectors saved by earlier runs."""

import hashlib
import json
from pathlib import Path

import numpy as np

from saos_dataset.storage.vectors import load_vectors, save_vectors
from .encoding import create_embeddings


def embed_texts(texts, settings, *, vector_cache=None, cache_dir="embedding_weights"):
    """Embed each distinct text once, optionally reusing vectors from disk.

    args:
        texts: Nonempty list of nonblank strings.
        settings: Encoder settings accepted by create_embeddings.
        vector_cache: Directory for saved vectors; None keeps nothing on disk.
        cache_dir: Encoder weight cache.

    returns:
        Float32 NumPy matrix aligned with texts.
    """
    digests = [hashlib.sha256(text.encode("utf-8")).hexdigest() for text in texts]
    # Device and batch size affect speed, not the meaning of a vector.
    identity = json.dumps({key: settings[key] for key in ("model", "revision", "max_length")}, sort_keys=True)
    path = None if vector_cache is None else (
        Path(vector_cache) / f"{hashlib.sha256(identity.encode('utf-8')).hexdigest()}.npz"
    )
    vectors = {} if path is None else load_vectors(path)
    missing = {digest: text for digest, text in zip(digests, texts) if digest not in vectors}
    if missing:
        created = create_embeddings(list(missing.values()), settings, cache_dir=cache_dir).cpu().numpy()
        vectors.update(zip(missing, created))
        if path is not None:
            save_vectors(path, vectors)
    return np.stack([vectors[digest] for digest in digests])
