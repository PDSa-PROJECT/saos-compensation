# Local judgment pipelines

`saos_workflows.pipelines` contains three independent ZenML pipelines: `collect_cases`, `find_targets` and `extract_features`. Each module owns its step and stage-specific helpers; there is no operations layer. Shared dataset logic, row schema, validation and serialization stay in `saos_dataset`. `saos_workflows.artifacts` bridges plain Parquet files to ZenML's configured artifact store without introducing separate local/S3 storage classes. Run the pipelines separately and explicitly select an upstream artifact version. Legacy commands, JSON files and checkpoints remain unchanged.

- `collect_cases(start_date, end_date, phrases, selected_phrases=None, max_records=0, timeout=30.0, drop_rejected=False)` searches SAOS with one shared timed session, fetches unique full judgments up to a positive cap (0 means unlimited), joins court metadata and retains selected, filtered and rejected IDs by default. It does not run a model.
- `find_targets(artifact_id, config_dir=None, max_rows=None, drop_rejected=False)` selects the exact collection artifact-version UUID and runs existing embedding-based amount logic on selected cases only. Unconfirmed amounts remain null. It does not load Basal.
- `extract_features(artifact_id, config_dir=None, max_rows=None, drop_rejected=False)` selects the exact target artifact-version UUID, consumes its target context without rerunning matching and applies existing predictor/admission rules. Rejected/skipped rows remain present by default. Model/locality loading occurs only when needed.

Collection accepts a valid detail envelope whose `textContent` is an empty or whitespace-only string, preserving it as a rejected row with reason `Missing judgment text`. It continues with later judgments and counts the rejected row toward `max_records`; `drop_rejected=True` omits it after collection. Malformed envelopes, mismatched IDs, non-string text and HTTP failures still fail the run. The legacy downloader retains its strict nonempty-text requirement.

`max_rows` is a positive integer or `None` (all rows). Target/features first take the first N input rows in stored file order, then process them, then optionally drop unsuccessful rows. Rows beyond that prefix are not included in the output. This limits extraction work, not input-file loading: the current reader still loads and validates the complete Parquet table. A limit larger than the dataset processes all its rows; an empty input or fully dropped prefix produces an empty table with the same schema.

With `drop_rejected=True`, collection keeps only `selection_status="selected"`; targets keep selected rows with a confirmed amount (including zero); features keep only `eligible=true`, even under debug. Collection's `max_records` still counts unique fetched details before dropping; no stage fetches or processes replacements to reach N successful rows. Both options are saved in footer provenance where applicable. Defaults preserve all rows, and every run publishes a new artifact without changing its input.

Each step stages validated Parquet temporarily, then its `ParquetMaterializer` publishes it with a name such as `2026-11-29_12-34-56Z_local_collect_cases_2020-01-02_to_2020-12-30.parquet` using ZenML's `fileio.copy` with overwrite disabled. Names contain creation time in UTC (`Z`), storage type, stage and actual judgment-date bounds of the output rows. Footer provenance records `created_at`, `storage_type` and `judgment_date_range` with `start_date`/`end_date`; these bounds can narrow after row limits or filtering and differ from collection query dates. Undated or empty outputs use `dates_unknown` and null bounds. ZenML cleans staging files after step execution. Loading resolves the single named Parquet object without reading its table; legacy `data.parquet` artifacts remain supported at their existing paths. Stage execution reads the chosen input directly through an artifact-store stream; it currently processes rows in memory. PyArrow handles serialization in the core storage module. The same ZenML transport supports local and S3 storage, selected by stack configuration. S3 requires ZenML's optional S3 integration and credentials; no bucket is provisioned by pipeline code. Direct Polars S3 scans need their own runtime authentication.

The shared row layout retains complete source JSON, selection status, `rejection_reason`, exact decimal PLN target, target context, feature evidence/reviews and eligibility. `rejection_reason` replaces `selection_reason` and retains its collection-selection meaning; later target/feature reasons remain in their JSON columns. Readers normalize the old column name in memory without rewriting files. No extra legacy case files are created, and no implicit latest artifact is selected.

