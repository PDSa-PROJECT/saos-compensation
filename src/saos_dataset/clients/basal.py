"""Basal model loading, worker lifetime and extraction integration."""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from saos_dataset.extraction.basal_filtering import extract


def load_model(model, cache):
    """Download and verify the pinned S3 snapshot in the external weight cache.

    args:
        model: Effective model settings with a pinned revision.
        cache: Basal weight cache outside size-limited dataset output.

    returns:
        Local model snapshot path.
    """
    from saos_dataset.clients.model_s3 import load_snapshot

    if not model.get("s3_uri"):
        raise ValueError("Set BASAL_S3_URI or basal.yaml s3_uri before Basal inference")
    return load_snapshot(model, cache)


def create_server(model, model_path):
    """Build a Basal server using the configured device and inference arguments.

    args:
        model: Validated inference settings.
        model_path: Local pinned model snapshot.

    returns:
        Configured inference server, without starting its worker.
    """
    model_path = Path(model_path).resolve()
    if not model_path.is_dir():
        raise ValueError("Basal requires a prepared local model directory")
    from basal.server import Server, parser

    args = parser().parse_args(
        [
            "--model",
            str(model_path),
            "--mode",
            model["mode"],
            "--device",
            model["device"],
            "--template-prefix",
            model["template_prefix"],
            "--name",
            model["model"],
            "--context-overflow",
            model["context_overflow"],
        ]
    )
    return Server(args)


@asynccontextmanager
async def open_worker(server):
    """Keep one server worker alive and cancel it when its context exits.

    args:
        server: Basal inference server exposing an async worker method.

    returns:
        Async context yielding the server while its worker task is scheduled.
    """
    worker = asyncio.create_task(server.worker())
    try:
        yield server
    finally:
        worker.cancel()
        await asyncio.gather(worker, return_exceptions=True)


@asynccontextmanager
async def open_server(model, cache, *, model_loader=None, server_factory=None):
    """Load one model and keep its server worker alive for the consuming stage.

    args:
        model: Effective model settings after device availability validation.
        cache: Model snapshot cache directory.
        model_loader: Optional snapshot loader; resolved at runtime when omitted.
        server_factory: Optional inference server factory for the loaded snapshot.

    returns:
        Async context yielding the running inference server.
    """
    model_loader = load_model if model_loader is None else model_loader
    server_factory = create_server if server_factory is None else server_factory
    server = server_factory(model, model_loader(model, cache))
    async with open_worker(server):
        yield server


@asynccontextmanager
async def open_extractor(config, cache, *, model_loader=None, server_factory=None):
    """Keep the combined target and feature extractor on one shared server.

    args:
        config: Effective extraction settings.
        cache: Model snapshot cache directory.
        model_loader: Optional snapshot loader; resolved at runtime when omitted.
        server_factory: Optional inference server factory for the loaded snapshot.

    returns:
        Async context yielding an extraction callable accepting text and identifier.
    """

    async def extract_record(text, identifier):
        """Extract a judgment using the shared server and fixed configuration.

        args:
            text: Normalized judgment text.
            identifier: Stable SAOS judgment identifier.

        returns:
            Source-grounded feature and target extraction result.
        """
        return await extract(server, text, config, identifier)

    async with open_server(
        config["system_one"], cache,
        model_loader=model_loader, server_factory=server_factory,
    ) as server:
        yield extract_record
