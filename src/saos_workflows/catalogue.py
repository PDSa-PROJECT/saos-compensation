"""Readable input choices backed by exact registered ZenML artifact versions."""

from datetime import datetime, timezone
import json

import pyarrow.parquet as pq
from zenml.client import Client

from saos_dataset.storage.cases import CASE_FEATURE_SCHEMA, CASE_SCHEMA
from saos_dataset.storage.parquet import HISTORICAL_SCHEMAS, SCHEMA
from saos_workflows.artifacts import open_artifact_file


def list_stage_datasets(stage):
    """List registered stage outputs newest first, reading only Parquet footers.

    args:
        stage: Upstream collection or target pipeline name.
    returns:
        Readable-label-to-UUID mapping and explicit unavailable-artifact messages.
    """
    layouts = {"collect_cases": (SCHEMA, *HISTORICAL_SCHEMAS), "find_targets": (SCHEMA, *HISTORICAL_SCHEMAS),
               "build_case_dataset": (CASE_SCHEMA,), "extract_features": (CASE_FEATURE_SCHEMA,)}
    if stage not in layouts:
        raise ValueError(f"Unsupported input stage: {stage}")
    client = Client()
    choices = {}
    errors = []
    page_number = 1
    while True:
        page = client.list_artifact_versions(
            name=f"{stage}::{stage}_step::output", sort_by="desc:created",
            page=page_number, size=100, hydrate=True,
        )
        for version in page.items:
            try:
                reference = version.load()
                with open_artifact_file(version, reference) as source:
                    footer = pq.read_metadata(source)
                if not any(footer.schema.to_arrow_schema().equals(schema, check_metadata=False)
                            for schema in layouts[stage]):
                    raise ValueError("Incompatible stage schema")
                provenance = json.loads((footer.metadata or {}).get(b"saos.provenance", b"{}"))
                if provenance.get("stage", stage) != stage:
                    raise ValueError("Stored provenance does not match the producing stage")
                created = (datetime.fromisoformat(provenance["created_at"])
                           if provenance.get("created_at") else version.created)
                if created.tzinfo is None:
                    created = created.replace(tzinfo=timezone.utc)
                storage = reference.uri.split("://", 1)[0] if "://" in reference.uri else "local"
                label = f"{created.astimezone(timezone.utc):%Y-%m-%d %H:%M:%S} UTC | {storage} | {stage} | {footer.num_rows:,} rows"
                parameters = provenance.get("judgment_date_range") or provenance.get("parameters", {})
                if parameters.get("start_date") and parameters.get("end_date"):
                    label += f" | judgments {parameters['start_date']} to {parameters['end_date']}"
                unique = label
                number = 2
                while unique in choices:
                    unique = f"{label} (#{number})"
                    number += 1
                choices[unique] = str(version.id)
            except (OSError, ValueError, TypeError, AttributeError, RuntimeError, KeyError) as error:
                errors.append(f"Cannot read {stage} dataset from {version.created}: {error}")
        if page_number >= page.total_pages:
            break
        page_number += 1
    return choices, errors