Each new Parquet file stores UTF-8 JSON under the footer key `saos.provenance`, with `metadata_version: 2`. It records the producing stage, result-affecting parameters (including defaults), and exact upstream artifact-version IDs from ZenML's step inputs. Collection records date bounds, phrases/subset, cap and rejection filtering. Target/features snapshot the effective extraction configuration after YAML and runtime overrides: extractor version, model names/revisions, devices, inference mode, template/overflow settings, embedding batch/token limits, candidate keywords, context windows, target patterns/thresholds, selected feature fields/questions, review prompts/thresholds, language, text batching and processing debug. Row limits and rejection filtering are recorded separately as stage parameters. This is the configured extraction snapshot; it does not imply every configured model ran in that stage. Configuration-directory, cache and dataset paths, transport timeouts, unused legacy size budgets and unrelated environment values are excluded. The full `.env` is never serialized.

`implementation` records the supplied `docker_image_tag` together with the full `git_commit_sha` and `git_branch` whenever Git metadata is available in the producing checkout. A detached HEAD records a null branch. `DOCKER_IMAGE_TAG` uses process environment before optional `.env`; Docker does not expose a standard self-inspection tag, so deployments supply their actual tag. Containers without Git retain their image identity; publication still fails if neither image nor commit identity is available. The commit identifies committed code, not uncommitted edits, and a mutable image tag is not an immutable digest. Older datasets may contain only an image or SHA and no branch.

Provenance describes the current stage; upstream settings remain in the referenced upstream files rather than being copied recursively. Existing files without this metadata remain readable and are not rewritten. Both old and renamed ten-column schemas are accepted by workflow readers and discovery. Read provenance without loading judgment rows:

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

For a bounded extraction experiment:

```python
target_run = find_targets(artifact_id=str(version.id), max_rows=10, drop_rejected=True)
targets = target_run.steps["find_targets_step"].outputs["output"][0]
feature_run = extract_features(artifact_id=str(targets.id), max_rows=10, drop_rejected=True)
```

Relative `config_dir`, cache paths and `.env` use the process working directory; managed output locations come from ZenML. No pipeline discovers a repository root from source. Processing `config["paths"]` supplies `MODEL_CACHE_PATH`, `ENCODER_CACHE_PATH` and `LOCALITIES_PATH` (defaults: `basal_weights`, `embedding_weights`, `tmp/gugik`).

Both workflows use `saos_dataset` for query construction (`acquisition.settings.search_query`), pagination continuation (`clients.api.has_next_page`), admission/reason composition (`extraction.quality.admission_decision`), locality initialization (`processing.localities.load_locality_context`) and model/worker lifetime (`clients.basal.open_server`). Admission distinguishes retention from validity: debug attempts can receive metadata while remaining ineligible, and missing damage still prevents legacy retention. Combined rejection reasons use the legacy “text feature extraction skipped” wording when predictors were not evaluated. Existing source, target, predictor, metadata and device checks remain shared. Legacy processing keeps page/output durability, pending state, checkpoints and locality-hash verification; the individual pipeline modules keep phrase union, record caps, stage skipping and Parquet mapping. The target-only stage continues to call the existing amount extractor, and the feature stage calls only the target-prepared predictor helper.

The local artifact store and exact-version handoffs were verified across all three decorated pipelines with fake API/model responses. A live 20-record SAOS collection for 2020 completed with 17 selected, two filtered and one empty-text rejected judgment, preserving ID 403892 and continuing to later cases. Live S3 authentication/publication and real model inference remain unverified. Successful-output caching, automatic per-ID recovery and remote inference remain unimplemented. Failed publication must not be treated as a completed artifact; no custom S3 atomic-rename guarantee is introduced. Local tracking setup is documented [here](../infrastructure/zenml/local/README.md); shared hosting remains [deferred](../infrastructure/zenml/shared/README.md).

## Run stages in the browser

