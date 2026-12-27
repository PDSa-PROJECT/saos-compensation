"""Text blocks, missing values and training-only dimension reduction."""

import numpy as np
import pytest

from saos_dataset.preprocessing import TextPreprocessor, load_text_config

TRAIN = [{"cause": f"przyczyna {index}", "limitations": None if index == 0 else f"ograniczenie {index}"}
         for index in range(5)]


def test_blocks_follow_field_order_and_mark_missing_texts(encoder, text_settings):
    """Give every field its own columns and never encode missing-value placeholders.

    args:
        encoder: Recorded encoder calls.
        text_settings: Small text representation.

    returns:
        None.
    """
    model = TextPreprocessor().fit(TRAIN, ["limitations", "cause"], text_settings)
    assert model.columns_ == ["limitations_0", "limitations_1", "limitations_missing",
                              "cause_0", "cause_1", "cause_missing"]
    assert model.field_columns_ == {"limitations": [0, 3], "cause": [3, 6]}
    matrix = model.transform(TRAIN)
    np.testing.assert_array_equal(matrix[0, :3], [0, 0, 1])
    assert not matrix[1:, 2].any() and matrix[1:, :2].any() and np.isfinite(matrix).all()
    empty = model.transform([{"cause": "not_available", "limitations": "brak informacji"}])
    np.testing.assert_array_equal(empty, [[0, 0, 1, 0, 0, 1]])
    encoded = {text for call in encoder for text in call["texts"]}
    assert not encoded & {None, "not_available", "brak informacji"}


def test_reduction_is_fitted_on_present_training_texts_only(encoder, text_settings):
    """Keep new records from changing components and allow full vectors.

    args:
        encoder: Recorded encoder calls.
        text_settings: Small text representation.

    returns:
        None.
    """
    model = TextPreprocessor().fit(TRAIN, ["limitations"], text_settings)
    assert model.reducers_["limitations"].n_samples_ == 4
    before = model.transform(TRAIN)
    model.transform([{"limitations": "zupełnie nowy opis"}])
    np.testing.assert_array_equal(model.transform(TRAIN), before)
    full = TextPreprocessor().fit(TRAIN, ["cause"], {**text_settings, "pca_components": 0})
    assert full.transform(TRAIN).shape == (5, 5)


def test_machine_settings_come_from_runtime_not_the_fitted_state(encoder, text_settings, monkeypatch, tmp_path):
    """Allow a fitted model to encode on another device.

    args:
        encoder: Recorded encoder calls.
        text_settings: Small text representation.
        monkeypatch: Scoped runtime environment.
        tmp_path: Vector cache directory.

    returns:
        None.
    """
    model = TextPreprocessor().fit(TRAIN, ["cause"], text_settings)
    monkeypatch.setenv("EMBEDDING_DEVICE", "cuda")
    model.transform(TRAIN, vector_cache=tmp_path)
    assert encoder[-1]["settings"]["device"] == "cuda" and encoder[-1]["vector_cache"] == tmp_path
    assert "device" not in model.settings_


def test_invalid_text_input_fails(encoder, text_settings):
    """Reject unknown fields, absent keys, malformed values and unusable training data.

    args:
        encoder: Recorded encoder calls.
        text_settings: Small text representation.

    returns:
        None.
    """
    with pytest.raises(ValueError, match="selected from"):
        TextPreprocessor().fit(TRAIN, ["judgment_text"], text_settings)
    with pytest.raises(ValueError, match="without observations"):
        TextPreprocessor().fit([{"cause": None}], ["cause"], text_settings)
    with pytest.raises(ValueError, match="requires every field"):
        TextPreprocessor().fit(TRAIN, ["cause"], {"model": "test"})
    for row, message in (({}, "require selected"), ({"cause": " "}, "nonblank"), ({"cause": 5}, "nonblank")):
        with pytest.raises(ValueError, match=message):
            TextPreprocessor().fit([row], ["cause"], text_settings)


def test_repository_text_settings_are_valid(project_root):
    """Load the committed experiment settings.

    args:
        project_root: Repository root.

    returns:
        None.
    """
    assert load_text_config(project_root / "configs/training/text_features.yaml")["model"]
