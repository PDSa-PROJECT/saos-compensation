"""Combined tabular and text matrix used by training and prediction."""

import numpy as np
import pytest

from saos_dataset.preprocessing import FeaturePreprocessor, ModelInputPreprocessor

SETTINGS = {"feature_fields": ["cause", "injured_party_count", "damage", "instance"], "pca_components": 2}
TRAIN = [{"cause": f"przyczyna {index}", "damage": f"szkoda {index}", "injured_party_count": index + 1,
          "instance": "pierwsza", "total": 10000} for index in range(4)]
IDS = ["1", "2", "3", "4"]


def test_blocks_are_combined_with_traceable_columns(encoder, text_settings):
    """Join both representations and keep every column linked to its source field.

    args:
        encoder: Recorded encoder calls.
        text_settings: Small text representation.

    returns:
        None.
    """
    model = ModelInputPreprocessor().fit(TRAIN, SETTINGS, text_settings)
    result = model.transform(TRAIN, IDS)
    assert result["X"].shape == (4, len(result["columns"])) and result["sample_ids"] == IDS
    assert result["columns"] == ["injured_party_count", "instance=not_available", "instance=pierwsza",
                                 "cause_0", "cause_1", "cause_missing", "damage_0", "damage_1", "damage_missing"]
    assert result["field_columns"] == {"injured_party_count": [0, 1], "instance": [1, 3],
                                       "cause": [3, 6], "damage": [6, 9]}
    np.testing.assert_array_equal(result["X"][:, 0], [1, 2, 3, 4])


@pytest.mark.parametrize("fields, width", [(["injured_party_count"], 1), (["cause"], 3)])
def test_tabular_only_and_text_only_inputs(encoder, text_settings, fields, width):
    """Support comparing input groups by changing only the feature allowlist.

    args:
        encoder: Recorded encoder calls.
        text_settings: Small text representation.
        fields: Selected original fields.
        width: Expected number of columns.

    returns:
        None.
    """
    model = ModelInputPreprocessor().fit(TRAIN, {"feature_fields": fields, "pca_components": 2}, text_settings)
    assert model.transform(TRAIN, IDS)["X"].shape == (4, width)
    assert bool(encoder) == (fields == ["cause"])
    with pytest.raises(ValueError, match="sample IDs"):
        model.transform(TRAIN, ["1", "1", "2", "3"])


def test_saved_state_transforms_new_records_without_targets(encoder, text_settings, tmp_path):
    """Reproduce the matrix after loading and reject a different configuration.

    args:
        encoder: Recorded encoder calls.
        text_settings: Small text representation.
        tmp_path: Temporary artifact destination.

    returns:
        None.
    """
    model = ModelInputPreprocessor().fit(TRAIN, SETTINGS, text_settings)
    path = tmp_path / "model_input.pkl"
    model.save(path)
    restored = ModelInputPreprocessor.load(path, settings=SETTINGS, text_settings=text_settings)
    new = [{"cause": "nowa przyczyna", "damage": None, "injured_party_count": 1, "instance": "druga"}]
    np.testing.assert_array_equal(restored.transform(new, ["n"])["X"], model.transform(new, ["n"])["X"])
    with pytest.raises(ValueError, match="field order"):
        ModelInputPreprocessor.load(path, settings={**SETTINGS, "feature_fields": SETTINGS["feature_fields"][::-1]})
    with pytest.raises(ValueError, match="pca_components"):
        ModelInputPreprocessor.load(path, settings={**SETTINGS, "pca_components": 0})
    with pytest.raises(ValueError, match="text feature settings"):
        ModelInputPreprocessor.load(path, text_settings={**text_settings, "revision": "other"})
    FeaturePreprocessor().fit(TRAIN, SETTINGS).save(path)
    with pytest.raises(ValueError, match="model input"):
        ModelInputPreprocessor.load(path)
