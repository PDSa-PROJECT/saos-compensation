"""Model lifecycle and extraction of a fixed local raw-data snapshot."""

import asyncio
import json
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from saos_dataset.clients.basal import open_extractor
from saos_dataset.extraction.quality import admission_decision
from saos_dataset.storage.checkpoints import load_checkpoint, save_checkpoint
from saos_dataset.storage.files import StorageLimitError, output_limit
from saos_dataset.storage.records import remove_pending, save_pending, write_result
from .source import records_from_raw
from .metadata import add_metadata_features
# Temporarily disabled: restore with the locality-loading call below.
# from .localities import load_locality_context

def check_device(device):
    """
    Require the requested PyTorch backend to be available before inference.

    args:
        device: Explicit CPU or accelerator selection.

    returns:
        None.
    """
    try:
        import torch
    except (ImportError, OSError) as error:
        raise RuntimeError(
            "PyTorch could not be loaded. Install --extra pytorch-macos on macOS or run uv sync --locked for CPU "
            "or --extra pytorch-cuda-linux for CUDA on Linux."
        ) from error
    if device == "cuda" and (
        torch.version.cuda is None or not torch.cuda.is_available()
    ):
        raise RuntimeError(
            "CUDA was requested but is unavailable. On Linux, install --extra pytorch-cuda-linux "
            "and check the NVIDIA driver and GPU visibility, or set device: cpu."
        )

    if device == "mps" and not torch.backends.mps.is_available():
        raise RuntimeError(
            "MPS was requested but is unavailable. Install --extra pytorch-macos on Apple Silicon, or set device: cpu."
        )


async def run(config, *, extractor=None, record_source=None):
    """
    Execute the configured pipeline within the cumulative output-size budget.

    args:
        config: Effective extraction and local processing settings.
        extractor: Optional async context yielding a judgment extraction callable.
        record_source: Optional resumable judgment iterator factory.

    returns:
        None.
    """
    directory = Path(config["processing"]["output_path"])
    source = Path(config["processing"]["input_path"]).resolve()
    destination = directory.resolve()
    if source == destination or source in destination.parents or destination in source.parents:
        raise ValueError("Processing input and output directories must not overlap")
    try:
        with output_limit(directory, config["processing"]["max_gib"]):
            await process(config, extractor=extractor, record_source=record_source)
    except StorageLimitError as error:
        print(
            f"{error}. Increase max_gib to continue from checkpoint.json.", flush=True
        )


async def process(config, *, extractor=None, record_source=None):
    """
    Resume local processing and extract configured features and monetary targets.

    args:
        config: Effective extraction and local processing settings.
        extractor: Optional async context yielding a judgment extraction callable.
        record_source: Optional resumable judgment iterator factory.

    returns:
        None.
    """
    from saos_dataset.extraction.model import decisions

    directory = Path(config["processing"]["output_path"])
    checkpoint = load_checkpoint(config)
    if checkpoint["complete"]:
        print("No pending judgments in this processing snapshot.", flush=True)
        return
    model_cache = Path(config["paths"]["model_cache_path"])
    for cache in (model_cache, Path(config["paths"]["encoder_cache_path"])):
        if config["processing"]["max_gib"] and cache.resolve().is_relative_to(
            directory.resolve()
        ):
            raise ValueError(
                f"{cache.name} must be outside output_path when max_gib is enabled"
            )
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    check_device(config["system_one"]["device"])
    check_device(config["embedding"]["device"])
    save_checkpoint(directory, checkpoint)
    # Temporarily disabled to avoid the Geoportal download during inference.
    # localities = load_locality_context(
    #     config["metadata_fields"], config["paths"]["localities_path"], config["processing"]["timeout"]
    # )
    localities = None
    if "court_locality_size" in config["metadata_fields"]:
        raise ValueError("court_locality_size is temporarily disabled; remove it from metadata_fields")
    if localities is not None:
        digest = localities[2]["sha256"]
        if checkpoint["localities_sha256"] not in (None, digest):
            raise ValueError(
                "GUGiK snapshot changed since the checkpoint; use a different output_path"
            )
        checkpoint["localities_sha256"] = digest
        save_checkpoint(directory, checkpoint)
    if extractor is None:
        extractor = open_extractor(config, model_cache)
    record_source = records_from_raw if record_source is None else record_source
    decisions.REQUEST_COUNTS.update(cached=0, computed=0)
    summary = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "run_id": run_id,
        "dataset_id": checkpoint["dataset_id"],
        "config": config,
        "engine_version": "2.4.1",
        "processed": 0,
        "confirmed_awards": 0,
        "rejected_records": 0,
        "complete": False,
    }
    try:
        async with extractor as extract_record:
            with closing(record_source(config["processing"], checkpoint, run_id)) as records:
                for record in records:
                    identifier = record["id"]
                    pending = save_pending(directory, record, config)
                    cache_token = decisions.DECISION_CACHE.set(pending / "decisions")
                    token = decisions.MODEL_CALLS.set(
                        [] if config["processing"]["debug"] else None
                    )
                    try:
                        result = await extract_record(record["text"], identifier)
                        if config["processing"]["debug"]:
                            result["model_calls"] = decisions.MODEL_CALLS.get()
                    finally:
                        decisions.MODEL_CALLS.reset(token)
                        decisions.DECISION_CACHE.reset(cache_token)
                    retained, reason = admission_decision(result, config)
                    if not retained:
                        record["rejected"] = True
                        summary["rejected_records"] += 1
                        remove_pending(pending)
                        print(f"Rejected judgment {identifier}: {reason}", flush=True)
                        continue
                    result["source_text"] = record["text"]
                    add_metadata_features(
                        result, record, config["metadata_fields"], localities
                    )
                    write_result(result, directory / str(identifier), config)
                    remove_pending(pending)
                    summary["processed"] += 1
                    summary["confirmed_awards"] += int(
                        result["award"].get("confirmed", False)
                    )
                    if reason is not None:
                        print(
                            f"Saved debug judgment {identifier}: {reason}",
                            flush=True,
                        )
                    else:
                        print(f"Filtered judgment {identifier}", flush=True)
        summary["complete"] = True
    except asyncio.CancelledError:
        summary["interrupted"] = True
        raise
    except Exception as error:
        summary["error"] = str(error)
        raise
    finally:
        summary["requests"] = decisions.REQUEST_COUNTS.copy()
        print(
            json.dumps(
                {key: value for key, value in summary.items() if key != "config"},
                ensure_ascii=False,
            ),
            flush=True,
        )
