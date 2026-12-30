"""Check the shared raw embedding schema and missing values."""

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from saos_dataset.preprocessing.case_embeddings import case_embeddings
from saos_dataset.storage.cases import EMBEDDING_DIMENSION, EMBEDDING_SCHEMA


def test_embeddings_round_trip_as_fixed_size_float32(tmp_path):
    """Store typed vectors and deliberate zeros for unseen descriptions.

    args:
        tmp_path: Isolated artifact directory.
    returns:
        None.
    """
    rows = [{'case_id': 9, 'cause': 'Opis', 'damage': None, 'limitations': None}]

    def encode(records, field, settings, cache):
        """Return deterministic vectors without initializing an external encoder.

        args:
            records: Source description rows.
            field: Selected description field.
            settings: Unused fixture configuration.
            cache: Unused local cache.
        returns:
            Encoded vectors and their presence mask.
        """
        present = np.array([row[field] is not None for row in records])
        return np.ones((present.sum(), EMBEDDING_DIMENSION)), present

    path = tmp_path / 'embeddings.parquet'
    pq.write_table(case_embeddings(rows, {}, encoder=encode), path, compression='zstd')
    table = pq.read_table(path)
    assert table.schema.equals(EMBEDDING_SCHEMA, check_metadata=False)
    assert table['cause_embedding'].type.value_type == pa.float32()
    assert table['cause_embedding'][0].as_py() == [1] * EMBEDDING_DIMENSION
    assert table['damage_embedding'][0].as_py() == [0] * EMBEDDING_DIMENSION and table['damage_missing'][0].as_py()
