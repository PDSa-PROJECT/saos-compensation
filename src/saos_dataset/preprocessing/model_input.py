"""One model-ready matrix from the selected tabular and text predictors."""

import numpy as np
from sklearn.base import BaseEstimator
from sklearn.utils.validation import check_is_fitted

from saos_dataset.storage import preprocessing as artifacts
from .feature_preprocessor import FeaturePreprocessor, validate_samples
from .io.configuration import validate_config, validate_text_config
from .text_preprocessor import TextPreprocessor
from .transforms.rules import FIELD_RULES, TEXT_FIELDS


class ModelInputPreprocessor(BaseEstimator):
    """Fit, apply and save every predictor transformation used by a regressor."""

    def fit(self, records, settings, text_settings, *, vector_cache=None):
        """Fit the selected predictors on an upstream training split only.

        args:
            records: Nonempty sequence of predictor mappings.
            settings: Ordered feature allowlist, which may select only tabular or only text
                fields, and pca_components.
            text_settings: Encoder identity.
            vector_cache: Directory for reusable text vectors; None keeps nothing on disk.

        returns:
            This fitted transformer.
        """
        config = validate_config(settings)
        text_config = validate_text_config(text_settings)
        text_fields = [field for field in config["feature_fields"] if field in TEXT_FIELDS]
        parts = []
        if any(field in FIELD_RULES for field in config["feature_fields"]):
            parts.append(FeaturePreprocessor().fit(records, config))
        if text_fields:
            parts.append(TextPreprocessor().fit(
                records, text_fields, text_config, config["pca_components"], vector_cache=vector_cache,
            ))
        self.settings_ = config
        self.text_settings_ = text_config
        self.parts_ = parts
        self.columns_ = []
        self.field_columns_ = {}
        for part in parts:
            offset = len(self.columns_)
            self.columns_.extend(part.columns_)
            for field, (start, end) in part.field_columns_.items():
                self.field_columns_[field] = [offset + start, offset + end]
        return self

    def transform(self, records, sample_ids, *, vector_cache=None):
        """Build the matrix for training, evaluation or new records without refitting.

        args:
            records: Predictor mappings in sample order; targets are not needed.
            sample_ids: Unique stable nonempty string IDs aligned with records.
            vector_cache: Directory for reusable text vectors; leave None for user-supplied texts.

        returns:
            Mapping containing X, sample_ids, columns and half-open field_columns.
        """
        check_is_fitted(self, "parts_")
        validate_samples(records, sample_ids)
        matrix = np.concatenate([
            part.transform(records, vector_cache=vector_cache) if isinstance(part, TextPreprocessor)
            else part.transform(records, sample_ids)["X"]
            for part in self.parts_
        ], axis=1)
        if not np.isfinite(matrix).all():
            raise ValueError("Preprocessing produced nonfinite feature values")
        return {"X": matrix, "sample_ids": list(sample_ids), "columns": list(self.columns_),
                "field_columns": {field: list(span) for field, span in self.field_columns_.items()}}

    def save(self, path=None):
        """Save fitted transformations, column order and encoder identity atomically.

        args:
            path: Trusted destination; defaults to checkpoints/preprocessing/model_input.pkl.

        returns:
            None.
        """
        check_is_fitted(self, "parts_")
        artifacts.save_state(artifacts.DEFAULT_MODEL_INPUT_PATH if path is None else path, self)

    @classmethod
    def load(cls, path=None, *, settings=None, text_settings=None):
        """Restore trusted state, optionally requiring the expected configuration.

        args:
            cls: ModelInputPreprocessor class.
            path: Trusted artifact; defaults to checkpoints/preprocessing/model_input.pkl.
            settings: Optional expected feature allowlist, including order, and pca_components.
            text_settings: Optional expected encoder identity.

        returns:
            Fitted preprocessor with unchanged transformations and columns.
        """
        state = artifacts.load_state(artifacts.DEFAULT_MODEL_INPUT_PATH if path is None else path)
        if not isinstance(state, cls):
            raise ValueError("Artifact does not contain a model input preprocessor")
        check_is_fitted(state, "parts_")
        if settings is not None and validate_config(settings) != state.settings_:
            raise ValueError("Incompatible feature fields, field order or pca_components")
        if text_settings is not None and validate_text_config(text_settings) != state.text_settings_:
            raise ValueError("Incompatible text feature settings")
        return state
