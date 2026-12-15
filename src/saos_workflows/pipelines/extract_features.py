"""Apply existing Basal predictors and admission to target-enriched rows."""

import asyncio
import json
from pathlib import Path

from pydantic import StrictBool
from zenml import pipeline, step
from zenml.client import Client

from saos_dataset.clients.basal import open_server
from saos_dataset.extraction.basal_filtering import extract_predictors
from saos_dataset.extraction.model.configuration import load_config
from saos_dataset.extraction.quality import admission_decision, target_rejection_reason
from saos_dataset.processing.metadata import add_metadata_features
# Temporarily disabled: restore with the locality-loading call below.
# from saos_dataset.processing.localities import load_locality_context
from saos_dataset.processing.pipeline import check_device
from saos_dataset.storage.parquet import selected_record

from saos_workflows.artifacts import ParquetArtifact, ParquetMaterializer, read_artifact, write_artifact
from saos_workflows.cancellation import check_stop
from saos_workflows.settings import RowLimit, RowSelectionSettings
from saos_workflows.progress import log_progress


async def extract_feature_rows(rows, config, server, *, localities=None, extractor=None):
    """Apply existing predictor and admission rules without repeating target matching.

    args:
        rows: Target-enriched judgment mappings with original source rows intact.
        config: Validated extraction settings.
        server: Existing async Basal inference server, or a controlled fake.
        localities: Optional locality matching context for configured metadata.
        extractor: Optional async target-prepared predictor callable.
    returns:
        Judgment mappings preserving every source row and feature decision.
    """
    extractor = extract_predictors if extractor is None else extractor
    output = []
    log_progress("extract_features", f"Processing {len(rows)} input rows")
    for index, row in enumerate(rows, start=1):
        check_stop()
        log_progress("extract_features", f"Judgment {row['saos_id']} ({index}/{len(rows)})")
        if row["selection_status"] != "selected":
            log_progress("extract_features", f"Skipped: {row['rejection_reason'] or row['selection_status']}")
            output.append({**row, "eligible": False})
            continue
        if row["features_json"] is not None or row["eligible"] is not None:
            raise ValueError(f"Features already present for SAOS ID {row['saos_id']}")
        if row["target_json"] is None:
            raise ValueError(f"Missing target extraction for SAOS ID {row['saos_id']}")
        award = json.loads(row["target_json"])
        target_reason = target_rejection_reason(award, config)
        if award.get("excluded") or (target_reason and not config["processing"]["debug"]):
            log_progress("extract_features", f"Skipped: {target_reason or award.get('status')}")
            output.append({**row, "eligible": False, "features_json": json.dumps({
                "feature_status": "skipped", "feature_reason": target_reason or award.get("status")
            }, ensure_ascii=False)})
            continue
        record = selected_record(row)
        result = await extractor(server, record["text"], config, row["saos_id"], award)
        retained, reason = admission_decision(result, config)
        accepted = reason is None
        log_progress("extract_features", f"Rejected: {reason}" if reason else "Features accepted")
        if retained:
            add_metadata_features(result, record, config["metadata_fields"], localities)
        payload = {key: value for key, value in result.items() if key != "award"}
        payload.update(feature_status="accepted" if accepted else "rejected", feature_reason=reason)
        output.append({**row, "features_json": json.dumps(payload, ensure_ascii=False, allow_nan=False),
                       "eligible": accepted})
    return output


async def extract_with_worker(rows, config):
    """Reuse one local Basal worker and optional locality snapshot for selected cases.

    args:
        rows: Explicitly selected target-enriched judgment mappings.
        config: Validated processing and model configuration.
    returns:
        Feature-enriched judgment mappings.
    """
    check_stop()
    if not any(
        row["selection_status"] == "selected"
        and row["target_json"] is not None
        and not json.loads(row["target_json"]).get("excluded")
        and (config["processing"]["debug"] or target_rejection_reason(json.loads(row["target_json"]), config) is None)
        for row in rows
    ):
        return await extract_feature_rows(rows, config, None)
    # Temporarily disabled to avoid the Geoportal download during inference.
    # localities = load_locality_context(
    #     config["metadata_fields"], config["paths"]["localities_path"], config["processing"]["timeout"]
    # )
    localities = None
    if "court_locality_size" in config["metadata_fields"]:
        raise ValueError("court_locality_size is temporarily disabled; remove it from metadata_fields")
    check_stop()
    check_device(config["system_one"]["device"])
    log_progress("extract_features", f"Starting Basal worker on {config['system_one']['device']}")
    async with open_server(config["system_one"], Path(config["paths"]["model_cache_path"])) as server:
        log_progress("extract_features", "Basal worker ready")
        return await extract_feature_rows(rows, config, server, localities=localities)


@step(enable_cache=False, output_materializers=ParquetMaterializer)
def extract_features_step(cases: ParquetArtifact, config_dir: str | None = None,
                          max_rows: RowLimit | None = None, drop_rejected: StrictBool = False) -> ParquetArtifact:
    """Publish predictors and admission decisions as managed Parquet.

    args:
        cases: Explicitly selected target-enriched artifact.
        config_dir: Optional existing processing YAML directory.
        max_rows: First input rows to process in stored order, or None for all.
        drop_rejected: Retain only eligible rows, including under debug.
    returns:
        Parquet reference published through the configured artifact store.
    """
    check_stop()
    options = RowSelectionSettings(max_rows=max_rows, drop_rejected=drop_rejected)
    config = load_config(config_dir)
    log_progress("extract_features", "Reading input artifact")
    result = asyncio.run(extract_with_worker(read_artifact(cases)[:options.max_rows], config))
    if options.drop_rejected:
        result = [row for row in result if row["eligible"] is True]
    log_progress("extract_features", f"Publishing {len(result)} rows")
    return write_artifact(result, stage="extract_features", parameters=options.model_dump(), config=config)


@pipeline
def extract_features(artifact_id: str, config_dir: str | None = None,
                     max_rows: RowLimit | None = None, drop_rejected: StrictBool = False) -> ParquetArtifact:
    """Track source-grounded feature extraction and admission.

    args:
        artifact_id: Exact target artifact-version UUID, never implicit latest.
        config_dir: Optional existing processing YAML directory.
        max_rows: Positive input row limit applied before worker startup, or None for all.
        drop_rejected: Omit ineligible rows after processing the chosen input prefix.
    returns:
        Published feature-enriched artifact output.
    """
    return extract_features_step(cases=Client().get_artifact_version(artifact_id), config_dir=config_dir,
                                 max_rows=max_rows, drop_rejected=drop_rejected)
