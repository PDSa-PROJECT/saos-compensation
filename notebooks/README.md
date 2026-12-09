# Run the notebooks

## First time: run with the team's S3 bucket

You’ll need the **Access Key ID** and **Secret Access Key** from your team admin. You don’t need your own AWS account or an AWS console login. Keep the keys out of Git, notebooks, and chat.

### 1. Install the tools

Install [AWS CLI v2](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html), [Git](https://git-scm.com/install/), and [uv](https://docs.astral.sh/uv/getting-started/installation/). Then open a new terminal.

### 2. Connect to AWS

```bash
aws configure --profile saos-team
```

Enter your two key values when prompted. Set the default region to `eu-north-1` and press Enter to leave the output format blank. Check that you can list the shared folder:

```bash
aws s3 ls s3://saos-compensation-bucket-549048581262-eu-north-1-an/saos-smoke/ --profile saos-team
```

If you get `AccessDenied`, ask the team admin to check the permissions on the IAM user that owns your key.

### 3. Set up the project and run the pipeline

```bash
git clone https://github.com/PDSa-PROJECT/saos-compensation.git
cd saos-compensation
uv sync --locked --python 3.12 --group exploration --group s3 --extra pytorch-macos
```

`uv` installs Python 3.12 if needed. The command above is for macOS with Apple Silicon. On Linux, replace `pytorch-macos` with `pytorch-cuda-linux` for NVIDIA CUDA or `extraction` for CPU, and set `EMBEDDING_DEVICE` and `BASAL_DEVICE` to `cuda` or `cpu` before launching the runner. The first extraction run may download model weights.

Run the two `register` commands only once on your machine:

```bash
export AWS_PROFILE=saos-team
export AWS_DEFAULT_REGION=eu-north-1

uv run --no-sync zenml artifact-store register saos-team-store --flavor=s3 \
  --path=s3://saos-compensation-bucket-549048581262-eu-north-1-an/saos-smoke
uv run --no-sync zenml stack register saos-team --artifact-store saos-team-store --orchestrator default

uv run --no-sync marimo run notebooks/run_pipeline.py
```

In the browser, set **Output storage** to **S3** and enter `saos-team` as the **Registered ZenML S3 stack name**. Keep the default limits for your first run. Click **Collect cases**, wait for it to finish, then click **Find targets**, then **Extract features**. Your machine runs the pipeline; S3 stores the results.

### 4. Browse the results

From the project directory, open the explorer (you can use a second terminal):

```bash
AWS_PROFILE=saos-team AWS_DEFAULT_REGION=eu-north-1 \
  uv run --no-sync marimo run notebooks/explore_dataset.py
```

Paste `s3://saos-compensation-bucket-549048581262-eu-north-1-an/saos-smoke/` into **Dataset directory or S3 prefix**. Click **Browse / refresh**, choose a dataset, and click **Apply**.

## Run locally instead

From the repository root, install the notebook dependencies with Python 3.12 and `uv`:

```bash
uv sync --locked --group exploration
```

To run **Extract features**, add `--extra pytorch-macos` on macOS, or use the [setup for your platform](../README.md#setup) with `--group exploration`.

### Create a dataset

```bash
uv run --no-sync marimo run notebooks/run_pipeline.py
```

Click **Collect cases**, then **Find targets**, then **Extract features**. Start with the default limits. Each stage saves a Parquet file under `saos_datasets/` by default. If you already have a saved input for a stage, select it and skip the earlier stages.

To stop an active stage, click **Stop current run** and wait for confirmation. To resume collection, copy its **Collection ID** from the notebook or terminal, paste it into **Resume collection ID**, and submit with the same destination and collection settings. Target and feature stages start again from their saved input.

### Explore a dataset

```bash
uv run --no-sync marimo run notebooks/explore_dataset.py
```

Choose a dataset from `saos_datasets/`, or enter another folder and click **Browse / refresh**. Set filters and click **Apply**. To see the full judgment and saved results, select a row and click **Inspect judgment**. The explorer does not run any pipeline stages.
