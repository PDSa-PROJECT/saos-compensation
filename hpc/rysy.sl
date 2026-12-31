#!/bin/bash -l
#SBATCH --job-name=saos-features
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --gres=gpu:volta:1
#SBATCH --constraint=volta32G
#SBATCH --mem=16G
#SBATCH --time=01:00:00

set -euo pipefail
if [[ $# -lt 1 || $# -gt 2 ]]; then
    echo "Usage: sbatch hpc/rysy.sl targets.parquet [config-directory]" >&2
    exit 2
fi
input=$(realpath -- "$1")
test -r "$input"
if [[ -f .saos-revision ]]; then
    read -r code_sha < .saos-revision
else
    code_sha=$(git rev-parse --verify HEAD)
fi
if [[ ! "$code_sha" =~ ^([0-9a-f]{40}|[0-9a-f]{64})$ ]]; then
    echo "Expected a Git commit ID in .saos-revision" >&2
    exit 2
fi
cache="$HOME/.cache/rysy-saos-runtime"
image="$cache/cuda12.1-83124799.sif"
out="$PWD/run-$SLURM_JOB_ID"
mkdir -- "$out"
mkdir -- "$out/home" "$out/tmp"
image_hash=$(sha256sum "$image" | cut -d' ' -f1)
export APPTAINERENV_CUDA_VISIBLE_DEVICES="$CUDA_VISIBLE_DEVICES"

srun apptainer exec --cleanenv --nv --pwd /project \
    --bind "$cache:/rysy:ro,$PWD:/project:ro,${input%/*}:/inputs:ro,$out:/output" \
    "$image" bash -euc '
    export HOME=/output/home TMPDIR=/output/tmp
    export ZENML_CONFIG_PATH=/output/zenml ZENML_LOCAL_STORES_PATH=/output/artifacts
    export ZENML_CUSTOM_SOURCE_ROOT=/project/src ZENML_ANALYTICS_OPT_IN=false
    export PATH=/rysy/uv:/usr/local/bin:/usr/bin:/bin
    export UV_PROJECT_ENVIRONMENT=/rysy/venv UV_PYTHON_INSTALL_DIR=/rysy/python
    export UV_PYTHON_DOWNLOADS=never UV_OFFLINE=1 PYTHONNOUSERSITE=1
    export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
    export BASAL_MODE=gguf BASAL_DEVICE=cuda BASAL_MODEL=Remek/basal-2.0-4.5B BASAL_GGUF_PATH=/rysy/model
    export LOCALITIES_PATH=/rysy/localities PROCESSING_DEBUG=false EMBEDDING_DEVICE=cpu OMP_NUM_THREADS="$4"
    export DOCKER_IMAGE_TAG="apptainer:sha256-$3-saos-$5"
    # --nv supplies the host driver; the CUDA runtime comes from the container.
    export LD_LIBRARY_PATH="/usr/local/cuda/lib64:/opt/conda/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    for lib in /opt/conda/lib/python*/site-packages/nvidia/*/lib; do
        if [[ -d "$lib" ]]; then export LD_LIBRARY_PATH="$lib:$LD_LIBRARY_PATH"; fi
    done
    uv run --no-sync python -u hpc/run_features.py "/inputs/$1" /output/features.parquet --config-dir "$2"
    ' bash "${input##*/}" "${2:-configs/dataset/processing}" "$image_hash" "$SLURM_CPUS_PER_TASK" "$code_sha"
