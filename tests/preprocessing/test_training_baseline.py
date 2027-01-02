"""Check which prepared partitions are used to fit the dummy baseline."""

import pyarrow as pa
import pytest

from saos_dataset.storage.cases import TRAINING_SCHEMA
from saos_dataset.training import fit_dummy_regressor


def test_dummy_uses_only_the_final_training_rows():
    """Keep CV rows and holdout targets out of the estimator, regardless of vector width.

    args:
        None.
    returns:
        None.
    """
    table = pa.Table.from_pylist([
        {'case_id': 1, 'fold': -1, 'partition': 'train', 'x': [0.0], 'y': 2.0},
        {'case_id': 2, 'fold': -1, 'partition': 'train', 'x': [1.0], 'y': 4.0},
        {'case_id': 3, 'fold': -1, 'partition': 'test', 'x': [2.0], 'y': 100.0},
        {'case_id': 1, 'fold': 0, 'partition': 'validation', 'x': [0.0, 0.0], 'y': 2.0},
        {'case_id': 2, 'fold': 0, 'partition': 'train', 'x': [1.0, 1.0], 'y': 4.0},
    ], schema=TRAINING_SCHEMA)
    assert fit_dummy_regressor(table).predict([[0.5]]).item() == 3.0
    with pytest.raises(ValueError, match='no final training rows'):
        fit_dummy_regressor(table.slice(2))
