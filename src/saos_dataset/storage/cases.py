"""Parquet schemas for case-level workflow outputs."""

import pyarrow as pa


CASE_SCHEMA = pa.schema([
    ('case_id', pa.int64()),
    ('group_id', pa.int64()),
    ('target_total_pln', pa.decimal128(38, 2)),
    ('award_judgment_id', pa.int64()),
    ('judgment_date', pa.string()),
    ('judgment_year', pa.int16()),
    ('description_judgment_ids', pa.list_(pa.int64())),
])
