# syntax=docker/dockerfile:1
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# Grid Science on GPUs: tutorial image for NVIDIA Brev (or any machine with an NVIDIA GPU).
# Uses a multi-stage build on the nvidia/cuda base image so build-only files
# (uv download cache, uv binary, git, curl) stay in the builder stage.
#
# Build: docker build -t grid-science-tutorial .
# Run:   docker run --rm --gpus all -p 127.0.0.1:8888:8888 grid-science-tutorial
# Open the URL with the token JupyterLab prints, then start with notebooks/00_setup.ipynb.
#
# The host needs an NVIDIA driver for CUDA 13 (driver 580 or newer).

ARG CUDA_VER=13.4.2
ARG LINUX_VER=24.04

FROM nvidia/cuda:${CUDA_VER}-base-ubuntu${LINUX_VER} AS builder

ENV DEBIAN_FRONTEND=noninteractive \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=0 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_INSTALL_DIR=/opt/python \
    UV_PYTHON_PREFERENCE=only-managed

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl git \
 && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/

WORKDIR /workspace

# 1. Python packages, exactly as locked in uv.lock (nvmath-python 0.9 and cuOpt 26.10 share cuDSS 0.7).
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project --python 3.13.18

# 2. Julia packages, exactly as pinned in julia/Manifest.toml (ExaModels, MadNLP, CUDA.jl, CUDSS.jl 1.0.0).
#    This also writes julia/LocalPreferences.toml, which the runtime stage copies.
#    The default "native" target ties the precompiled caches to the build machine's CPU, so the
#    image would recompile on other hosts; this is the multi-target list of Julia's release builds.
ENV JULIA_CPU_TARGET="generic;sandybridge,-xsaveopt,clone_all;haswell,-rdrnd,base(1);x86-64-v4,-rdrnd,base(1)"
COPY julia/ julia/
COPY docker/prepare_julia.py docker/
RUN /opt/venv/bin/python docker/prepare_julia.py --docker


FROM nvidia/cuda:${CUDA_VER}-base-ubuntu${LINUX_VER}

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    NVIDIA_VISIBLE_DEVICES=all \
    NVIDIA_DRIVER_CAPABILITIES=compute,utility

# libgomp1: cuDSS's threading layer dlopens libgomp.so.1 (NVIDIA/cuopt#1670).
# The upgrade picks up OS security fixes (the Python packages load the system libssl).
# apt itself is not needed at runtime, so it is removed once the packages are installed.
RUN apt-get update \
 && apt-get upgrade -y \
 && apt-get install -y --no-install-recommends ca-certificates libgomp1 \
 && rm -rf /var/lib/apt/lists/* \
 && dpkg --purge apt libapt-pkg6.0t64

WORKDIR /workspace

# The venv's python links to the uv-managed interpreter, and the Julia kernel spec uses
# absolute paths, so both must keep the same locations as in the builder stage.
COPY --from=builder /opt/python /opt/python
COPY --from=builder /opt/venv /opt/venv
COPY --from=builder /workspace/julia julia/

COPY utils/ utils/
COPY data/ data/
COPY notebooks/ notebooks/
COPY README.md ./
COPY THIRD-PARTY.txt ./

ENV PATH=/opt/venv/bin:$PATH \
    JUPYTER_PORT=8888

EXPOSE 8888
CMD ["sh", "-c", "exec jupyter lab --ip=0.0.0.0 --port=\"${JUPYTER_PORT}\" --no-browser --allow-root --ServerApp.root_dir=/workspace"]
