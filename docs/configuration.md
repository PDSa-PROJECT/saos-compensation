# Configuration

[Back to README](../README.md)

## Configs

The implemented configuration and models currently serve data scraping and extraction only. Regression training, evaluation and prediction are not implemented.

The stages have separate configuration directories:

| File | Controls |
|---|---|
| `configs/dataset/acquisition/api.yaml` | Broad search query, raw download dates, page/size limits, destination, console progress and HTTP timeout |
| `configs/dataset/processing/process.yaml` | Local input/output paths, processed-output size limit, debug and locality timeout |
| `configs/dataset/processing/features.yaml` | Selected metadata/numeric predictors and text extraction questions |
| `configs/dataset/processing/targets.yaml` | Embedding model/device, candidate keywords, before/after context sizes, similarity threshold and target/exclusion patterns |
| `configs/dataset/processing/basal.yaml` | Basal model/device and extraction/review thresholds |

Acquisition defaults: `search_query: zadośćuczynienie`, `max_age_years: 10`, `max_pages: 0` (unlimited), `max_gib: 0.5`, `download_path: tmp/raw`, `debug: true`, `timeout: 20`. Page limits count judgment pages across resumptions, excluding court metadata. Raw debug controls only per-page console progress. Full raw responses, the download checkpoint and the final console summary are produced with either debug value.

Processing defaults: `input_path: tmp/raw`, `output_path: tmp/processed`, `max_gib: 0.5`, `debug: true`, `timeout: 20`. Its size budget applies only to processed output. Debug adds `source.txt` and `model_calls.json` to retained case folders and can retain missing or unconfirmed targets as `valid: false` when accepted source-backed damage evidence exists. Source and leakage validation remain active. With debug disabled, newly saved cases contain only `record.json` and `award.json` and require `valid: true`; existing artifacts are preserved. Processing checkpoints and temporary pending model decisions are saved in either mode. Training must select `valid: true` records. The timeout applies to locality metadata downloads, not SAOS. Dataset paths (`download_path`, `input_path` and `output_path`) accept absolute filesystem locations or paths relative to the working directory, including parent-directory segments (`..`). Processing input and output must not overlap after path resolution, including through symlinks.

Explicit CLI arguments override only their corresponding stage defaults:

```bash
uv run --no-sync get-raw-data --max-age-years 5 --max-pages 2 --download-path tmp/raw-five-years --timeout 30 --no-debug
uv run --no-sync process-data --input-path tmp/raw-five-years --output-path tmp/processed-five-years --no-debug
```

`--config-dir` selects another directory for the invoked stage only: raw downloading needs only `api.yaml`; processing needs `process.yaml`, `features.yaml`, `targets.yaml` and `basal.yaml`. Processing has no date or page-limit flags: the saved raw snapshot defines its input. Model and feature settings are changed in YAML.

All relative paths use the process working directory, including default configuration directories, `.env`, datasets, caches and preprocessing artifacts. Nothing discovers the checkout from installed source files. When launching elsewhere, pass `--config-dir` and dataset paths explicitly or supply the corresponding runtime settings. Existing datasets remain resumable when the supplied paths identify the same files.

### Amount context

Set the two context sizes independently in `configs/dataset/processing/targets.yaml`:

```yaml
embedding:
  context_words_before: 5
  context_words_after: 5
```

`context_words_before` caps the words searched backward from the amount. With fewer available words, the context begins at the start of the source sentence/clause. `context_words_after` independently caps forward context, stopping at that source boundary when necessary. Both fields are required and accept nonnegative integers; `0` disables that side. Words are counted by whitespace, and the complete amount itself is retained separately from these limits. Existing sentence/clause boundaries, full source evidence and amount offsets remain intact.

Context sizes belong to the extraction configuration. Changing them requires a separate processing output path when resuming a dataset produced with other extraction settings.

### Models and devices

The current models are:

- **Remek/basal-2.0-4.5B:** extracts predictors and reviews factuality, relevance and leakage. `basal.yaml` can alternatively select the supported `Remek/basal-2.0-mini` checkpoint. Revisions are pinned in code.
- **sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2:** embeds target patterns and eligible monetary contexts of configured word lengths to select a judgment amount sentence.

