# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Refresh Notebook 3's example results with python -m utils.run_opf_examples."""

import json
import os
import platform
import time
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

import cupy as cp

from . import opf

DATA = Path(__file__).resolve().parents[1] / "data"
GRIDS = {
    "case118": (0, 177),
    "case1354pegase": (25, 100, 200, 400),
    "case2869pegase": (50, 100, 150),
}


def run_examples(path=DATA / "opf_results.json", time_limit=300.0):
    device = cp.cuda.runtime.getDeviceProperties(cp.cuda.Device().id)
    cpu = platform.processor()
    cpu_info = Path("/proc/cpuinfo")
    if cpu_info.exists():
        cpu = next(
            (
                line.split(":", 1)[1].strip()
                for line in cpu_info.read_text().splitlines()
                if line.startswith("model name")
            ),
            cpu,
        )
    affinity = sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None
    cpu_count = len(affinity) if affinity is not None else os.cpu_count()
    rows = []
    benchmark = {
        "hardware": {
            "cpu": cpu,
            "cpu_cores_logical": cpu_count,
            "gpu": f"{device['name'].decode()}, {device['totalGlobalMem'] // (1024 ** 2)} MiB",
            "scipy": version("scipy"),
            "linopy": version("linopy"),
            "highspy": version("highspy"),
            "cuopt": version("cuopt-cu13"),
            "nvidia-cudss": version("nvidia-cudss-cu13"),
            "python": platform.python_version(),
        },
        "timing": {
            "seconds": "Wall-clock time around Linopy Model.solve, including solver setup and result assignment.",
            "solver_seconds": (
                "Native solver-reported runtime: HiGHS getRunTime or cuOpt get_solve_time; " "null if unavailable."
            ),
            "build_s": "Wall-clock time constructing the Linopy model, excluded from both solve timings.",
        },
        "execution": {
            "cpu_affinity": affinity,
            "openmp_threads": os.getenv("OMP_NUM_THREADS"),
            "openblas_threads": os.getenv("OPENBLAS_NUM_THREADS"),
            "model_interface": "Linopy direct",
        },
        "options": {"cuopt-barrier": opf.CUOPT_BARRIER_OPTIONS},
        "time_limit": time_limit,
        "rows": rows,
    }
    for name, counts in GRIDS.items():
        case = opf.load_opf_case(name, cache_dir=str(DATA))
        for k in counts:
            started = time.perf_counter()
            lp = opf.build_lp(case, case.outage_order[:k])
            build_s = time.perf_counter() - started
            for solver in opf.BENCHMARK_SOLVERS:
                print(f"{name} K={k} {solver}", flush=True)
                result = opf.benchmark_solve(lp, solver, time_limit)
                rows.append(
                    dict(case=name, K=k, rows=lp.shape[0], cols=lp.shape[1], nnz=lp.A.nnz, build_s=build_s, **result)
                )
                solver_s = result["solver_seconds"]
                reported = "unavailable" if solver_s is None else f"{solver_s:.2f} s"
                print(f"  solver: {reported}; wall: {result['seconds']:.2f} s; {result['status']}", flush=True)

    path = Path(path)
    with TemporaryDirectory(dir=path.parent) as directory:
        temporary = Path(directory) / path.name
        temporary.write_text(json.dumps(benchmark, indent=1, allow_nan=False) + "\n")
        temporary.replace(path)
    return benchmark


if __name__ == "__main__":
    run_examples()
