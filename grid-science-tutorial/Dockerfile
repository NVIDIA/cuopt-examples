# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# Grid Science on GPUs: tutorial image for NVIDIA Brev (or any machine with an NVIDIA GPU).
#
# Build:  docker build -t grid-science-tutorial .
# Run:    docker run --rm --gpus all -p 127.0.0.1:8888:8888 grid-science-tutorial
# Open the URL with the token JupyterLab prints, then start with notebooks/00_setup.ipynb.
#
# The host needs an NVIDIA driver for CUDA 13 (driver 580 or newer). The image brings its own CUDA libraries
# (they come from Python wheels and Julia artifacts), so the host does not need the CUDA toolkit.
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=0 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    NVIDIA_VISIBLE_DEVICES=all \
    NVIDIA_DRIVER_CAPABILITIES=compute,utility

# System packages: Git and certificates only. Python and Julia come from uv and juliapkg.
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl git \
 && rm -rf /var/lib/apt/lists/*

# uv: fast Python package manager.
COPY --from=ghcr.io/astral-sh/uv:0.11.24 /uv /uvx /usr/local/bin/

WORKDIR /workspace

# 1. Python packages, exactly as locked in uv.lock (nvmath-python 0.9 and cuOpt 26.10 share cuDSS 0.7).
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --python 3.12

# 2. Julia packages, exactly as pinned in julia/Manifest.toml (ExaModels, MadNLP, CUDA.jl, CUDSS.jl 1.0.0).
COPY julia/ julia/
COPY docker/prepare_julia.py docker/
RUN /opt/venv/bin/python docker/prepare_julia.py --docker

# 3. Tutorial files.
COPY utils/ utils/
COPY data/ data/
COPY notebooks/ notebooks/
COPY README.md ./

ENV PATH=/opt/venv/bin:$PATH \
    JUPYTER_PORT=8888

EXPOSE 8888
CMD ["sh", "-c", "exec jupyter lab --ip=0.0.0.0 --port=\"${JUPYTER_PORT}\" --no-browser --allow-root --ServerApp.root_dir=/workspace"]
