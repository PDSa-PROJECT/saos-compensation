"""Reuse of saved text vectors without loading a real encoder."""

import numpy as np
import pytest
import torch

from saos_dataset.embeddings import cached, embed_texts

SETTINGS = {"model": "test", "revision": "pinned", "device": "cpu", "batch_size": 2, "max_length": 128}


@pytest.fixture
def encoded(monkeypatch):
    """Replace the encoder and record the texts it receives.

    args:
        monkeypatch: Scoped encoder replacement.

    returns:
        List of encoded batches.
    """
    batches = []

    def encode(texts, settings, *, cache_dir):
        """Return length-based vectors.

        args:
            texts: Texts absent from the cache.
            settings: Encoder settings.
            cache_dir: Weight cache.

        returns:
            Controlled float32 tensor.
        """
        batches.append(texts)
        return torch.tensor([[len(text), 1] for text in texts], dtype=torch.float32)

    monkeypatch.setattr(cached, "create_embeddings", encode)
    return batches


def test_saved_vectors_are_reused_per_encoder_identity(encoded, tmp_path):
    """Encode only new texts and separate vectors of different models.

    args:
        encoded: Recorded encoder batches.
        tmp_path: Vector cache directory.

    returns:
        None.
    """
    first = embed_texts(["ab", "abc", "ab"], SETTINGS, vector_cache=tmp_path)
    np.testing.assert_array_equal(first, [[2, 1], [3, 1], [2, 1]])
    second = embed_texts(["abcd", "abc"], {**SETTINGS, "device": "cuda", "batch_size": 9}, vector_cache=tmp_path)
    np.testing.assert_array_equal(second, [[4, 1], [3, 1]])
    assert encoded == [["ab", "abc"], ["abcd"]]
    embed_texts(["ab"], {**SETTINGS, "revision": "other"}, vector_cache=tmp_path)
    assert encoded[-1] == ["ab"] and len(list(tmp_path.iterdir())) == 2


def test_nothing_is_saved_without_a_vector_cache(encoded, tmp_path, monkeypatch):
    """Keep user-supplied texts off disk unless a cache is requested.

    args:
        encoded: Recorded encoder batches.
        tmp_path: Isolated working directory.
        monkeypatch: Scoped working-directory change.

    returns:
        None.
    """
    monkeypatch.chdir(tmp_path)
    embed_texts(["ab"], SETTINGS)
    embed_texts(["ab"], SETTINGS)
    assert len(encoded) == 2 and not list(tmp_path.iterdir())
