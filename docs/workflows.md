# Local judgment pipelines

Run the five ZenML pipelines separately, passing exact upstream artifact versions: `collect_cases` → `find_targets` → `build_case_dataset` → `extract_features` → `prepare_training_data`. Domain logic and schemas stay in `saos_dataset`. Local and S3 runs use the same ZenML artifact materializers. Legacy commands, JSON files and checkpoints remain unchanged.

- `collect_cases(start_date, end_date, phrases, selected_phrases=None, max_records=0, timeout=30.0, drop_rejected=False)` searches SAOS with one shared timed session, fetches unique full judgments up to a positive cap (0 means unlimited), joins court metadata and retains selected, filtered and rejected IDs by default. It does not run a model.
- `find_targets(artifact_id, config_dir=None, max_rows=None, drop_rejected=False)` selects the exact collection artifact-version UUID and runs existing embedding-based amount logic on selected cases only. Unconfirmed amounts remain null. It does not load Basal.
- `find_targets_v2(artifact_id, max_rows=None, drop_rejected=False)` is a separate, rule-based stage for non-pecuniary compensation (*zadośćuczynienie*) in the current judgment. It reads the same collection input and publishes the same row schema, with a different stage and target definition in the footer. It does not load models or require extraction configuration. It records source evidence in `target_json`; unclear amounts remain null, and zero requires dismissal of the modeled claim. It is not connected to `build_case_dataset` or the default notebook workflow.
- `build_case_dataset(artifact_id)` links judgments, resolves the final award, then keeps only cases with a confirmed positive amount. It requires a target artifact made without a row limit or rejection filtering. Separate lawsuits with the same explicit incident date and strongly overlapping factual text get the same `group_id`. This heuristic can miss related cases and needs sampled review before training.
- `extract_features(artifact_id, config_dir=None, review_model=None)` now accepts a **case artifact**, not a target artifact. It reads award metadata from the award judgment and uses first-instance descriptions where possible, falling back to the appeal for missing fields. With an explicit Claude model ID, the stage sends candidate descriptions and their evidence—not awards or whole judgments—to Anthropic. This requires `ANTHROPIC_API_KEY`. Without a model ID it prepares tabular data only. It retains cases without usable text.
- `prepare_training_data(artifact_id, ...)` computes 2025 PLN and `log1p` targets, then saves a grouped test holdout and five CV folds. Text runs reuse the manifest from the tabular run; they also publish raw embeddings and omit cases without reviewed damage descriptions from model inputs without reassigning them. Each fold fits its own categorical encoding and optional PCA on training rows only. Random Forest fitting and evaluation are separate work.

Collection accepts a valid detail envelope whose `textContent` is an empty or whitespace-only string, preserving it as a rejected row with reason `Missing judgment text`. It continues with later judgments and counts the rejected row toward `max_records`; `drop_rejected=True` omits it after collection. Malformed envelopes, mismatched IDs, non-string text and HTTP failures still fail the run. The legacy downloader retains its strict nonempty-text requirement.

In both target stages, `max_rows` is a positive integer or `None` (all rows). The stage processes the first N rows in stored order before optional output filtering. Such bounded outputs are useful for inspecting target extraction but are not accepted by `build_case_dataset`.

With `drop_rejected=True`, collection keeps only `selection_status="selected"`, and both target stages keep selected rows with a confirmed amount (including zero). Collection's `max_records` counts unique fetched details before dropping. Every run publishes a new artifact without changing its input.

Each step stages validated Parquet temporarily, then its `ParquetMaterializer` publishes it with a name such as `2026-11-29_12-34-56Z_local_collect_cases_2020-01-02_to_2020-12-30.parquet` using ZenML's `fileio.copy` with overwrite disabled. Names contain creation time in UTC (`Z`), storage type, stage and actual judgment-date bounds of the output rows. Footer provenance records `created_at`, `storage_type` and `judgment_date_range` with `start_date`/`end_date`; these bounds can narrow after row limits or filtering and differ from collection query dates. Undated or empty outputs use `dates_unknown` and null bounds. ZenML cleans staging files after step execution. Loading resolves the single named Parquet object without reading its table; legacy `data.parquet` artifacts remain supported at their existing paths. Stage execution reads the chosen input directly through an artifact-store stream; it currently processes rows in memory. PyArrow handles serialization in the core storage module. The same ZenML transport supports local and S3 storage, selected by stack configuration. S3 requires ZenML's optional S3 integration and credentials; no bucket is provisioned by pipeline code.

