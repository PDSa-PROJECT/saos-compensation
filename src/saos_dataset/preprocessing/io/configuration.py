"""Validate the model input allowlist and the representation of text fields."""

from pathlib import Path

import yaml

from saos_dataset.preprocessing.settings import PreprocessingSettings, TextFeatureSettings


def validate_config(settings):
    """Validate feature selection without accepting other preprocessing overrides.

    args:
        settings: Mapping with feature_fields, an ordered name list, and optional
            pca_components; omitting it keeps full text vectors.

    returns:
        Independent validated feature selection.
    """
    if isinstance(settings, dict):
        settings = {"pca_components": 0, **settings}
    return PreprocessingSettings.from_mapping(settings).model_dump()


def validate_scaling(settings):
    """Check internal numeric transformation choices.

    args:
        settings: Numeric or target policy mapping supplied by implementation code.

    returns:
        None.
    """
    if settings["transform"] not in ("identity", "log1p"):
        raise ValueError("transform must be identity or log1p")
    if settings["scaling"] not in ("none", "standard", "robust"):
        raise ValueError("scaling must be none, standard or robust")


def load_config(path):
    """Read the model feature allowlist and text block size from YAML.

    args:
        path: Model input YAML path.

    returns:
        Validated feature_fields and pca_components.
    """
    return validate_config(yaml.safe_load(Path(path).read_text(encoding="utf-8")))


def validate_text_config(settings):
    """Validate the encoder identity for text predictors.

    args:
        settings: Mapping with model, revision and max_length.

    returns:
        Independent validated mapping.
    """
    return TextFeatureSettings.from_mapping(settings).model_dump()


def load_text_config(path):
    """Read text feature settings from YAML.

    args:
        path: Text feature YAML path.

    returns:
        Validated settings without device or batch size.
    """
    return validate_text_config(yaml.safe_load(Path(path).read_text(encoding="utf-8")))
