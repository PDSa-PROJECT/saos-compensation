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

Click **Run all pipelines** to run **Collect cases → Find targets → Build case dataset → Extract features → Prepare training data**. Leave the review model blank for tabular data, or name the model to add a reviewed text pass using the same split. You can also submit any stage separately and select an existing input. Outputs go to `saos_datasets/` by default. Training preparation needs at least seven independent incident groups.

## Explore a dataset

```bash
uv run --no-sync marimo run notebooks/explore_dataset.py
```

Choose a dataset from `saos_datasets/`, or enter another folder and click **Browse / refresh**. Set filters and click **Apply**. To see the full judgment and saved results, select a row and click **Inspect judgment**. The explorer does not run any pipeline stages.

For datasets stored in S3, sync `--group s3`, launch with your AWS profile, and use **Download a dataset** with an exact `s3://bucket/key.parquet` URI. Then **Browse / refresh** the local download directory and pick the file. The explorer never scans S3 directly.
