"""Publish resolved cases from a complete target artifact."""

import pyarrow as pa
import pyarrow.parquet as pq
from zenml import pipeline, step
from zenml.client import Client

from saos_dataset.case_dataset import build_case_rows
from saos_dataset.storage.cases import CASE_SCHEMA
from saos_workflows.artifacts import ParquetArtifact, ParquetMaterializer, open_artifact_file, read_artifact
from saos_workflows.progress import log_progress
from saos_workflows.tables import input_version, provenance, publish_table


@step(enable_cache=False, output_materializers=ParquetMaterializer)
def build_case_dataset_step(cases: ParquetArtifact) -> ParquetArtifact:
    """Link judgments, resolve nominal awards and group shared incidents.

    args:
        cases: Target-enriched judgment artifact without row filtering.
    returns:
        One row per case with a confirmed positive award.
    """
    version = input_version('cases')
    with open_artifact_file(version, cases) as source:
        saved = provenance(pq.read_schema(source))
    parameters = saved.get('parameters', {})
    if saved.get('stage') != 'find_targets' or parameters.get('drop_rejected') or parameters.get('max_rows') is not None:
        raise ValueError('Case assembly requires a find_targets artifact without row limits or filtering')
    rows, counts = build_case_rows(read_artifact(cases))
    log_progress('build_case_dataset', f"Cases: {counts['positive']} positive, {counts['zero']} zero, {counts['unresolved']} unresolved")
    return publish_table(pa.Table.from_pylist(rows, schema=CASE_SCHEMA), 'build_case_dataset')


@pipeline
def build_case_dataset(artifact_id: str) -> ParquetArtifact:
    """Resolve case rows from an explicitly selected target version.

    args:
        artifact_id: Exact find_targets artifact version ID.
    returns:
        Case dataset artifact.
    """
    return build_case_dataset_step(cases=Client().get_artifact_version(artifact_id))
