"""GGUF configuration, snapshot integrity, offload and cache boundaries."""

import asyncio
import copy
import hashlib
import sys
from types import SimpleNamespace

import pytest

from saos_dataset.extraction.model.configuration import load_config
from saos_dataset.extraction.model import decisions, gguf


def test_gguf_requires_full_model_cuda_and_path(monkeypatch):
    """Reject incompatible modes before opening a model or starting inference.

    args:
        monkeypatch: Scoped runtime overrides.
    returns:
        None.
    """
    monkeypatch.setenv("BASAL_MODE", "gguf")
    with pytest.raises(ValueError, match="GGUF requires"):
        load_config()
    monkeypatch.setenv("BASAL_DEVICE", "cuda")
    monkeypatch.setenv("BASAL_GGUF_PATH", "/models/full")
    config = load_config()
    model = config["system_one"]
    assert model["mode"] == "gguf" and model["gguf"] == gguf.MODEL_IDENTITY
    assert config["paths"]["model_cache_path"] == "/models/full"
    assert "/models/full" not in repr(model)
    monkeypatch.setenv("BASAL_MODEL", "Remek/basal-2.0-mini")
    with pytest.raises(ValueError, match="GGUF requires"):
        load_config()


def test_snapshot_rejects_missing_changed_and_unpinned_files(tmp_path, monkeypatch):
    """Validate file contents rather than trusting filenames or cached directories.

    args:
        tmp_path: Small synthetic snapshot directory.
        monkeypatch: Controlled expected hashes.
    returns:
        None.
    """
    monkeypatch.setattr(gguf, "FILE_HASHES", {"weights.gguf": hashlib.sha256(b"model").hexdigest()})
    with pytest.raises(FileNotFoundError):
        gguf.verify_snapshot(tmp_path)
    (tmp_path / "weights.gguf").write_bytes(b"model")
    assert gguf.verify_snapshot(tmp_path) == tmp_path
    (tmp_path / "config.json").write_text("{}")
    with pytest.raises(ValueError, match="Unpinned"):
        gguf.verify_snapshot(tmp_path)
    (tmp_path / "weights.gguf").write_bytes(b"changed")
    with pytest.raises(ValueError, match="checksum"):
        gguf.verify_snapshot(tmp_path)


@pytest.mark.parametrize("offload", [b"offloaded 61/61 layers to GPU", b"offloaded 60/61 layers to GPU", b""])
def test_server_requires_full_offload(monkeypatch, offload):
    """Keep host-side Torch on CPU while requiring complete CUDA model offload.

    args:
        monkeypatch: Fake native library and package versions.
        offload: Native load diagnostic.
    returns:
        None.
    """
    from argparse import ArgumentParser

    def parser():
        """Simulate the Basal parser without requiring the optional package.

        args:
            None.
        returns:
            Parser accepting the expected Basal options.
        """
        result = ArgumentParser()
        for name in ("model", "mode", "device", "gguf", "calibration", "template-prefix", "name", "context-overflow"):
            result.add_argument(f"--{name}", required=True)
        return result

    callbacks = []
    native = SimpleNamespace(
        llama_backend_init=lambda: None, llama_print_system_info=lambda: b"CUDA: sm_70",
        llama_supports_gpu_offload=lambda: True, llama_log_callback=lambda fn: fn,
        llama_log_set=lambda callback, context: callbacks.append(callback),
    )
    monkeypatch.setitem(sys.modules, "llama_cpp", native)
    monkeypatch.setattr(gguf.importlib.metadata, "version", lambda name: "2.4.1" if name == "basal" else "0.3.36")
    model = {**load_config()["system_one"], "mode": "gguf", "device": "cuda"}

    def server(args):
        """Check real Basal parser arguments and simulate native layer reporting.

        args:
            args: Parsed Basal command arguments.
        returns:
            Fake server.
        """
        assert args.mode == "gguf" and args.device == "cpu"
        assert args.gguf == "/models/" + gguf.WEIGHTS
        assert args.calibration == "/models/" + gguf.CALIBRATION
        assert args.context_overflow == model["context_overflow"]
        callbacks[0](4, offload, None)
        return SimpleNamespace()

    if b"61/61" in offload:
        gguf.create_gguf_server(model, "/models", server, parser)
    else:
        with pytest.raises(RuntimeError, match="Full GPU"):
            gguf.create_gguf_server(model, "/models", server, parser)
    native.llama_supports_gpu_offload = lambda: False
    with pytest.raises(RuntimeError, match="CUDA llama"):
        gguf.create_gguf_server(model, "/models", server, parser)


def test_gguf_identity_separates_decision_cache(tmp_path):
    """A different backend or calibration must not reuse an earlier decision.

    args:
        tmp_path: Isolated diagnostic cache.
    returns:
        None.
    """
    config = load_config()
    config["processing"].update(debug=True, output_path=str(tmp_path))
    calls = []

    async def serve(request):
        """Return a valid controlled boolean decision.

        args:
            request: Input request retained for counting inference calls.
        returns:
            Valid Basal response.
        """
        calls.append(request)
        return {"answers": {"q": {"noul": 0.9, "probabilities": {"true": 0.9, "false": 0.1}}}}

    server = SimpleNamespace(serve=serve)
    question = {"q": {"type": "bool", "question": "Synthetic question"}}
    asyncio.run(decisions.ask(server, "source", question, config))
    config["system_one"].update(mode="gguf", gguf=copy.deepcopy(gguf.MODEL_IDENTITY))
    asyncio.run(decisions.ask(server, "source", question, config))
    asyncio.run(decisions.ask(server, "source", question, config))
    config["system_one"]["gguf"]["files"][gguf.CALIBRATION] = "different"
    asyncio.run(decisions.ask(server, "source", question, config))
    assert len(calls) == 3