The twelve-column row layout stores `saos_id`, `judgment_date`, `selected_record_json`, `judgment_text`, additional `ruling_text` and `reasoning_text`, `selection_status`, `rejection_reason`, `target_json`, `features_json`, exact decimal `target_total_pln` and `eligible`. It no longer stores `source_json` or a nested `source_payload`. The complete normalized judgment text, including preamble and reasoning, remains available in `judgment_text` and the selected extraction record, so saved evidence offsets remain valid. Additional sections start at ordered, case-insensitive line-start WYROK and UZASADNIENIE headings, allowing indentation and further words on the same line. Both slices include their headings. A WYROK without UZASADNIENIE fills ruling_text through the end and leaves reasoning_text null. Missing WYROK or reversed headings set both additional columns to null. No section-heading requirement is added to extraction, and targets are not cleared. `rejection_reason` retains its collection-selection meaning; later target/feature reasons remain in their JSON columns. No extra legacy case files are created, and no implicit latest artifact is selected.

Each new Parquet file stores UTF-8 JSON under the footer key `saos.provenance`, with `metadata_version: 2`. It records the producing stage, result-affecting parameters (including defaults), and exact upstream artifact-version IDs from ZenML's step inputs. Collection records date bounds, phrases/subset, cap and rejection filtering. Target/features snapshot the effective extraction configuration after YAML and runtime overrides: extractor version, model names/revisions, devices, inference mode, template/overflow settings, embedding batch/token limits, candidate keywords, context windows, target patterns/thresholds, selected feature fields/questions, review prompts/thresholds, language, text batching and processing debug. Row limits and rejection filtering are recorded separately as stage parameters. This is the configured extraction snapshot; it does not imply every configured model ran in that stage. Configuration-directory, cache and dataset paths, transport timeouts, unused legacy size budgets and unrelated environment values are excluded. The full `.env` is never serialized.

`implementation` records the supplied `docker_image_tag` together with the full `git_commit_sha` and `git_branch` whenever Git metadata is available in the producing checkout. A detached HEAD records a null branch. `DOCKER_IMAGE_TAG` uses process environment before optional `.env`; Docker does not expose a standard self-inspection tag, so deployments supply their actual tag. Containers without Git retain their image identity; publication still fails if neither image nor commit identity is available. The commit identifies committed code, not uncommitted edits, and a mutable image tag is not an immutable digest. Older datasets may contain only an image or SHA and no branch.

Provenance describes the current stage; upstream settings remain in the referenced upstream files rather than being copied recursively. Existing files without this metadata remain readable and are not rewritten. Historical source-response and full-text schemas are adapted in memory: retain the judgment date, strip the full API response where present, normalize selection_reason and derive the additional section columns. Full text, targets, features and eligibility are preserved, including records without section headings. Existing split-format artifacts recover canonical full text from the selected record, including its preamble and text whose section pair was null; without a selected record, saved sections are joined if both exist. Targets previously skipped by that format remain missing until extraction is rerun. New stage outputs use the response-free twelve-column schema. Read provenance without loading judgment rows:

```python
import json
import pyarrow.parquet as pq

metadata = pq.read_schema("/path/to/data.parquet").metadata or {}
raw = metadata.get(b"saos.provenance")
provenance = json.loads(raw) if raw is not None else None
print(provenance)
```

```python
run = collect_cases(start_date="2020-01-01", end_date="2020-12-31",
                    phrases=["zadośćuczynienie"], max_records=4)
version = run.steps["collect_cases_step"].outputs["output"][0]
reference = version.load()  # URI only; suitable for a later lazy scan
target_run = find_targets(artifact_id=str(version.id))
```

Run the experimental definition on the same collection version:

```python
from saos_workflows.pipelines.find_targets import find_targets_v2

run_v2 = find_targets_v2(artifact_id=str(version.id))
targets_v2 = run_v2.steps["find_targets_v2_step"].outputs["output"][0]
```

### Prepare tabular data, then add reviewed text

