#!/bin/bash -l
#SBATCH --job-name=saos-prepare
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --gres=cpuonly:1
#SBATCH --mem=16G
#SBATCH --time=00:45:00

set -euo pipefail
cache="$HOME/.cache/rysy-saos-runtime"
image="$cache/cuda12.1-83124799.sif"
mkdir -p "$cache/uv"

if [[ ! -s "$image" ]]; then
    partial="$cache/image-${SLURM_JOB_ID}.sif"
    apptainer pull --disable-cache "$partial" \
        docker://pytorch/pytorch@sha256:831247999fbf7e08f61b3e39f6d77ee434f38f6f07f769d00db451e853878067
    mv -- "$partial" "$image"
fi
if [[ ! -x "$cache/uv/uv" ]]; then
    curl --fail --location --output "$cache/uv.tar.gz" \
        https://github.com/astral-sh/uv/releases/download/0.13.7/uv-x86_64-unknown-linux-gnu.tar.gz
    tar -xzf "$cache/uv.tar.gz" --strip-components=1 -C "$cache/uv"
fi

srun apptainer exec --cleanenv --bind "$cache:/rysy,$PWD:/project" --pwd /project \
    "$image" bash -euc '
    export PATH=/rysy/uv:/usr/local/bin:/usr/bin:/bin
    export UV_PROJECT_ENVIRONMENT=/rysy/venv UV_PYTHON_INSTALL_DIR=/rysy/python UV_CACHE_DIR=/rysy/uv-cache
    export PYTHONNOUSERSITE=1 LOCALITIES_PATH=/rysy/localities
    uv python install 3.12.16
    uv sync --locked --python 3.12.16 --no-default-groups --extra rysy-gguf \
        --no-editable --reinstall-package saos-compensation
    uv run --no-sync python hpc/stage_model.py /rysy/model "$1"
    ' bash "${1:-configs/dataset/processing}"
