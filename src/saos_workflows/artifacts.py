"""ZenML-managed plain Parquet files with reference-only loading."""

from dataclasses import dataclass
from datetime import datetime, timezone
import subprocess

from zenml import get_step_context
from zenml.artifacts.utils import load_artifact_store
from zenml.client import Client
from zenml.enums import ArtifactType
from zenml.materializers.base_materializer import BaseMaterializer
from zenml.io import fileio

from saos_dataset.storage.parquet import judgment_date_range, read_rows, write_rows
from saos_workflows.cancellation import check_stop
from saos_workflows.settings import ExecutionSettings


@dataclass(frozen=True)
class ParquetArtifact:
    """Reference to a plain Parquet object, without loading its rows."""

    uri: str


class ParquetMaterializer(BaseMaterializer):
    """Publish Parquet through the configured local or S3 artifact store."""

    ASSOCIATED_TYPES = (ParquetArtifact,)
    ASSOCIATED_ARTIFACT_TYPE = ArtifactType.DATA

    def save(self, data):
        """Copy a completed local staging file into the managed artifact store.

        args:
            data: Reference to the completed local Parquet file.
        returns:
            None.
        """
        destination = self.uri.rstrip("/") + "/" + data.uri.rsplit("/", 1)[-1]
        if self.artifact_store.glob(self.uri.rstrip("/") + "/*.parquet"):
            raise FileExistsError(f"Artifact already contains a Parquet file: {self.uri}")
        check_stop()
        fileio.copy(data.uri, destination, overwrite=False)

    def load(self, data_type):
        """Resolve the managed object without downloading or reading the table.

        args:
            data_type: Requested Parquet reference type.
        returns:
            Reference to the stored plain Parquet object.
        """
        uri = self.uri.rstrip("/") + "/data.parquet"
        if not self.artifact_store.exists(uri):
            files = self.artifact_store.glob(self.uri.rstrip("/") + "/*.parquet")
            if not files:
                raise FileNotFoundError(uri)
            if len(files) != 1:
                raise ValueError(f"Expected one Parquet file in artifact: {self.uri}")
            uri = files[0]
        return ParquetArtifact(uri)


def execution_identity():
    """Record the supplied image and available producing-checkout identity together.

    args:
        None.
    returns:
        Available Docker tag, Git SHA and branch, with no filesystem paths.
    """
    tag = ExecutionSettings().docker_image_tag
    identity = {"docker_image_tag": tag.strip()} if tag is not None else {}
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--verify", "HEAD"],
            check=True, capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError) as error:
        if identity:
            return identity
        raise RuntimeError(
            "Cannot identify execution code: supply DOCKER_IMAGE_TAG for a container "
            "or run from the project Git checkout."
        ) from error
    identity["git_commit_sha"] = result.stdout.strip()
    try:
        branch = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            check=True, capture_output=True, text=True, timeout=10,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return identity
    identity["git_branch"] = None if branch == "HEAD" else branch
    return identity


def write_artifact(rows, *, stage, parameters, config=None, date_bounds=None):
    """Stage validated rows until ZenML publishes the step output.

    args:
        rows: Judgment rows using the shared dataset schema.
        stage: Pipeline stage responsible for these rows.
        parameters: Result-affecting stage parameters and effective defaults, without paths.
        config: Effective extraction settings, when the stage performs extraction.
        date_bounds: Precomputed output dates when rows are supplied as a stream.
    returns:
        Reference to a staging file cleaned up after step execution.
    """
    check_stop()
    context = get_step_context()
    if date_bounds is None:
        rows = list(rows)
        date_bounds = judgment_date_range(rows)
    bounds = date_bounds
    created = datetime.now(timezone.utc)
    materializer = context.get_output_materializer()
    store_uri = getattr(materializer, "uri", "")
    storage = store_uri.split("://", 1)[0] if "://" in store_uri else "local"
    metadata = {
        "metadata_version": 2,
        "created_at": created.isoformat(),
        "storage_type": storage,
        "judgment_date_range": bounds,
        "implementation": execution_identity(),
        "stage": stage,
        "parameters": parameters,
        "upstream_artifact_ids": {
            name: [str(version.id) for version in versions]
            for name, versions in context.inputs.items()
        },
        "extraction_settings": None,
    }
    if config is not None:
        metadata["extraction_settings"] = {
            key: config[key] for key in (
                "version", "embedding", "target_patterns", "target_fields",
                "system_one", "fields", "metadata_fields", "questions",
                "chunk_characters", "context_characters", "language",
            )
        }
        metadata["extraction_settings"]["processing"] = {
            "debug": config["processing"]["debug"],
        }
    with materializer.get_temporary_directory(delete_at_exit=False) as directory:
        date_label = (f"{bounds['start_date']}_to_{bounds['end_date']}"
                      if bounds["start_date"] else "dates_unknown")
        path = f"{directory}/{created:%Y-%m-%d_%H-%M-%S}Z_{storage}_{stage}_{date_label}.parquet"
        write_rows(path, rows, metadata=metadata)
        return ParquetArtifact(path)


def read_artifact(artifact):
    """Read stage input from its producing store, not the selected output store.

    args:
        artifact: Explicitly selected managed Parquet reference.
    returns:
        Validated stage rows in their original order.
    """
    version, = get_step_context().inputs["cases"]
    with open_artifact_file(version, artifact) as source:
        return read_rows(source)


def open_artifact_file(version, artifact):
    """Open an exact artifact reference through its registered ZenML store.

    args:
        version: Registered upstream or catalogue artifact version.
        artifact: URI-only reference loaded for that version.
    returns:
        Seekable binary stream owned by the caller.
    """
    store_id = version.artifact_store_id
    store = load_artifact_store(store_id) if store_id else Client().active_stack.artifact_store
    return store.open(artifact.uri, "rb")
