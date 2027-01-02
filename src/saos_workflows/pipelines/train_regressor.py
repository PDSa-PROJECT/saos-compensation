"""Train and publish a baseline from a saved tabular case matrix."""

from typing import Annotated

import sklearn
from zenml import pipeline, step
from zenml.artifacts.artifact_config import ArtifactConfig
from zenml.client import Client
from zenml.enums import ArtifactType
from zenml.materializers.cloudpickle_materializer import CloudpickleMaterializer

from saos_dataset.storage.cases import TRAINING_SCHEMA
from saos_dataset.training import fit_dummy_regressor
from saos_workflows.artifacts import ParquetArtifact
from saos_workflows.tables import input_version, provenance, read_table


@step(enable_cache=False, output_materializers=CloudpickleMaterializer)
def train_regressor_step(prepared: ParquetArtifact) -> Annotated[
    dict, ArtifactConfig(name='model', artifact_type=ArtifactType.MODEL),
]:
    """Fit the dummy regressor and record the exact input artifact version.

    args:
        prepared: Registered tabular Parquet from prepare_training_data.
    returns:
        Fitted baseline, its training input UUID and the scikit-learn version.
    """
    version = input_version('prepared')
    table = read_table(prepared, version, TRAINING_SCHEMA)
    saved = provenance(table.schema)
    if saved.get('stage') != 'prepare_training_data' or saved.get('parameters', {}).get('include_text') is not False:
        raise ValueError('Training requires a tabular prepare_training_data artifact')
    return {
        'estimator': fit_dummy_regressor(table),
        'prepared_artifact_id': str(version.id),
        'sklearn_version': sklearn.__version__,
    }


@pipeline
def train_regressor(prepared_artifact_id: str) -> dict:
    """Publish a baseline from a single explicitly selected matrix version.

    args:
        prepared_artifact_id: Exact prepare_training_data Parquet artifact-version UUID.
    returns:
        Versioned model bundle produced by the training step.
    """
    return train_regressor_step(Client().get_artifact_version(prepared_artifact_id))
