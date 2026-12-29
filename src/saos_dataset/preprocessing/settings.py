"""Typed model-input selection and text representation settings."""

from pydantic import Field, field_validator

from saos_dataset.settings import NonblankString, Settings
from .transforms.rules import FIELD_RULES, TEXT_FIELDS


class PreprocessingSettings(Settings):
    """An ordered allowlist of original predictors and the size of text blocks."""

    feature_fields: list[str]
    pca_components: int = Field(ge=0)

    @field_validator("feature_fields")
    @classmethod
    def selected_predictors(cls, value):
        """Require unique supported predictor names and preserve their order.

        args:
            cls: Preprocessing settings class.
            value: Strictly parsed original predictor names.

        returns:
            The unchanged ordered allowlist.
        """
        if not value:
            raise ValueError("feature_fields must be a nonempty list of names")
        if len(value) != len(set(value)):
            raise ValueError("feature_fields cannot contain duplicates")
        for field in value:
            if field not in FIELD_RULES and field not in TEXT_FIELDS:
                raise ValueError(f"Unsupported predictor: {field}")
        return value


class TextFeatureSettings(Settings):
    """Encoder identity of text predictors."""

    model: NonblankString
    revision: NonblankString
    max_length: int = Field(ge=4)