```python
target_run = find_targets(artifact_id=str(version.id))
targets = target_run.steps["find_targets_step"].outputs["output"][0]
case_run = build_case_dataset(artifact_id=str(targets.id))
cases = case_run.steps["build_case_dataset_step"].outputs["output"][0]
feature_run = extract_features(artifact_id=str(cases.id))
features = feature_run.steps["extract_features_step"].outputs["output"][0]
prepared = prepare_training_data(artifact_id=str(features.id))
split = prepared.steps["create_splits_step"].outputs["output"][0]
```

Use a sufficiently large collection: splitting needs at least seven independent incident groups. The default CPI CSV covers 1999–2025. Where actual GUS rates are unavailable, supply `forecast_path` with `year,cpi_previous_year_100` columns. Actual rates take precedence; both rate tables are recorded in the target artifact. The pipeline does not fetch CPI live.

To add text, run `extract_features` again on the **same case artifact** with `review_model` set to the selected Claude model ID. Run `prepare_training_data` on the new feature artifact with `include_text=True` and `split_artifact_id=str(split.id)`. For a fair tabular comparison, prepare the same reviewed artifact with `same_text_subset=True` and no embeddings.

`embed_descriptions_step` publishes Zstandard-compressed Parquet with one row per case and three fixed-size 384-element `float32` vectors. Each field has a missing flag; absent texts use zero vectors. The footer records encoder settings and the source artifact version. Pass `embeddings_artifact_id` to reuse vectors from that exact feature artifact in subsequent text experiments. `prepare_training_data_step` publishes `case_id`, `fold`, `partition`, `x` and `y`, plus a separate fitted-state artifact. Fold `-1` denotes the final training/test partition; CV folds are `0`–`4`. Load fitted state only from trusted runs.

### Train a dummy regressor

```python
from saos_workflows.pipelines.train_regressor import train_regressor

matrix = prepared.steps["prepare_training_data_step"].outputs["output"][0]
run = train_regressor(prepared_artifact_id=str(matrix.id))
model_version = run.steps["train_regressor_step"].outputs["model"][0]
```

This programmatic draft accepts an exact tabular prepared artifact version, not a feature Parquet or a file path. It checks final training tensors on CPU with PyTorch and fits a scikit-learn `DummyRegressor` that predicts the median of the saved log targets. It uses only `fold=-1, partition=train` and publishes the estimator, scikit-learn version, and input UUID as one Cloudpickle model artifact in the active ZenML store. Load it only from a trusted run. Cross-validation, holdout evaluation, and notebook integration are not implemented.

Relative `config_dir`, cache paths and `.env` use the process working directory; managed output locations come from ZenML. No pipeline discovers a repository root from source. Processing `config["paths"]` supplies `MODEL_CACHE_PATH`, `ENCODER_CACHE_PATH` and `LOCALITIES_PATH` (defaults: `basal_weights`, `embedding_weights`, `tmp/gugik`).

Legacy processing retains its existing page/output durability, checkpoints and feature admission rules. The case workflow keeps the original nominal award and stores reviewed evidence separately from model inputs.

The case workflow is tested locally using the decorated pipelines, exact artifact versions and controlled extraction, review and encoder outputs. Live S3 publication and real model inference are unverified for the new stages. The judgment stages were previously checked with an S3 emulator. Local tracking setup is documented [here](../infrastructure/zenml/local/README.md); shared hosting remains [deferred](../infrastructure/zenml/shared/README.md).

## Use an existing S3 bucket

S3 is optional; orchestration and inference still run locally. Sync the `s3` group separately, using the same environment that runs ZenML and marimo. Supply the bucket's region and credentials via the AWS SDK credential chain (for example, `AWS_PROFILE` for an existing profile). Do not put access keys in notebook fields or stack commands.

```bash
uv sync --locked --group s3 --group exploration --extra pytorch-macos
export AWS_PROFILE=your-profile
export AWS_DEFAULT_REGION=your-bucket-region

uv run --no-sync zenml artifact-store register saos-s3-store --flavor=s3 \
  --path=s3://your-existing-private-bucket/saos-datasets
uv run --no-sync zenml stack register saos-s3 --artifact-store saos-s3-store --orchestrator default
```

