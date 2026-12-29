# Preprocessing

[Back to README](../README.md)

## Model input

`ModelInputPreprocessor` turns the fields selected in `configs/training/model_input.yaml` into one matrix, for training and prediction:

```python
from saos_dataset.preprocessing import ModelInputPreprocessor, load_config, load_text_config

settings = load_config("configs/training/model_input.yaml")
text_settings = load_text_config("configs/training/text_features.yaml")
cache = "tmp/text_vectors"

inputs = ModelInputPreprocessor().fit(train_records, settings, text_settings, vector_cache=cache)
X_train = inputs.transform(train_records, train_ids, vector_cache=cache)["X"]
inputs.save()  # checkpoints/preprocessing/model_input.pkl

inputs = ModelInputPreprocessor.load()
X_new = inputs.transform(new_records, new_ids)["X"]
```

- `model_input.yaml` also sets `pca_components`, the number of columns kept per text field; `0` keeps full vectors. `text_features.yaml` sets the encoder. Fitting needs at least that many records with text in each field.
- A missing text gives zeros and `1` in the `<field>_missing` column. Placeholders are never encoded.
- `vector_cache` stores vectors by text hash and encoder identity, so repeated runs do not encode the same text again. Without it, nothing is written to disk; use this for texts entered by users.
- `EMBEDDING_DEVICE`, `EMBEDDING_BATCH_SIZE` and `ENCODER_CACHE_PATH` are read when encoding, so a saved model can run on another device. `EMBEDDING_MODEL` does not affect this step.
- Select only tabular or only text fields in `model_input.yaml` to compare input groups.

## Data scaling and normalization

Feature transformations and persistence are implemented directly in `feature_preprocessor.py`; target scaling has its own `target_preprocessor.py`.

| Field | Representation |
|---|---|
| `cause`, `damage`, `limitations` | One embedding block per field, reduced with training-fitted PCA, plus a missing-value column |
| `judgment_year` | Final two digits divided by ten: `2025 → [0.2, 0.5]`; integer years 2000–2099 |
| `injured_party_count` | Original numeric value |
| `prior_payment` | `log1p`, then training-fitted robust scaling |
| `court_type`, `instance`, `court_locality_size` | One-hot category vectors |
| Target `total` | Constant prices (GUS CPI), then `log1p`; inverted to PLN for evaluation |

The preprocessing utilities use `configs/training/model_input.yaml` only to select original predictor fields. `load_records()` lives in `src/saos_dataset/storage/records.py` and is exported from the package:

```python
from saos_dataset.preprocessing import (
    FeaturePreprocessor, TargetPreprocessor, load_config, load_records,
)

settings = load_config("configs/training/model_input.yaml")
data = load_records("tmp/test", include_targets=True)
# data contains aligned raw records, sample_ids and unscaled targets (valid=true only).
# The caller must create grouped splits and select train_records/train_targets first.
features = FeaturePreprocessor().fit(train_records, settings)
target = TargetPreprocessor().fit(train_targets, train_years)
X_train = features.transform(train_records, train_ids)["X"]
y_train = target.transform(train_targets, train_years)
features.save()  # checkpoints/preprocessing/feature_preprocessor.pkl
target.save()    # checkpoints/preprocessing/target_preprocessor.pkl

features = FeaturePreprocessor.load(settings=settings)
target = TargetPreprocessor.load()
# target.inverse_transform(model_outputs) returns PLN in reference-year prices, for evaluation.
# target.predict_current(model_outputs) returns PLN in current-year prices, for users.
```

This is a utility API example, not a training/inference implementation. Neither `load_records()` nor the preprocessors create splits, fit a regressor or automatically call one another. `load_records(directory)` without `include_targets` needs no award files. Future training code should call the loader before splitting and fit both preprocessors only on its training rows; future inference can reuse each saved artifact without fitting again.

The default artifact paths are relative to the working directory. Pass `path` to `save` and `load` to select another location; no repository root is inferred.

`model_input.yaml` contains `feature_fields`, an ordered list before encoding/scaling, and `pca_components`. It may select `cause`, `damage`, `limitations`, `judgment_year`, `injured_party_count`, `prior_payment`, `court_type`, `instance` and `court_locality_size`. No transformation policies are accepted. `FeaturePreprocessor` handles only the tabular fields and requires at least one; `TextPreprocessor` handles the text fields.

Feature output contains finite `X`, stable IDs, column names and half-open field-to-column ranges. Fixed rules in `transforms/rules.py` are: year → final two digits divided by ten (2000–2099), count unchanged, prior payment → log1p plus training-fitted robust scaling, nominal categories → one-hot. Missing numbers raise; missing categories get a dedicated column and unseen categories an all-zero block. Target preprocessing separately converts amounts to the prices of a reference year, fixed at fitting as the last year with a published index, and applies `log1p`. `inverse_transform` returns reference-year PLN; `predict_current` returns current-year PLN using the system clock. Years without a published index repeat the last annual rate, and `predict_current` marks such results as estimated. Predictions averaged on the log scale are closer to a typical (median-like) award than to the mean. Indices come from `src/saos_dataset/preprocessing/cpi_gus_annual.csv`. When the last completed year is missing there, they are downloaded once per process from the GUS Local Data Bank API; if that fails, a warning is shown and the rate is estimated. Existing models keep their reference year. Scaling does not establish feature importance.

`preprocessing/io/` handles configuration; `storage/preprocessing.py` persists fitted state; `storage/records.py` loads dataset records; `transforms/` holds shared numeric helpers and fixed rules. Both artifacts use trusted local pickle files and reject incompatible preprocessing/scikit-learn versions. Version-4 artifacts saved with either historical `dataset.preprocessing.*` or `src.dataset.preprocessing.*` module paths remain loadable. Feature and target files are independent, with no duplicated target object in the feature artifact. Source/debug records are unchanged.
