"""Publish case features without rerunning target extraction."""

import asyncio
import json
from functools import partial
from pathlib import Path

import pyarrow as pa
import requests
from zenml import pipeline, step
from zenml.client import Client

from saos_dataset.clients.basal import open_server
from saos_dataset.clients.feature_review import review_descriptions
from saos_dataset.extraction.case_features import TEXT_FIELDS, award_metadata, reviewed_descriptions
from saos_dataset.extraction.model.configuration import load_config
from saos_dataset.processing.localities import load_locality_context
from saos_dataset.processing.pipeline import check_device
from saos_dataset.storage.cases import CASE_FEATURE_SCHEMA, CASE_SCHEMA
from saos_dataset.storage.parquet import read_rows
from saos_workflows.artifacts import ParquetArtifact, ParquetMaterializer, open_artifact_file
from saos_workflows.tables import input_version, provenance, publish_table, read_table


async def enrich_cases(cases, judgments, config, localities, *, server=None, review=None):
    """Keep the award and description sources separate for every case.

    args:
        cases: Resolved positive case rows.
        judgments: Source judgment rows indexed by SAOS ID.
        config: Effective extraction configuration.
        localities: Loaded court locality register.
        server: Existing Basal worker, if extracting text.
        review: Independent reviewer, or None for tabular-only extraction.
    returns:
        Case rows with structured predictors and evidence.
    """
    rows = []
    for case in cases:
        metadata = award_metadata(case, judgments[case['award_judgment_id']], localities)
        values, evidence = await reviewed_descriptions(case, judgments, config, server, review) if review else ({}, {})
        rows.append({**case, **metadata, **{key: values.get(key) for key in TEXT_FIELDS},
                     'description_evidence': json.dumps(evidence, ensure_ascii=False), 'text_eligible': 'damage' in values})
    return rows


async def extract_with_worker(cases, judgments, config, review_model):
    """Initialize shared locality and optional text-review resources.

    args:
        cases: Case rows to enrich.
        judgments: Source judgment rows indexed by ID.
        config: Effective worker and locality settings.
        review_model: Explicit Claude model identifier, or None to skip text.
    returns:
        Feature-enriched case rows.
    """
    if not cases:
        return []
    localities = load_locality_context(('court_locality_size',), config['paths']['localities_path'],
                                      config['processing']['timeout'])
    if review_model is None:
        return await enrich_cases(cases, judgments, config, localities)
    if not review_model.strip() or set(TEXT_FIELDS) - config['fields'].keys():
        raise ValueError('Text mode requires a review model and all three description fields')
    check_device(config['system_one']['device'])
    with requests.Session() as session:
        review = partial(review_descriptions, review_model, session=session)
        async with open_server(config['system_one'], Path(config['paths']['model_cache_path'])) as server:
            return await enrich_cases(cases, judgments, config, localities, server=server, review=review)


@step(enable_cache=False, output_materializers=ParquetMaterializer)
def extract_features_step(cases: ParquetArtifact, config_dir: str | None = None,
                          review_model: str | None = None) -> ParquetArtifact:
    """Publish predictors for every resolved case, including cases with missing text.

    args:
        cases: Exact build_case_dataset artifact.
        config_dir: Processing settings directory.
        review_model: Explicit Claude model identifier, or None for tabular only.
    returns:
        Feature-enriched case artifact.
    """
    table = read_table(cases, input_version('cases'), CASE_SCHEMA)
    saved = provenance(table.schema)
    if saved.get('stage') != 'build_case_dataset':
        raise ValueError('Feature extraction requires a build_case_dataset artifact')
    source_id, = saved['upstream_artifact_ids']['cases']
    version = Client().get_artifact_version(source_id)
    with open_artifact_file(version, version.load()) as source:
        judgments = {row['saos_id']: row for row in read_rows(source)}
    config = load_config(config_dir)
    rows = asyncio.run(extract_with_worker(table.to_pylist(), judgments, config, review_model))
    return publish_table(pa.Table.from_pylist(rows, schema=CASE_FEATURE_SCHEMA), 'extract_features', parameters={
        'target_artifact_id': source_id, 'review_model': review_model,
        'extractor_version': config['version'], 'system_one': config['system_one'] if review_model else None,
        'questions': config['questions'] if review_model else None, 'fields': config['fields'] if review_model else None,
    })


@pipeline
def extract_features(artifact_id: str, config_dir: str | None = None,
                     review_model: str | None = None) -> ParquetArtifact:
    """Extract case predictors from a resolved case artifact.

    args:
        artifact_id: Exact build_case_dataset artifact version ID.
        config_dir: Processing settings directory.
        review_model: Explicit Claude model identifier, or None for tabular only.
    returns:
        Feature-enriched case artifact.
    """
    return extract_features_step(Client().get_artifact_version(artifact_id), config_dir, review_model)