Basal weights load exclusively from S3. Set `BASAL_S3_URI` in the environment or local `.env`, or `s3_uri` in a local `basal.yaml`; environment/dotenv overrides YAML. No bucket name is committed. Basal inference fails clearly when the location is absent; configuration inspection and target-only processing do not require it. Install the existing `s3` dependency group alongside the selected PyTorch extra. Credentials use boto3's normal AWS chain, including the SageMaker execution role.

The loader reads `<root>/<model>/<pinned-revision>/manifest.json`, then downloads the listed files from the same prefix. The manifest contains exactly `model`, `revision`, and `files` (root-level filename → lowercase SHA-256). It must include `config.json`, `basal.json`, `tokenizer_config.json`, a tokenizer, all model weights and any shard index. Include the pinned snapshot's calibration and other allowed supporting files as well. Model identity, filenames and hashes are validated; downloads are streamed and atomically published only after verification. Cached files are rehashed and reused; failed downloads can resume on the next invocation. There is no Hugging Face fallback. S3 read access is required even with cached weights because the manifest is fetched at startup.

To prepare a manifest in an existing pinned snapshot directory, set `SNAPSHOT_DIR`, `MODEL_ID` and `MODEL_REVISION` locally, then run:

```bash
uv run --no-sync python - <<'PY'
import fnmatch
import hashlib
import json
import os
from pathlib import Path
from saos_dataset.extraction.model.prompts import MODEL_FILES

root = Path(os.environ["SNAPSHOT_DIR"])
files = {}
for path in sorted(root.iterdir()):
    if path.is_file() and any(fnmatch.fnmatchcase(path.name, pattern) for pattern in MODEL_FILES):
        with path.open("rb") as stream:
            files[path.name] = hashlib.file_digest(stream, "sha256").hexdigest()
manifest = {"model": os.environ["MODEL_ID"], "revision": os.environ["MODEL_REVISION"], "files": files}
(root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
PY
```

Upload the listed files to `$BASAL_S3_URI/$MODEL_ID/$MODEL_REVISION/`, then upload `manifest.json` last. Copy the actual file bytes when the source Hugging Face cache uses symlinks. Keep the published revision prefix immutable. This preparation runs separately from inference; it is not an automatic upload or model download.

Runtime settings `MODEL_CACHE_PATH`, `ENCODER_CACHE_PATH` and `LOCALITIES_PATH` select the Basal, embedding and locality cache roots. Verified S3 snapshots use `MODEL_CACHE_PATH/s3/<manifest-sha256>/`; existing Hugging Face caches are preserved. Basal receives an absolute local directory. Embedding downloads remain unchanged and may still access Hugging Face. Keep model caches outside a size-limited output directory. Adding/changing S3 model settings changes the effective extraction configuration; use a separate processing output when an existing checkpoint rejects it.

Locality-loading calls in both processing entry points are temporarily commented out, and `court_locality_size` is commented out in the default feature selection. Explicitly requesting that feature while the calls are disabled raises an error rather than downloading Geoportal data or silently inventing a value.

The default configuration selects `mps` in **both** `configs/dataset/processing/basal.yaml` and `configs/dataset/processing/targets.yaml`. Set both devices to `cpu` or `cuda` for another runtime. Unavailable accelerators fail before inference starts; raw downloading does not check devices.

## Settings validation

Precedence: explicit CLI → process environment → working-directory `.env` → YAML → runtime defaults. See [`.env.example`](../.env.example). Acquisition and processing have independent runtime keys. Model/device overrides apply only to processing. A changed `EMBEDDING_MODEL` requires `EMBEDDING_REVISION`. Domain schemas retain strict explicit-input validation.

Workflow row controls and optional execution identity are validated in `saos_workflows/settings.py`. `DOCKER_IMAGE_TAG` identifies a container image in Parquet provenance; it uses process environment before optional `.env`. Workflow outputs also record the producing Git HEAD SHA and branch when available, including when an image tag is supplied. Containers without Git can use image identity alone. This does not change model selection or require a local environment file.