Use the name of your registered **local** orchestrator if it is not `default`. These commands register ZenML components, not buckets or IAM policies. The publishing identity needs list access for the designated prefix and permission to read and write its objects; the explorer only needs list and read access. Bucket encryption policies may require additional permissions. If the ZenML store uses a service connector, the explorer still needs its own AWS SDK credentials in the marimo process.

To run from Python without changing the default stack, use the registered stack name explicitly:

```python
from saos_workflows.execution import run_s3_stage
from saos_workflows.pipelines.find_targets import find_targets

run = run_s3_stage(find_targets, {"artifact_id": "<exact-collection-version-uuid>"}, "saos-s3")
```

Target and feature stages read the exact upstream version from its producing store, not from the selected output store. Changing the output does not migrate any existing artifacts. The Python and notebook S3 runner require an S3 store with a local orchestrator and no step operator.

## Run stages in the browser

Both notebooks default to Marimo's built-in dark theme through `[tool.marimo.display]` in `pyproject.toml`. Restart running notebook servers after changing this setting.

Live progress is printed and flushed to the terminal where marimo was launched: stage starts, court/search pages, judgment IDs and counters, selection/extraction outcomes, worker startup, publication counts, completed artifact paths and failures. Workflow progress writes to the original process error stream so notebook output capture does not hide it. It requires no debug flag and creates no separate log file.

`notebooks/run_pipeline.py` launches each pipeline through a separate submitted form. From the project root on macOS:

```bash
uv sync --locked --group exploration --extra pytorch-macos
uv run --no-sync marimo run notebooks/run_pipeline.py
```

ZenML uses its default user configuration location; no environment file or project-specific configuration path is required to launch the notebook. **Output storage** defaults to **Local**: enter a shared directory (default `saos_datasets` under the launch working directory). On stage submission, the runner registers or reuses a local store and stack for that root. For **S3**, enter the exact name of the existing ZenML stack registered above. The selected stack is used only for the submitted run; the default active stack is preserved. Optional model/runtime overrides still use the application's existing settings loader.

1. Set collection dates, search phrases (one per line), fetched-record cap, timeout and rejection filtering; click **Collect cases**.
2. Select a saved collection dataset in the target form, or use the automatically selected newly completed collection. Choose a processing configuration directory and row controls, then click **Find targets**.
3. Select a complete target artifact and click **Build case dataset**.
4. Select the case artifact and click **Extract features**. Leave the review model blank for tabular data, or name the Claude model for reviewed text.
5. Select the feature artifact and click **Prepare training data**. The tabular run displays the split artifact UUID to reuse on a reviewed run.

Input dropdowns list eligible registered datasets from the upstream stage by date/time, storage type, stage, row count and available date bounds. **Refresh saved datasets** reloads them without starting work. Discovery reads footers only. Saved inputs can be used without rerunning earlier stages, including inputs outside the selected output root. The collection form's initial four-record cap is for inspecting judgments; increase it for training preparation. Failed submissions do not offer a successful output handoff.

Each completed stage displays its run name/ID, artifact-version UUID, output directory, dated filename and complete Parquet path. Browse the selected output root in the exploration notebook to choose a dataset by its readable label. ZenML creates unique stage/run subdirectories below the chosen root; existing outputs stay at their original locations and remain addressable by artifact UUID.

Use **Run all pipelines** to submit the full sequence with one form. It passes exact outputs between stages and stops on failure, leaving previous artifacts available. If you enter a review model, it prepares the tabular split first and reuses it for the reviewed text pass.

Opening the app and editing controls do not run a pipeline. Changing the output destination rebuilds the forms with no pending submission. In individual mode, a successful upstream run preselects its result in the next form but does not run it. Stage execution uses a worker thread so synchronous ZenML steps can use `asyncio.run` independently of marimo's event loop.

## Explore local Parquet in the browser

On read, derived ruling/reasoning columns are refreshed from the retained full text, including files previously saved with a null pair for a ruling-only document. This does not rewrite files or change saved target/feature results.

From the repository root, sync the optional dependencies separately. Use `edit` to change cells and save the notebook's Python source, or `run` to use the app without a code editor:

