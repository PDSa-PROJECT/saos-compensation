"""Publish judgment targets with distinct v1 and v2 extraction contracts."""

import asyncio
import json
from decimal import Decimal

from pydantic import StrictBool
from zenml import pipeline, step
from zenml.client import Client

from saos_dataset.extraction.model.configuration import load_config
from saos_dataset.extraction.quality import target_rejection_reason
from saos_dataset.extraction.targets.amounts import extract_award
from saos_dataset.extraction.targets.compensation import DEFINITION, extract_compensation
from saos_dataset.storage.parquet import selected_record

from saos_workflows.artifacts import ParquetArtifact, ParquetMaterializer, read_artifact, write_artifact
from saos_workflows.settings import RowLimit, RowSelectionSettings
from saos_workflows.progress import log_progress


async def find_target_rows(rows, config, *, extractor=None):
    """Enrich selected rows without loading Basal or changing source columns.

    args:
        rows: Input judgment mappings with the shared ten-column schema.
        config: Validated extraction configuration.
        extractor: Optional async target extractor for controlled model-free runs.
    returns:
        Judgment mappings with target context and amount populated.
    """
    extractor = extract_award if extractor is None else extractor
    async def resolve(row):
        """Adapt the legacy extractor and validator to one source row.

        args:
            row: Selected judgment mapping.
        returns:
            Award JSON and rejection reason.
        """
        record = selected_record(row)
        award = await extractor(None, record["text"], [], config)
        return award, target_rejection_reason(award, config)

    return await enrich_target_rows(rows, resolve, stage="find_targets")


async def find_target_rows_v2(rows):
    """Attach only current non-pecuniary compensation to selected judgments.

    args:
        rows: Input judgment mappings with the shared schema.
    returns:
        Enriched output rows without overwriting the input.
    """
    async def resolve(row):
        """Convert source-backed v2 results to the shared award representation.

        args:
            row: Selected judgment mapping.
        returns:
            Award JSON and rejection reason.
        """
        status, amount, evidence = extract_compensation(
            row.get("ruling_text"), row.get("reasoning_text"), judgment_text=row.get("judgment_text"),
        )
        award = {"suma": str(amount) if amount is not None else None, "confirmed": amount is not None,
                 "status": status, "evidence": evidence, "target_definition": DEFINITION}
        return award, status if amount is None else None

    return await enrich_target_rows(rows, resolve, stage="find_targets_v2")


async def enrich_target_rows(rows, resolve, *, stage):
    """Share admission, progress, and output serialization between versions.

    args:
        rows: Input judgment mappings.
        resolve: Async row-specific target resolver.
        stage: Stage identifier for logs.
    returns:
        Output judgments, preserving source and selection data.
    """
    output = []
    log_progress(stage, f"Processing {len(rows)} input rows")
    for index, row in enumerate(rows, start=1):
        log_progress(stage, f"Judgment {row['saos_id']} ({index}/{len(rows)})")
        if row["selection_status"] != "selected":
            log_progress(stage, f"Skipped: {row['rejection_reason'] or row['selection_status']}")
            output.append(dict(row))
            continue
        if row["target_json"] is not None or row["target_total_pln"] is not None:
            raise ValueError(f"Target already present for SAOS ID {row['saos_id']}")
        award, reason = await resolve(row)
        log_progress(stage, f"Unconfirmed: {reason}" if reason else "Target confirmed")
        output.append({**row, "target_json": json.dumps({**award, "target_reason": reason}, ensure_ascii=False, allow_nan=False),
                       "target_total_pln": Decimal(str(award["suma"])) if reason is None else None})
    return output


def publish_targets(cases, options, extract, *, stage, config=None, target_definition=None):
    """Read an input prefix and publish the versioned target output.

    args:
        cases: Input artifact reference.
        options: Validated row selection settings.
        extract: Async version-specific row extractor.
        stage: Pipeline stage identifier.
        config: Legacy extraction configuration, if applicable.
        target_definition: Versioned contract for a new target definition.
    returns:
        Published target Parquet reference.
    """
    log_progress(stage, "Reading input artifact")
    source = read_artifact(cases)[:options.max_rows]
    rows = asyncio.run(extract(source) if config is None else extract(source, config))
    if options.drop_rejected:
        rows = [row for row in rows
                if row["selection_status"] == "selected" and row["target_total_pln"] is not None]
    log_progress(stage, f"Publishing {len(rows)} rows")
    parameters = options.model_dump()
    if target_definition is not None:
        parameters["target_definition"] = target_definition
    return write_artifact(rows, stage=stage, parameters=parameters, config=config)


@step(enable_cache=False, output_materializers=ParquetMaterializer)
def find_targets_step(cases: ParquetArtifact, config_dir: str | None = None,
                      max_rows: RowLimit | None = None, drop_rejected: StrictBool = False) -> ParquetArtifact:
    """Enrich an explicitly selected managed Parquet artifact with targets.

    args:
        cases: Explicitly selected collection artifact.
        config_dir: Optional existing processing YAML directory.
        max_rows: First input rows to process in stored order, or None for all.
        drop_rejected: Retain only selected rows with confirmed targets, including zero.
    returns:
        Parquet reference published through the configured artifact store.
    """
    options = RowSelectionSettings(max_rows=max_rows, drop_rejected=drop_rejected)
    return publish_targets(cases, options, find_target_rows, stage="find_targets", config=load_config(config_dir))


@step(enable_cache=False, output_materializers=ParquetMaterializer)
def find_targets_v2_step(cases: ParquetArtifact, max_rows: RowLimit | None = None,
                         drop_rejected: StrictBool = False) -> ParquetArtifact:
    """Publish only non-pecuniary compensation, with a separate stage identity.

    args:
        cases: Explicitly selected collection artifact.
        max_rows: Input prefix length, or None for all.
        drop_rejected: Omit unresolved rows, but retain confirmed zero.
    returns:
        Published judgment-level v2 artifact.
    """
    options = RowSelectionSettings(max_rows=max_rows, drop_rejected=drop_rejected)
    return publish_targets(cases, options, find_target_rows_v2, stage="find_targets_v2", target_definition=DEFINITION)


@pipeline
def find_targets(artifact_id: str, config_dir: str | None = None,
                 max_rows: RowLimit | None = None, drop_rejected: StrictBool = False) -> ParquetArtifact:
    """Run target extraction independently on one selected artifact version.

    args:
        artifact_id: Exact collection artifact-version UUID, never implicit latest.
        config_dir: Optional existing processing YAML directory.
        max_rows: Positive input row limit applied before extraction, or None for all.
        drop_rejected: Omit unsuccessful rows after processing the chosen input prefix.
    returns:
        Published target-enriched artifact output.
    """
    return find_targets_step(cases=Client().get_artifact_version(artifact_id), config_dir=config_dir,
                             max_rows=max_rows, drop_rejected=drop_rejected)


@pipeline
def find_targets_v2(artifact_id: str, max_rows: RowLimit | None = None,
                    drop_rejected: StrictBool = False) -> ParquetArtifact:
    """Extract current non-pecuniary compensation from a collection artifact.

    args:
        artifact_id: Exact collection artifact-version UUID.
        max_rows: Input prefix length, or None for all.
        drop_rejected: Omit unresolved rows, but retain a supported zero.
    returns:
        Published v2 artifact without modifying the collection or v1 outputs.
    """
    return find_targets_v2_step(cases=Client().get_artifact_version(artifact_id),
                                max_rows=max_rows, drop_rejected=drop_rejected)
