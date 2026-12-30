"""Encode reviewed descriptions independently of the training splits."""

import numpy as np
import pyarrow as pa

from saos_dataset.preprocessing.text_preprocessor import encode_field
from saos_dataset.preprocessing.transforms.rules import TEXT_FIELDS
from saos_dataset.storage.cases import EMBEDDING_DIMENSION, EMBEDDING_SCHEMA


def case_embeddings(rows, settings, *, encoder=encode_field):
    """Produce three raw float32 blocks with stable missing-text semantics.

    args:
        rows: Reviewed case features in stable case order.
        settings: Validated encoder identity and maximum token length.
        encoder: Existing per-field encoder; injectable for tests.
    returns:
        Parquet-ready table keyed by case ID.
    """
    columns = {'case_id': pa.array([row['case_id'] for row in rows], type=pa.int64())}
    for field in TEXT_FIELDS:
        values, present = encoder(rows, field, settings, None)
        vectors = np.zeros((len(rows), EMBEDDING_DIMENSION), dtype=np.float32)
        if present.any():
            if values.shape != (present.sum(), EMBEDDING_DIMENSION) or not np.isfinite(values).all():
                raise ValueError(f'Invalid embeddings for {field}; expected finite {EMBEDDING_DIMENSION}-dimensional vectors')
            vectors[present] = values
        columns[f'{field}_embedding'] = pa.FixedSizeListArray.from_arrays(pa.array(vectors.ravel()), EMBEDDING_DIMENSION)
        columns[f'{field}_missing'] = pa.array(~present)
    return pa.Table.from_pydict(columns, schema=EMBEDDING_SCHEMA)
