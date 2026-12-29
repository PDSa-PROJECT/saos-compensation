"""Read and publish typed tables through ZenML's Parquet materializer."""

import json

import pyarrow.parquet as pq
from zenml import get_step_context

from saos_workflows.artifacts import ParquetArtifact, execution_identity, open_artifact_file


def input_version(name):
    """Get the exact version registered for a step input.

    args:
        name: Step input name.
    returns:
        The input artifact version.
    """
    version, = get_step_context().inputs[name]
    return version


def read_table(artifact, version, schema=None):
    """Read a workflow table from its producing store.

    args:
        artifact: URI-only Parquet reference.
        version: Registered artifact version.
        schema: Expected Arrow column layout, if fixed by the caller.
    returns:
        Arrow table with the saved footer metadata.
    """
    with open_artifact_file(version, artifact) as source:
        table = pq.read_table(source)
    if schema is not None and not table.schema.equals(schema, check_metadata=False):
        raise ValueError('Input artifact has an incompatible column layout')
    return table


def provenance(schema):
    """Read the SAOS provenance footer from a schema.

    args:
        schema: Arrow schema containing optional footer metadata.
    returns:
        Saved provenance mapping or an empty mapping.
    """
    return json.loads((schema.metadata or {}).get(b'saos.provenance', b'{}'))


def publish_table(table, stage, *, parameters=None, output_name=None):
    """Stage one table for publication without replacing prior artifacts.

    args:
        table: Validated Arrow table to write.
        stage: Public pipeline stage or named intermediate output.
        parameters: Result-affecting settings or source identifiers.
        output_name: ZenML output name for a step that publishes several artifacts.
    returns:
        Local Parquet reference for the configured materializer.
    """
    context = get_step_context()
    metadata = {
        'stage': stage,
        'metadata_version': 2,
        'implementation': execution_identity(),
        'upstream_artifact_ids': {key: [str(item.id) for item in versions] for key, versions in context.inputs.items()},
        'parameters': parameters or {},
    }
    materializer = context.get_output_materializer(output_name)
    with materializer.get_temporary_directory(delete_at_exit=False) as directory:
        path = f'{directory}/{stage}.parquet'
        pq.write_table(table.replace_schema_metadata({
            b'saos.provenance': json.dumps(metadata, allow_nan=False, sort_keys=True).encode('utf-8'),
        }), path, compression='zstd')
        return ParquetArtifact(path)
