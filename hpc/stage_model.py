"""Prepare network-dependent resources in the CPU allocation."""

import argparse
from pathlib import Path

from huggingface_hub import snapshot_download

from saos_dataset.extraction.model.configuration import load_config
from saos_dataset.extraction.model.gguf import FILE_HASHES, MODEL_IDENTITY, verify_snapshot
from saos_dataset.processing.localities import load_locality_context


def main():
    """Fetch missing pinned model files and the configured locality snapshot.

    args:
        None; command-line arguments identify the model and config directories.
    returns:
        None.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model_dir", type=Path)
    parser.add_argument("config_dir", type=Path)
    args = parser.parse_args()
    config = load_config(args.config_dir)
    missing = [name for name in FILE_HASHES if not (args.model_dir / name).is_file()]
    if missing:
        snapshot_download(MODEL_IDENTITY["repository"], revision=MODEL_IDENTITY["revision"],
                          local_dir=args.model_dir, allow_patterns=missing, max_workers=1)
    verify_snapshot(args.model_dir)
    load_locality_context(config["metadata_fields"], config["paths"]["localities_path"],
                          config["processing"]["timeout"])


if __name__ == "__main__":
    main()