```bash
uv sync --locked --group exploration
uv run --no-sync marimo edit notebooks/explore_dataset.py
# Or, for the interactive app only:
uv run --no-sync marimo run notebooks/explore_dataset.py
# Or select another dataset root at launch:
uv run --no-sync marimo run notebooks/explore_dataset.py -- --directory /path/to/saos_datasets
```

The notebook defaults to `saos_datasets` under the launch working directory. Pass a local path with `-- --directory`, or enter it in **Local dataset directory** and click **Browse / refresh**. The picker reads only local Parquet footers, and **Apply** scans the chosen local file with Polars.

For S3, install the `s3` group and use the AWS SDK credential chain. Open **Download a dataset**, enter the exact `s3://bucket/key.parquet` URI and a local destination, then submit. The download keeps the original filename, distinguishes objects with matching names, and only exposes a file after validating its Parquet footer. Refresh the local picker and select it. Opening an existing local copy does not contact AWS. ZenML artifact storage is unchanged.

- Click **Apply** to read the selected file and run its overview with the current filters. Selection, eligibility, amount category, and rejection reason are filterable. Unset eligibility means not evaluated; a missing amount is not a zero award. Results show filtered counts, the top ten rejection reasons, and one page of matching rows in file order. **Page** and **Rows per page** default to 1 and 50; increase either and click Apply to inspect later rows or larger pages. The page heading shows the total number of pages. A new Apply clears the previous judgment lookup.
- **Dataset metadata** appears before judgment tables after Apply: Docker image when recorded, commit SHA, branch, filename, creation time, stage, storage, earliest/latest judgment dates, total rows/columns, metadata/extractor versions and model names. Dropdowns prefer these actual date bounds and fall back to saved query dates for older files. Expandable sections show run parameters, upstream artifact IDs, extraction settings and all saved provenance. Missing historical fields stay blank; the viewer never substitutes current-checkout identity. Detached HEAD is labeled explicitly when recorded.
- The full-width sample table shows all twelve current-layout columns with centered, wrapped 16-pixel text. Historical layouts are adapted in memory on Apply. Tables use available container width, break long tokens and contain any remaining horizontal overflow internally. The displayed file path also wraps. Text/JSON fields show their first 100 characters, followed by `…` when truncated; missing fields are blank. Select one row, then click **Inspect judgment** in the next cell for full text and JSON. Manual ID lookup remains available. Selecting another row resets the inspection form. Inspection does not run extraction.
- **Judgment text** retains the complete text. Additional **Ruling** and **Reasoning** tabs show the two derived sections. All three use HTML-escaped text in an 18-pixel system font with 1.65 line spacing, preserved source line breaks and wrapping. Only the SAOS response tab is removed; **Selected record**, target and feature details remain available.
- **Previous judgment** and **Next judgment**, stacked vertically on the right of **Inspect judgment**, open adjacent records immediately in filtered file order, including records on other preview pages. A counter shows the position among all matching records. Buttons are disabled at the first/last record or when a manually entered ID is outside the filters. Apply and table-row selection clear the open detail; the selected row or first matching ID is prefilled without automatically opening it.
- **Target coverage** shows two percentage charts with counts: saved judgment/full-denial matches and non-null target totals (including zero). Both denominators include every row matching the submitted filters, independently of page size; unprocessed rows count as absent. Empty results show an unavailable percentage rather than a misleading zero-percent result.
- **Target amount (PLN)** offers **Found** (a saved total, including zero) and **Not found** (no saved total), alongside Any, Zero and Positive. Click Apply to update both the overview and the navigable records.
- **Target fragment (target_json)** independently filters **Found** / **Not found** using saved judgment/full-denial matches, exactly like the target-fragment chart. Missing JSON or absent/null match entries count as not found. Combine fragment **Found** with amount **Not found** to inspect matched passages whose total could not be resolved; submit with Apply.

Coverage summaries inspect target_json match entries and scalar amounts; the bounded sample previews text/JSON without displaying complete payloads. For custom scalar-only queries, a bounded sample can be collected without reading judgment text:

```python
import polars as pl

sample = (
    pl.scan_parquet("/path/to/data.parquet", glob=False)
    .filter(pl.col("eligible"))
    .select("saos_id", "target_total_pln")
    .limit(50)
    .collect(engine="streaming")
)
```

Streaming still retains collected results, and summary queries may scan all matching scalar values. Keep an explicit limit on review samples.
