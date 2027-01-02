"""Fit case predictors on training rows and materialize reusable model inputs."""

import numpy as np
import pyarrow as pa

from saos_dataset.preprocessing.case_splits import CV_FOLDS, validate_manifest
from saos_dataset.preprocessing.feature_preprocessor import FeaturePreprocessor
from saos_dataset.preprocessing.text_preprocessor import TextPreprocessor
from saos_dataset.preprocessing.transforms.rules import TEXT_FIELDS
from saos_dataset.storage.cases import EMBEDDING_DIMENSION, TRAINING_SCHEMA


def prepare_fold_inputs(rows, targets, manifest, settings, embeddings=None):
    """Produce training and evaluation inputs without fitting on held-out cases.

    args:
        rows: Complete case-level feature rows.
        targets: Prepared targets indexed by case ID.
        manifest: Frozen assignment rows before filtering unavailable text.
        settings: Validated model input YAML settings.
        embeddings: Raw embedding table, or None for tabular-only predictors.
    returns:
        Prepared Arrow matrices and fitted preprocessing state, by fold.
    """
    validate_manifest(rows, manifest)
    assignments = {row['case_id']: row['cv_fold'] for row in manifest}
    tabular = [field for field in settings['feature_fields'] if field not in TEXT_FIELDS]
    text_fields = [field for field in settings['feature_fields'] if field in TEXT_FIELDS] if embeddings is not None else []
    if not tabular or (embeddings is not None and not text_fields):
        raise ValueError('Select tabular predictors and at least one text predictor for text mode')
    if embeddings is not None:
        rows = [row for row in rows if row['text_eligible']]
    vectors = load_vector_blocks(embeddings, rows, text_fields)
    records = []
    for row in rows:
        count = row['injured_party_count']
        records.append({**row, 'injured_party_count': 0 if count is None else count,
                        'injured_party_count_missing': int(count is None)})

    matrices, state = [], {}
    folds = [assignments[row['case_id']] for row in rows]
    for fold in (*range(CV_FOLDS), -1):
        training = [index for index, item in enumerate(folds) if item is not None and item != fold]
        held_out = [index for index, item in enumerate(folds) if item == (None if fold == -1 else fold)]
        if not training or not held_out:
            raise ValueError(f'No eligible cases for training or evaluation in fold {fold}')
        tabular_transform = FeaturePreprocessor().fit([records[index] for index in training], {'feature_fields': tabular})
        text_transform = None
        if vectors:
            train_blocks = select_vectors(vectors, training)
            text_transform = TextPreprocessor().fit_vectors(
                {field: block for field, (block, _) in train_blocks.items()}, settings['pca_components'],
            )
        columns = tabular_transform.columns_ + (text_transform.columns_ if text_transform else [])
        state[str(fold)] = {'tabular': tabular_transform, 'text': text_transform, 'columns': columns}
        for partition, indices in (('train', training), ('test' if fold == -1 else 'validation', held_out)):
            selected = [records[index] for index in indices]
            ids = [row['case_id'] for row in selected]
            matrix = tabular_transform.transform(selected, [str(case_id) for case_id in ids])['X']
            if text_transform:
                matrix = np.concatenate((matrix, text_transform.transform_vectors(select_vectors(vectors, indices))), axis=1)
            width = len(columns)
            offsets = pa.array(np.arange(0, (len(ids) + 1) * width, width, dtype=np.int32))
            matrices.append(pa.table({
                'case_id': pa.array(ids, type=pa.int64()),
                'fold': pa.array([fold] * len(ids), type=pa.int8()),
                'partition': pa.array([partition] * len(ids), type=pa.string()),
                'y': pa.array([targets[case_id]['y'] for case_id in ids], type=pa.float64()),
                'x': pa.ListArray.from_arrays(offsets, pa.array(matrix.ravel().astype(np.float32))),
            }, schema=TRAINING_SCHEMA))
    return pa.concat_tables(matrices), state


def load_vector_blocks(embeddings, rows, fields):
    """Align raw vectors by case ID without converting all values into Python objects.

    args:
        embeddings: Optional raw embeddings Arrow table.
        rows: Eligible model input rows in output order.
        fields: Ordered subset of text fields.
    returns:
        Field mapping of dense vectors and their matching presence masks.
    """
    if embeddings is None:
        return {}
    by_id = {key: index for index, key in enumerate(embeddings['case_id'].to_pylist())}
    if len(by_id) != embeddings.num_rows:
        raise ValueError('Embedding artifact has duplicate case IDs')
    indices = [by_id[row['case_id']] for row in rows]
    result = {}
    for field in fields:
        vectors = embeddings[f'{field}_embedding'].combine_chunks().values.to_numpy().reshape(-1, EMBEDDING_DIMENSION)
        missing = embeddings[f'{field}_missing'].combine_chunks().to_numpy(zero_copy_only=False)
        result[field] = vectors[indices], ~missing[indices]
    return result


def select_vectors(vectors, indices):
    """Select one fold's present embeddings using its training or evaluation indices.

    args:
        vectors: Dense text blocks and presence masks aligned to all eligible rows.
        indices: Selected row indices.
    returns:
        Present vectors and the presence mask within the selected rows.
    """
    return {field: (values[indices][present[indices]], present[indices])
            for field, (values, present) in vectors.items()}
