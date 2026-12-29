"""Prepare inflation-adjusted targets and reproducible case-level ML inputs."""

import pyarrow as pa
from zenml import pipeline, step
from zenml.client import Client

from saos_dataset.preprocessing.case_embeddings import case_embeddings
from saos_dataset.preprocessing.case_splits import split_cases, validate_manifest
from saos_dataset.preprocessing.case_targets import REFERENCE_YEAR, load_price_indices, prepare_case_targets
from saos_dataset.preprocessing.io.configuration import load_text_config
from saos_dataset.storage.cases import CASE_FEATURE_SCHEMA, CASE_TARGET_SCHEMA, EMBEDDING_DIMENSION, SPLIT_SCHEMA
from saos_workflows.artifacts import ParquetArtifact, ParquetMaterializer
from saos_workflows.tables import input_version, provenance, publish_table, read_table


@step(enable_cache=False, output_materializers=ParquetMaterializer)
def prepare_targets_step(features: ParquetArtifact, cpi_path: str, forecast_path: str | None = None) -> ParquetArtifact:
    """Publish the adjusted award and log target from a versioned rate snapshot.

    args:
        features: Case feature artifact.
        cpi_path: Explicit GUS annual CPI CSV.
        forecast_path: Optional CPI forecast CSV in the same format.
    returns:
        Parquet target table with the effective rate inputs in provenance.
    """
    table = read_table(features, input_version('features'), CASE_FEATURE_SCHEMA)
    actual = load_price_indices(cpi_path)
    forecast = load_price_indices(forecast_path) if forecast_path else {}
    result = prepare_case_targets(table.select(['case_id', 'target_total_pln', 'judgment_year']).to_pylist(), actual, forecast)
    return publish_table(pa.Table.from_pylist(result, schema=CASE_TARGET_SCHEMA), 'prepare_targets', parameters={
        'reference_year': REFERENCE_YEAR, 'actual_cpi': actual, 'forecast_cpi': forecast,
    })


@step(enable_cache=False, output_materializers=ParquetMaterializer)
def create_splits_step(features: ParquetArtifact, targets: ParquetArtifact, seed: int = 42,
                       previous: ParquetArtifact | None = None) -> ParquetArtifact:
    """Freeze or reuse the holdout and cross-validation assignments.

    args:
        features: Complete feature artifact, before filtering missing text.
        targets: Adjusted case targets for stratification.
        seed: Split shuffle seed, used only for a new manifest.
        previous: Optional exact saved assignment artifact.
    returns:
        Parquet split manifest.
    """
    feature_table = read_table(features, input_version('features'), CASE_FEATURE_SCHEMA)
    feature_metadata = provenance(feature_table.schema)
    case_version, = feature_metadata['upstream_artifact_ids']['cases']
    if feature_metadata['parameters'].get('review_model') and previous is None:
        raise ValueError('A reviewed feature run requires the frozen tabular split manifest')
    rows = feature_table.select(['case_id', 'group_id', 'court_type', 'judgment_year']).to_pylist()
    if previous is not None:
        saved = read_table(previous, input_version('previous'), SPLIT_SCHEMA)
        saved_settings = provenance(saved.schema)['parameters']
        if saved_settings['case_artifact_id'] != case_version:
            raise ValueError('The split manifest was produced from a different case artifact')
        manifest = saved.to_pylist()
        validate_manifest(rows, manifest)
        seed = saved_settings['seed']
    else:
        target_table = read_table(targets, input_version('targets'), CASE_TARGET_SCHEMA)
        awards = {row['case_id']: row['award_2025_pln'] for row in target_table.to_pylist()}
        manifest = split_cases([{**row, 'award_2025_pln': awards[row['case_id']]} for row in rows], seed=seed)
    return publish_table(pa.Table.from_pylist(manifest, schema=SPLIT_SCHEMA), 'create_splits', parameters={
        'case_artifact_id': case_version, 'seed': seed,
    })


@step(enable_cache=False, output_materializers=ParquetMaterializer)
def embed_descriptions_step(features: ParquetArtifact, text_settings_path: str) -> ParquetArtifact:
    """Publish reusable raw embeddings before any learned dimensionality reduction.

    args:
        features: Reviewed case features.
        text_settings_path: YAML with the pinned text encoder settings.
    returns:
        Parquet artifact with embeddings and missing flags.
    """
    table = read_table(features, input_version('features'), CASE_FEATURE_SCHEMA)
    if not provenance(table.schema)['parameters'].get('review_model'):
        raise ValueError('Text embeddings require an independently reviewed feature artifact')
    settings = load_text_config(text_settings_path)
    records = table.select(['case_id', 'cause', 'damage', 'limitations']).to_pylist()
    return publish_table(case_embeddings(records, settings), 'embed_descriptions', parameters={
        'encoder': settings, 'dimensions': EMBEDDING_DIMENSION,
    })


@pipeline
def prepare_training_data(artifact_id: str, cpi_path: str = 'data_report/assets/cpi_gus_annual.csv',
                          forecast_path: str | None = None, split_artifact_id: str | None = None,
                          seed: int = 42, include_text: bool = False,
                          text_settings_path: str = 'configs/training/text_features.yaml') -> ParquetArtifact:
    """Prepare targets and group-aware partitions from case features.

    args:
        artifact_id: Exact extract_features artifact version ID.
        cpi_path: GUS CPI CSV path.
        forecast_path: Optional CPI forecast CSV path.
        split_artifact_id: Optional exact split manifest version to reuse.
        seed: Shuffle seed for new assignments.
        include_text: Whether to publish reviewed description embeddings.
        text_settings_path: Encoder settings YAML.
    returns:
        Frozen case split manifest.
    """
    client = Client()
    features = client.get_artifact_version(artifact_id)
    previous = client.get_artifact_version(split_artifact_id) if split_artifact_id else None
    targets = prepare_targets_step(features, cpi_path, forecast_path)
    splits = create_splits_step(features, targets, seed, previous)
    if include_text:
        embed_descriptions_step(features, text_settings_path, after=['create_splits_step'])
    return splits