`notebooks/run_pipeline.py` launches the existing pipelines through three separate submitted forms. From the project root on macOS:

```bash
uv sync --locked --group exploration --extra pytorch-macos
uv run --no-sync --env-file .env marimo run notebooks/run_pipeline.py
```

The ignored root `.env` can contain `ZENML_CONFIG_PATH=tmp/zenml/config` plus the desired runtime overrides from `.env.example`. Use the same ZenML configuration as previous runs to select their artifacts. `--env-file` loads it before ZenML imports; an existing process environment takes precedence. If configuration is already supplied through the shell, omit `--env-file`. Select a different ZenML stack/store before starting the app; output directories are managed by that stack.

1. Set collection dates, search phrases (one per line), fetched-record cap, timeout and rejection filtering; click **Collect cases**.
2. After successful publication, the target form receives the exact collection artifact UUID. Choose a processing configuration directory and row controls, then click **Find targets**.
3. The feature form receives the exact target artifact UUID and the preceding configuration directory. Adjust its settings if needed and click **Extract features**.

You may instead paste an existing exact artifact UUID into either extraction form without running earlier stages. Configuration directories must contain `process.yaml`, `basal.yaml`, `features.yaml` and `targets.yaml`; YAML values and runtime overrides are resolved by the existing loaders. Extraction forms initially limit work to ten rows; clear the limit to process all input rows. Collection initially caps fetched records at four. Failed submissions display the error and do not offer a successful output handoff.

Each completed stage displays its run name/ID, artifact-version UUID, output directory, filename (`data.parquet`) and complete Parquet path. Paste that path into the exploration notebook. This runner selects managed artifacts rather than importing arbitrary local files or choosing custom output filenames.

Opening the app and editing controls do not run a pipeline. Each stage requires its own submission; successful upstream runs rebuild downstream forms with fresh input IDs, so review and submit them again. A resubmission explicitly starts another run. Prefer `marimo run` for execution; `marimo edit` permits changing code, and manually rerunning a submitted execution cell can repeat work. Stage execution uses a worker thread so the existing synchronous ZenML steps can use `asyncio.run` independently of marimo's event loop. Runs are synchronous from the UI's perspective; keep the notebook process running until completion.

## Explore local Parquet in the browser

From the repository root, sync the optional dependencies separately. Use `edit` to change cells and save the notebook's Python source, or `run` to use the app without a code editor:

```bash
uv sync --locked --group exploration
uv run --no-sync marimo edit notebooks/explore_dataset.py
# Or, for the interactive app only:
uv run --no-sync marimo run notebooks/explore_dataset.py
```

Enter the path to one existing local judgment Parquet file (absolute or relative to the working directory). For a local ZenML output, copy the **artifact version UUID**, not the artifact name or run ID. In the same ZenML environment that produced the output, resolve that exact version without running a pipeline or loading any rows:

```python
from uuid import UUID

from zenml.client import Client

version = Client().get_artifact_version(UUID("<artifact-version-uuid>"))
print(version.load().uri)  # For these workflow outputs, the local data.parquet path.
```

Paste the path into the notebook; it does not look up versions or select the latest one. S3 paths are out of scope for this notebook.

- Click **Apply** to read the selected file and run its overview with the current filters. Selection, eligibility, amount category, and selection reason are filterable. Unset eligibility means not evaluated; a missing amount is not a zero award. Results show filtered counts, the top ten selection reasons, and up to 50 matching rows in file order (not a random sample). A new Apply clears the previous judgment lookup.
- Enter a **SAOS judgment ID** and click **Run** to inspect one row from the applied file, independently of the overview filters. This is where the notebook reads the normalized text and saved source, target, and feature JSON. Stage-specific target/feature statuses and reasons are in those JSON payloads, not scalar overview columns. Evidence and reviews retain their saved offsets and individual scores; the notebook does not compute new scores or call SAOS or a model.

The overview only projects scalar columns. For example, a bounded sample can be collected without reading judgment text or decoding JSON:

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
