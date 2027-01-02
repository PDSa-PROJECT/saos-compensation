"""Fit the first case-level regression baseline."""

import pyarrow.compute as pc
import torch
from sklearn.dummy import DummyRegressor


def fit_dummy_regressor(table):
    """Fit a constant median of the log targets without using validation or test rows.

    args:
        table: Prepared case matrix with saved fold and partition assignments.
    returns:
        Fitted scikit-learn estimator for the final feature layout.
    """
    train = table.filter(pc.and_(pc.equal(table['fold'], -1), pc.equal(table['partition'], 'train')))
    if not train.num_rows:
        raise ValueError('Prepared data has no final training rows')
    try:
        x = torch.tensor(train['x'].to_pylist(), dtype=torch.float32, device='cpu')
        y = torch.tensor(train['y'].to_pylist(), dtype=torch.float64, device='cpu')
    except (TypeError, ValueError) as error:
        raise ValueError('Final training rows must contain rectangular numeric features and numeric targets') from error
    if x.ndim != 2 or not x.shape[1] or not torch.isfinite(x).all() or not torch.isfinite(y).all():
        raise ValueError('Final training rows must contain nonempty finite features and finite targets')
    return DummyRegressor(strategy='median').fit(x.numpy(), y.numpy())
