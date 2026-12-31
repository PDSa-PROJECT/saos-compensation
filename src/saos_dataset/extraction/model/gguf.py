"""Pinned GGUF snapshot validation and mandatory CUDA layer offload."""

import hashlib
import importlib.metadata
from pathlib import Path
import re
import sys

WEIGHTS = "basal-2.0-4.5B-Q8_0.gguf"
CALIBRATION = "CALIBRATION.llamacpp.json"
FILE_HASHES = {
    WEIGHTS: "62122aefc1aeab911b34b99c21881cdabf3e9ea6ff712b1ad9a2fb856aaaef06",
    CALIBRATION: "16b3664bcdf184acb2c140e52199ea76a5d10f0055bc191999ea253775499525",
    "basal.json": "7604559595d509bf29defa40e8394a0b611d05ce3cd0fca0938a3ee6627a1493",
    "chat_template.jinja": "a805e50fed68938a076b07e2e602639611b50b1ced0e50f11eb92f1ba25be4dc",
    "tokenizer.json": "20f059c5ba108cc6e4d59df55be30e73c30b86ff7aab314362bfa4eff1e21657",
    "tokenizer_config.json": "b90dd402080d2558a60b82033d71e3c1ef750e0811709ae166c0f7d3fa0693cd",
}
MODEL_IDENTITY = {
    "repository": "Remek/basal-2.0-4.5B-GGUF",
    "revision": "c8996b389cd7adb6064dd3a8a39de40b88ad73e5",
    "engine_version": "2.4.1",
    "llama_cpp_python_version": "0.3.36",
    "cuda": "12.1",
    "files": FILE_HASHES,
}
_LOG_CALLBACK = None


def verify_snapshot(directory):
    """Verify all inference files against the pinned model revision.

    args:
        directory: Local snapshot directory; never downloaded by this function.
    returns:
        Resolved snapshot path.
    """
    directory = Path(directory).resolve(strict=True)
    for name, expected in FILE_HASHES.items():
        with (directory / name).open("rb") as source:
            actual = hashlib.file_digest(source, "sha256").hexdigest()
        if actual != expected:
            raise ValueError(f"GGUF snapshot checksum mismatch: {name}")
    # These optional files can override the pinned tokenizer/model metadata.
    for name in ("config.json", "special_tokens_map.json", "added_tokens.json"):
        if (directory / name).exists():
            raise ValueError(f"Unpinned GGUF metadata: {name}")
    return directory


def create_gguf_server(model, directory, server_type, parser):
    """Start the pinned server and reject missing CUDA or partial GPU offload.

    args:
        model: Effective inference settings, including pinned GGUF identity.
        directory: Verified local snapshot path.
        server_type: Basal Server constructor.
        parser: Basal argument parser factory.
    returns:
        Server with all 61 model layers resident on the GPU.
    """
    global _LOG_CALLBACK
    if model["device"] != "cuda" or model["model"] != "Remek/basal-2.0-4.5B":
        raise ValueError("GGUF requires the full Basal 2.0 4.5B model on CUDA")
    for package, version in (("basal", "2.4.1"), ("llama-cpp-python", "0.3.36")):
        if importlib.metadata.version(package) != version:
            raise RuntimeError(f"GGUF requires {package}=={version}")
    import llama_cpp

    llama_cpp.llama_backend_init()
    info = llama_cpp.llama_print_system_info().decode()
    print(info, flush=True)
    if not llama_cpp.llama_supports_gpu_offload() or "CUDA" not in info.upper():
        raise RuntimeError("CUDA llama.cpp backend is required")
    counts = []

    @llama_cpp.llama_log_callback
    def capture_log(level, message, user_data):
        """Capture the native model-load confirmation while retaining diagnostics.

        args:
            level: Native log severity.
            message: Native UTF-8 message.
            user_data: Unused callback context.
        returns:
            None.
        """
        text = message.decode("utf-8", errors="replace")
        match = re.search(r"offloaded\s+(\d+)/(\d+)\s+layers\s+to\s+GPU", text, re.I)
        if match:
            counts.append(tuple(map(int, match.groups())))
        if match or "cuda" in text.lower() or level in (3, 4):
            print(text, end="" if text.endswith("\n") else "\n", file=sys.stderr, flush=True)

    _LOG_CALLBACK = capture_log  # Native callbacks must outlive the model.
    llama_cpp.llama_log_set(capture_log, None)
    args = parser().parse_args([
        "--model", str(directory), "--mode", "gguf", "--device", "cpu",
        "--gguf", str(Path(directory) / WEIGHTS),
        "--calibration", str(Path(directory) / CALIBRATION),
        "--template-prefix", model["template_prefix"], "--name", model["model"],
        "--context-overflow", model["context_overflow"],
    ])
    # Basal uses CPU Torch for host-side code; GGUFBackend defaults to n_gpu_layers=-1.
    server = server_type(args)
    if not counts or counts[-1] != (61, 61):
        raise RuntimeError(f"Full GPU layer offload was not confirmed: {counts}")
    print("Basal GGUF: 61/61 layers on CUDA", flush=True)
    return server
