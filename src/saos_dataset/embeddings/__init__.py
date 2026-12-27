"""Sentence encoding and target matching."""

from .cached import embed_texts
from .encoding import create_embeddings

__all__ = ["create_embeddings", "embed_texts"]
