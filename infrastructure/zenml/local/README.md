# Local ZenML tracking

ZenML 0.99.0 runs the pipeline process on the Mac; `zenml[server]` adds the optional local browser dashboard backed by SQLite. Keep local metadata and artifacts outside the repository source and out of Git. From the repository root, after a separate `uv sync --locked --group test --extra pytorch-macos`:

```sh
uv run --no-sync zenml init
uv run --no-sync zenml status
uv run --no-sync zenml login --local
```

Use `uv run --no-sync zenml logout --local` to stop the dashboard. `zenml init` creates ignored `.zen/`; ZenML uses its default user configuration location and persists metadata and artifacts through the configured local store. No environment file or project-specific configuration-path override is required. Starting the dashboard does not start a judgment pipeline. Keep the local orchestrator; workflow Parquet files are ZenML-managed artifacts. Live S3 setup remains deferred. Keep ZenML configuration and generated data out of Git. On Apple Silicon, if the local server fails while forking, consult ZenML's documented `OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES` setting rather than changing model inference settings.
