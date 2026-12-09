# Run the notebooks

From the repository root, install the notebook dependencies with Python 3.12 and `uv`:

```bash
uv sync --locked --group exploration
```

To run **Extract features**, add `--extra pytorch-macos` on macOS, or use the [setup for your platform](../README.md#setup) with `--group exploration`.

## Create a dataset

```bash
uv run --no-sync marimo run notebooks/run_pipeline.py
```

Click **Collect cases**, then **Find targets**, then **Extract features**. Start with the default limits. Each stage saves a Parquet file under `saos_datasets/` by default. If you already have a saved input for a stage, select it and skip the earlier stages.

If collection stops or reports missing judgments, copy its **Collection ID** from the notebook or terminal, paste it into **Resume collection ID**, and submit with the same destination and collection settings.

## Explore a dataset

```bash
uv run --no-sync marimo run notebooks/explore_dataset.py
```

Choose a dataset from `saos_datasets/`, or enter another folder and click **Browse / refresh**. Set filters and click **Apply**. To see the full judgment and saved results, select a row and click **Inspect judgment**. The explorer does not run any pipeline stages.
