# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Install the tutorial's Julia kernel in the active Python environment."""
import os
import subprocess
import sys
from pathlib import Path

from juliapkg.compat import Compat
from juliapkg.find_julia import find_julia

prefix = Path(sys.prefix)
project = Path(__file__).resolve().parents[1] / "julia"
julia, _ = find_julia(Compat.parse("=1.11.9"), prefix=str(prefix / "julia-runtime"), install=True)
os.environ.update(
    JULIA_DEPOT_PATH=str(prefix / "julia-depot"),
    JULIA_CONDAPKG_BACKEND="Null",
    JULIA_PYTHONCALL_EXE=sys.executable,
    JUPYTER_DATA_DIR=str(prefix / "share" / "jupyter"),
    IJULIA_NODEFAULTKERNEL="1",
)


def run(code):
    subprocess.run([julia, f"--project={project}", "--startup-file=no", "-e", code], check=True)


run("import Pkg; Pkg.instantiate(; allow_autoprecomp=false)")
if "--docker" in sys.argv:
    # No driver is visible during docker build. Select the runtime before loading CUDA again.
    run('import CUDA; CUDA.set_runtime_version!(v"13.4")')
run(
    """
using IJulia, JuMP, GenOpt, ExaModels, MadNLP, MadNLPGPU, CUDA, CUDSS, PythonCall
vars = ["JULIA_DEPOT_PATH", "JULIA_PYTHONCALL_EXE", "JULIA_CONDAPKG_BACKEND"]
IJulia.installkernel("Grid Science Julia", "--project=" * dirname(Base.active_project()),
    "--startup-file=no", "--threads=1", specname="grid-science-julia",
    env=Dict(k => ENV[k] for k in vars))
"""
)
