"""Embedding blocks for text predictors, with optional fitted dimension reduction."""

import numpy as np
from sklearn.base import BaseEstimator
from sklearn.decomposition import PCA
from sklearn.utils.validation import check_is_fitted

from saos_dataset.embeddings import embed_texts
from saos_dataset.settings import RuntimeSettings
from .io.configuration import validate_text_config
from .transforms.rules import MISSING_TEXT, TEXT_FIELDS


class TextPreprocessor(BaseEstimator):
    """Represent each text field as its own vector block plus a missing-value column."""

    def fit(self, records, fields, settings, pca_components=0, *, vector_cache=None):
        """Fit dimension reduction on an upstream training split only.

        args:
            records: Nonempty sequence of predictor mappings.
            fields: Ordered text field names.
            settings: Encoder identity.
            pca_components: Columns kept per field; 0 keeps full vectors.
            vector_cache: Directory for reusable vectors; None keeps nothing on disk.

        returns:
            This fitted transformer.
        """
        config = validate_text_config(settings)
        if not fields or any(field not in TEXT_FIELDS for field in fields):
            raise ValueError(f"Text fields must be selected from {list(TEXT_FIELDS)}")
        reducers, sizes = {}, {}
        for field in fields:
            vectors, present = encode_field(records, field, config, vector_cache)
            if not present.any():
                raise ValueError(f"Cannot fit a text field without observations: {field}")
            reducers[field] = None
            sizes[field] = vectors.shape[1]
            if pca_components:
                # Missing texts are excluded, because their zero vectors would shift the components.
                reducers[field] = PCA(pca_components, svd_solver="full").fit(vectors)
                sizes[field] = pca_components
        self.settings_ = config
        self.reducers_ = reducers
        self.sizes_ = sizes
        self.columns_ = []
        self.field_columns_ = {}
        for field in fields:
            start = len(self.columns_)
            self.columns_.extend(f"{field}_{index}" for index in range(sizes[field]))
            self.columns_.append(f"{field}_missing")
            self.field_columns_[field] = [start, len(self.columns_)]
        return self

    def transform(self, records, *, vector_cache=None):
        """Encode records with the fitted reduction and column order.

        args:
            records: Nonempty sequence of predictor mappings.
            vector_cache: Directory for reusable vectors; None keeps nothing on disk.

        returns:
            Float64 matrix. A missing text gives zeros and 1 in its missing column.
        """
        check_is_fitted(self, "reducers_")
        blocks = []
        for field, reducer in self.reducers_.items():
            vectors, present = encode_field(records, field, self.settings_, vector_cache)
            block = np.zeros((len(records), self.sizes_[field] + 1))
            if present.any():
                block[present, :-1] = vectors if reducer is None else reducer.transform(vectors)
            block[~present, -1] = 1
            blocks.append(block)
        return np.concatenate(blocks, axis=1)


def encode_field(records, field, settings, vector_cache):
    """Encode the present values of one text field.

    args:
        records: Nonempty predictor mappings; absent keys are schema errors.
        field: Text field name.
        settings: Validated encoder identity.
        vector_cache: Directory for reusable vectors, or None.

    returns:
        Vectors of present texts only, and a mask locating them among the records.
    """
    if not records or any(not isinstance(row, dict) or field not in row for row in records):
        raise ValueError(f"Records require selected field: {field}")
    texts = [None if row[field] in MISSING_TEXT else row[field] for row in records]
    if any(text is not None and (not isinstance(text, str) or not text.strip()) for text in texts):
        raise ValueError(f"Text predictors require nonblank strings: {field}")
    present = np.array([text is not None for text in texts])
    if not present.any():
        return None, present
    # Machine settings are read here, so a saved model can run on another device.
    runtime = RuntimeSettings()
    encoder = {
        **{key: settings[key] for key in ("model", "revision", "max_length")},
        "device": runtime.embedding_device,
        "batch_size": runtime.embedding_batch_size,
    }
    vectors = embed_texts([text for text in texts if text is not None], encoder,
                          vector_cache=vector_cache, cache_dir=runtime.encoder_cache_path)
    return vectors.astype(np.float64), present
