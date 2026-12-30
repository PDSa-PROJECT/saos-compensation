"""Prepare inflation-adjusted targets and reproducible case-level ML inputs."""

from typing import Annotated

import pyarrow as pa
from zenml import pipeline, step
from zenml.client import Client
from zenml.materializers.cloudpickle_materializer import CloudpickleMaterializer

from saos_dataset.preprocessing.case_embeddings import case_embeddings
from saos_dataset.preprocessing.case_inputs import prepare_fold_inputs
from saos_dataset.preprocessing.case_splits import split_cases, validate_manifest
from saos_dataset.preprocessing.case_targets import REFERENCE_YEAR, load_price_indices, prepare_case_targets
from saos_dataset.preprocessing.io.configuration import load_config, load_text_config
from saos_dataset.storage.cases import CASE_FEATURE_SCHEMA, CASE_TARGET_SCHEMA, EMBEDDING_DIMENSION, EMBEDDING_SCHEMA, SPLIT_SCHEMA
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


@step(enable_cache=False, output_materializers={'output': ParquetMaterializer, 'preprocessors': CloudpickleMaterializer})
def prepare_training_data_step(features: ParquetArtifact, targets: ParquetArtifact, splits: ParquetArtifact,
                               model_input_path: str, embeddings: ParquetArtifact | None = None,
                               same_text_subset: bool = False) -> tuple[
                                   Annotated[ParquetArtifact, 'output'], Annotated[dict, 'preprocessors'],
                               ]:
    """Fit each partition's transformers and publish its matrices and fitted state.

    args:
        features: Case features before filtering missing text.
        targets: Fixed-price awards and log targets.
        splits: Frozen holdout and cross-validation assignments.
        model_input_path: YAML with the predictor allowlist and PCA setting.
        embeddings: Optional raw embeddings for the text model.
        same_text_subset: Restrict a tabular comparison to cases with usable reviewed text.
    returns:
        Prepared Parquet and a trusted fitted-state artifact.
    """
    source = read_table(features, input_version('features'), CASE_FEATURE_SCHEMA)
    target_rows = read_table(targets, input_version('targets'), CASE_TARGET_SCHEMA).to_pylist()
    manifest = read_table(splits, input_version('splits'), SPLIT_SCHEMA).to_pylist()
    vector_table = read_table(embeddings, input_version('embeddings'), EMBEDDING_SCHEMA) if embeddings else None
    if vector_table is not None:
        vector_metadata = provenance(vector_table.schema)
        source_id = str(input_version('features').id)
        if (vector_metadata.get('stage') != 'embed_descriptions'
                or vector_metadata['upstream_artifact_ids']['features'] != [source_id]):
            raise ValueError('Embedding artifact was produced from a different feature artifact')
    rows = source.to_pylist()
    validate_manifest(rows, manifest)
    if same_text_subset:
        eligible = {row['case_id'] for row in rows if row['text_eligible']}
        rows = [row for row in rows if row['case_id'] in eligible]
        manifest = [row for row in manifest if row['case_id'] in eligible]
    settings = load_config(model_input_path)
    matrix, state = prepare_fold_inputs(rows, {row['case_id']: row for row in target_rows}, manifest, settings, vector_table)
    reference = publish_table(matrix, 'prepare_training_data', output_name='output', parameters={
        'model_input': settings, 'include_text': embeddings is not None, 'same_text_subset': same_text_subset,
        'columns_by_fold': {fold: item['columns'] for fold, item in state.items()},
    })
    if vector_table is not None:
        encoder = provenance(vector_table.schema)['parameters']['encoder']
        for item in state.values():
            item['text'].settings_ = encoder
    return reference, state


@pipeline
def prepare_training_data(artifact_id: str, cpi_path: str = 'data_report/assets/cpi_gus_annual.csv',
                          forecast_path: str | None = None, split_artifact_id: str | None = None,
                          seed: int = 42, include_text: bool = False,
                          text_settings_path: str = 'configs/training/text_features.yaml',
                          model_input_path: str = 'configs/training/model_input.yaml',
                          same_text_subset: bool = False, embeddings_artifact_id: str | None = None) -> ParquetArtifact:
    """Prepare targets, partitions and model inputs without training a regressor.

    args:
        artifact_id: Exact extract_features artifact version ID.
        cpi_path: GUS CPI CSV path.
        forecast_path: Optional CPI forecast CSV path.
        split_artifact_id: Optional exact split manifest version to reuse.
        seed: Shuffle seed for new assignments.
        include_text: Whether to publish reviewed description embeddings.
        text_settings_path: Encoder settings YAML.
        model_input_path: Predictor allowlist and PCA settings YAML.
        same_text_subset: Use only text-eligible cases for a fair tabular baseline.
        embeddings_artifact_id: Exact saved embedding artifact to reuse in text mode.
    returns:
        Prepared matrices; component artifacts are also available on the run.
    """
    client = Client()
    if embeddings_artifact_id and not include_text:
        raise ValueError('Reusing an embedding artifact requires include_text=True')
    features = client.get_artifact_version(artifact_id)
    previous = client.get_artifact_version(split_artifact_id) if split_artifact_id else None
    targets = prepare_targets_step(features, cpi_path, forecast_path)
    splits = create_splits_step(features, targets, seed, previous)
    vectors = None
    if embeddings_artifact_id:
        vectors = client.get_artifact_version(embeddings_artifact_id)
    elif include_text:
        vectors = embed_descriptions_step(features, text_settings_path, after=['create_splits_step'])
    matrix, _ = prepare_training_data_step(features, targets, splits, model_input_path, vectors, same_text_subset)
    return matrix
