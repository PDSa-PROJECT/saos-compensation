"""Controlled text encoder shared by preprocessing tests."""

import hashlib

import numpy as np
import pytest

from saos_dataset.preprocessing import text_preprocessor


@pytest.fixture
def encoder(monkeypatch):
    """Replace embeddings with deterministic four-dimensional vectors.

    args:
        monkeypatch: Scoped embedding replacement.

    returns:
        List of calls with the encoded texts and effective encoder settings.
    """
    calls = []

    def encode(texts, settings, *, vector_cache, cache_dir):
        """Derive a stable vector from each text.

        args:
            texts: Present source texts.
            settings: Effective encoder settings.
            vector_cache: Requested vector cache.
            cache_dir: Encoder weight cache.

        returns:
            Float32 matrix aligned with texts.
        """
        calls.append({"texts": texts, "settings": settings, "vector_cache": vector_cache})
        return np.array([list(hashlib.sha256(text.encode()).digest()[:4]) for text in texts], dtype=np.float32) / 255

    monkeypatch.setattr(text_preprocessor, "embed_texts", encode)
    return calls


@pytest.fixture
def text_settings():
    """Provide a small text representation.

    args:
        None.

    returns:
        Independent text feature settings.
    """
    return {"model": "test", "revision": "pinned", "max_length": 128, "pca_components": 2}
