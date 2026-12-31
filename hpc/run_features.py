"""Register a local target Parquet, run the ZenML feature stage, and export it."""

import argparse
from pathlib import Path
import shutil

import pyarrow.parquet as pq
from zenml import save_artifact
from zenml.client import Client

from saos_dataset.extraction.model.configuration import load_config
from saos_workflows.artifacts import ParquetArtifact, ParquetMaterializer
from saos_workflows.pipelines.extract_features import extract_features


def run_features(source, output, config_dir):
    """Run the existing feature pipeline without changing rows or awards.

    args:
        source: Input Find Targets Parquet path.
        output: New exported feature Parquet path.
        config_dir: Processing YAML directory.
    returns:
        None.
    """
    source = source.resolve(strict=True)
    if output.exists():
        raise FileExistsError(output)
    config = load_config(config_dir)
    if config["system_one"]["mode"] != "gguf":
        raise ValueError("The Rysy launcher requires BASAL_MODE=gguf")
    if "court_locality_size" in config["metadata_fields"]:
        cache = Path(config["paths"]["localities_path"])
        if not all((cache / name).is_file() for name in ("OT_ADMS_P.gpkg", "OT_ADMS_P.meta.json")):
            raise FileNotFoundError("Prepare the GUGiK locality snapshot before running the GPU job")
    stack = Client().active_stack
    if stack.orchestrator.flavor != "local" or stack.artifact_store.flavor != "local":
        raise ValueError("The Rysy launcher requires a local ZenML stack")
    version = save_artifact(ParquetArtifact(str(source)), name="rysy_find_targets",
                            materializer=ParquetMaterializer, extract_metadata=False,
                            include_visualizations=False)
    run = extract_features(artifact_id=str(version.id), config_dir=str(config_dir), drop_rejected=False)
    artifact = run.steps["extract_features_step"].outputs["output"][0].load()
    columns = ["saos_id", "target_total_pln", "target_json"]
    if not pq.read_table(source, columns=columns).equals(pq.read_table(artifact.uri, columns=columns)):
        raise RuntimeError("The feature stage changed input rows or targets")
    with Path(artifact.uri).open("rb") as published, output.open("xb") as exported:
        shutil.copyfileobj(published, exported)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--config-dir", type=Path, default=Path("configs/dataset/processing"))
    args = parser.parse_args()
    run_features(args.source, args.output, args.config_dir)
