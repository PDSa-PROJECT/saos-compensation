"""Model snapshot settings and worker lifetime without downloaded weights."""

from types import SimpleNamespace
import asyncio

import pytest

from saos_dataset.clients.basal import load_model, open_extractor, open_server
from saos_dataset.extraction.model.configuration import load_config


@pytest.mark.parametrize("failure", [None, RuntimeError, asyncio.CancelledError])
@pytest.mark.parametrize("context", [open_extractor, open_server])
def test_worker_is_closed_on_success_failure_and_cancellation(tmp_path, failure, context):
    """Release the shared worker even when processing fails or is interrupted.

    args:
        tmp_path: Isolated model cache location.
        failure: Optional exception raised by the consuming pipeline.
        context: Combined extractor or target-independent server context.

    returns:
        None.
    """
    config = load_config()
    started, stopped, loaded = [], [], []

    async def worker():
        """Keep a fake inference worker alive until its context closes.

        args:
            None.

        returns:
            None.
        """
        started.append(True)
        try:
            await asyncio.Event().wait()
        finally:
            stopped.append(True)

    def model_loader(model, cache):
        """Record the configured model and cache without downloading weights.

        args:
            model: Effective pinned model configuration.
            cache: Model cache destination.

        returns:
            Placeholder model path.
        """
        loaded.append((model, cache))
        return "model-path"

    def server_factory(model, path):
        """Provide a controlled worker for the requested model snapshot.

        args:
            model: Effective inference settings.
            path: Loaded snapshot path.

        returns:
            Server exposing only the worker needed by this test.
        """
        assert model == config["system_one"]
        assert path == "model-path"
        return SimpleNamespace(worker=worker)

    async def run():
        """Enter the extraction context and simulate the requested exit condition.

        args:
            None.

        returns:
            None.
        """
        async with context(
            config if context is open_extractor else config["system_one"],
            tmp_path, model_loader=model_loader, server_factory=server_factory
        ) as resource:
            assert callable(resource) if context is open_extractor else resource.worker is worker
            await asyncio.sleep(0)
            if failure is not None:
                raise failure()

    if failure is None:
        asyncio.run(run())
    else:
        with pytest.raises(failure):
            asyncio.run(run())
    assert loaded == [(config["system_one"], tmp_path)]
    assert started == stopped == [True]


def test_model_requires_s3_location(tmp_path):
    """Reject unconfigured inference instead of contacting Hugging Face.

    args:
        tmp_path: Weight cache destination.

    returns:
        None.
    """
    model = load_config()["system_one"]
    with pytest.raises(ValueError, match="BASAL_S3_URI"):
        load_model(model, tmp_path)
