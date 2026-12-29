"""Target transformations independent of predictor representation."""

from datetime import date

import numpy as np
from sklearn.base import BaseEstimator
from sklearn.utils.validation import check_is_fitted

from .inflation import adjust_prices, last_cpi_year, price_factor
from .io.configuration import validate_scaling
from saos_dataset.storage import preprocessing as artifacts
from .transforms.rules import TARGET_RULE
from .transforms.numeric import numeric_pipeline, numeric_values, transformed_values


class TargetPreprocessor(BaseEstimator):
    """Convert awards to one price level and a fitted, invertible model scale."""

    def fit(self, targets, years, settings=None):
        """Fix the reference price level and fit scaling on training amounts only.

        args:
            targets: Training PLN amounts, including numeric strings.
            years: Judgment year of each amount.
            settings: Internal policy override; defaults to log1p without scaling.

        returns:
            This fitted target preprocessor.
        """
        settings = dict(TARGET_RULE) if settings is None else settings
        if not isinstance(settings, dict) or set(settings) != {"transform", "scaling"}:
            raise ValueError("Target settings require transform and scaling")
        validate_scaling(settings)
        # Saved with the model, so a later CPI update cannot shift an already trained scale.
        reference_year = last_cpi_year()
        real = adjust_prices(targets, years, reference_year)
        values = transformed_values(real.reshape(-1, 1), settings["transform"])
        scaler = numeric_pipeline({**settings, "missing": "error"})
        scaler.fit(values)
        if not np.isfinite(scaler.transform(values)).all():
            raise ValueError("Target fitting produced nonfinite values")
        self.settings_ = dict(settings)
        self.scaler_ = scaler
        self.reference_year_ = reference_year
        return self

    def transform(self, targets, years):
        """Convert target amounts using unchanged training statistics.

        args:
            targets: Present nonnegative PLN amounts.
            years: Judgment year of each amount.

        returns:
            Finite one-dimensional target array.
        """
        check_is_fitted(self, "scaler_")
        real = adjust_prices(targets, years, self.reference_year_)
        values = transformed_values(real.reshape(-1, 1), self.settings_["transform"])
        result = self.scaler_.transform(values).ravel()
        if not np.isfinite(result).all():
            raise ValueError("Target transformation produced nonfinite values")
        return result

    def inverse_transform(self, predictions):
        """Return predictions to reference-year PLN without clipping or refitting.

        args:
            predictions: Finite predictions in transformed target space.

        returns:
            One-dimensional array in reference_year_ prices; rejects numerical overflow.
            Averaging on a log scale makes these closer to a typical than a mean award.
        """
        check_is_fitted(self, "scaler_")
        values = numeric_values(predictions)
        if not np.isfinite(values).all():
            raise ValueError("Predictions must be present and finite")
        values = self.scaler_.inverse_transform(values)
        if self.settings_["transform"] == "log1p":
            with np.errstate(over="ignore"):
                values = np.expm1(values)
        if not np.isfinite(values).all():
            raise ValueError("Inverse target transformation produced nonfinite amounts")
        return values.ravel()

    def predict_current(self, predictions, today=None):
        """Return predictions in PLN at the price level of the current year.

        args:
            predictions: Finite predictions in transformed target space.
            today: Date override for reproducible results; defaults to the system date.

        returns:
            Mapping with amounts, price_year and estimated, which is true when the
            annual index for that year has not been published yet.
        """
        year = (today or date.today()).year
        amounts = self.inverse_transform(predictions) * price_factor(self.reference_year_, year)
        return {"amounts": amounts, "price_year": year, "estimated": year > last_cpi_year()}

    def save(self, path=None):
        """Save fitted target scaling separately from predictor preprocessing.

        args:
            path: Trusted artifact destination; defaults to checkpoints/preprocessing/target_preprocessor.pkl.

        returns:
            None.
        """
        check_is_fitted(self, "scaler_")
        artifacts.save_state(artifacts.DEFAULT_TARGET_PATH if path is None else path, self)

    @classmethod
    def load(cls, path=None):
        """Restore target parameters without reading records or fitting new amounts.

        args:
            cls: Target preprocessor class.
            path: Trusted artifact source; defaults to checkpoints/preprocessing/target_preprocessor.pkl.

        returns:
            Fitted target preprocessor for scaling labels or inverse-transforming predictions.
        """
        state = artifacts.load_state(artifacts.DEFAULT_TARGET_PATH if path is None else path)
        if not isinstance(state, cls):
            raise ValueError("Artifact does not contain a target transformer")
        if not hasattr(state, "reference_year_"):
            raise ValueError("Target artifact has no reference price year; fit it again")
        check_is_fitted(state, "scaler_")
        return state
