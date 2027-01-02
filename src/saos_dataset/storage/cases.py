"""Parquet schemas for case-level workflow outputs."""

import pyarrow as pa


CASE_SCHEMA = pa.schema([
    ('case_id', pa.int64()),
    ('group_id', pa.int64()),
    ('target_total_pln', pa.decimal128(38, 2)),
    ('award_judgment_id', pa.int64()),
    ('judgment_date', pa.string()),
    ('judgment_year', pa.int16()),
    ('award_instance', pa.string()),
    ('description_judgment_ids', pa.list_(pa.int64())),
])

CASE_FEATURE_SCHEMA = pa.schema([
    *CASE_SCHEMA,
    ('court_type', pa.string()),
    ('instance', pa.string()),
    ('court_locality_size', pa.string()),
    ('proceeding', pa.string()),
    ('injured_party_count', pa.int64()),
    ('cause', pa.large_string()),
    ('damage', pa.large_string()),
    ('limitations', pa.large_string()),
    ('description_evidence', pa.large_string()),
    ('text_eligible', pa.bool_()),
])

CASE_TARGET_SCHEMA = pa.schema([
    ('case_id', pa.int64()),
    ('award_2025_pln', pa.float64()),
    ('y', pa.float64()),
    ('forecast_used', pa.bool_()),
])

SPLIT_SCHEMA = pa.schema([
    ('case_id', pa.int64()),
    ('group_id', pa.int64()),
    ('cv_fold', pa.int8()),
])

TRAINING_SCHEMA = pa.schema([
    ('case_id', pa.int64()),
    ('fold', pa.int8()),
    ('partition', pa.string()),
    ('y', pa.float64()),
    ('x', pa.list_(pa.float32())),
])

EMBEDDING_DIMENSION = 384
EMBEDDING_SCHEMA = pa.schema([
    ('case_id', pa.int64()),
    *((f'{field}_embedding', pa.list_(pa.float32(), EMBEDDING_DIMENSION))
      for field in ('cause', 'damage', 'limitations')),
    *((f'{field}_missing', pa.bool_()) for field in ('cause', 'damage', 'limitations')),
])
