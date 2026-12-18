# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Small environment checks used by Notebook 0.

Each check returns a `Result` so the notebook can show a friendly table.
A failed check never crashes the notebook: it explains what went wrong.
"""

from __future__ import annotations

import contextlib
import importlib.metadata as md
import io
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path


@contextlib.contextmanager
def quiet():
    """Silence output from native libraries too (plain redirect_stdout misses those)."""
    import os
    import sys

    sys.stdout.flush()
    sys.stderr.flush()
    saved = [os.dup(1), os.dup(2)]
    null = os.open(os.devnull, os.O_WRONLY)
    try:
        os.dup2(null, 1)
        os.dup2(null, 2)
        # Notebooks swap in their own Python-level streams, so silence those too.
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            yield
    finally:
        os.dup2(saved[0], 1)
        os.dup2(saved[1], 2)
        for fd in (*saved, null):
            os.close(fd)


@dataclass
class Result:
    name: str
    ok: bool
    detail: str
    seconds: float = 0.0


def _timed(name, fn):
    """Run fn(); turn any exception into a friendly failed Result."""
    start = time.perf_counter()
    try:
        detail = fn()
        return Result(name, True, detail, time.perf_counter() - start)
    except Exception as exc:  # noqa: BLE001 - we want to catch everything here
        msg = f"{type(exc).__name__}: {str(exc)[:200]}"
        return Result(name, False, msg, time.perf_counter() - start)


def gpu_visible() -> Result:
    def run():
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        name, mem, driver = [p.strip() for p in out.splitlines()[0].split(",")]
        return f"{name}, {mem} memory, driver {driver}"

    return _timed("GPU is visible", run)


def gpu_does_math() -> Result:
    def run():
        import cupy as cp
        import numpy as np

        a = np.random.rand(2000, 2000)
        want = a @ a
        got = cp.asnumpy(cp.asarray(a) @ cp.asarray(a))
        err = float(np.abs(want - got).max())
        if err > 1e-8:
            raise ValueError(f"GPU and CPU answers differ by {err:.1e}")
        return f"GPU and CPU agree (largest difference {err:.1e})"

    return _timed("GPU can do math (CuPy)", run)


def sparse_solver_works() -> Result:
    def run():
        import cupy as cp
        import cupyx.scipy.sparse as csp
        import numpy as np
        import scipy.sparse as sp
        from nvmath.sparse.advanced import DirectSolver, DirectSolverOptions

        n = 300
        rng = np.random.default_rng(0)
        a = (sp.random(n, n, density=0.02, random_state=rng) + sp.eye(n) * 5).tocsr()
        b = rng.random(n)
        opts = DirectSolverOptions()
        # Quiet the "no multithreading library" notice; it only affects CPU-side speed.
        with quiet(), DirectSolver(csp.csr_matrix(a), cp.asarray(b), options=opts) as s:
            s.plan()
            s.factorize()
            x = cp.asnumpy(s.solve())
        resid = float(np.linalg.norm(a @ x - b))
        return f"solved a {n}x{n} sparse system, residual norm {resid:.1e}"

    return _timed("Sparse solver (cuDSS)", run)


def optimizer_works() -> Result:
    def run():
        from cuopt.linear_programming import Problem, SolverSettings
        from cuopt.linear_programming.problem import CONTINUOUS, MAXIMIZE

        with quiet():
            p = Problem("check")
            x = p.addVariable(lb=0, vtype=CONTINUOUS, name="x")
            y = p.addVariable(lb=0, vtype=CONTINUOUS, name="y")
            p.addConstraint(x + 2 * y <= 10, name="c1")
            p.addConstraint(3 * x + y <= 15, name="c2")
            p.setObjective(x + y, sense=MAXIMIZE)
            p.solve(SolverSettings())
        if abs(p.ObjValue - 7.0) > 1e-6:
            raise ValueError(f"expected 7.0, got {p.ObjValue}")
        return f"test linear program solved, objective {p.ObjValue:.1f} (expected 7.0)"

    return _timed("Optimizer (cuOpt)", run)


def julia_works() -> Result:
    def run():
        from jupyter_client.manager import run_kernel

        with run_kernel(kernel_name="grid-science-julia", startup_timeout=180) as kernel:
            kernel.execute(Path(__file__).with_suffix(".jl").read_text(), silent=True)
            reply = kernel.get_shell_msg(timeout=900)["content"]
            if reply["status"] != "ok":
                raise RuntimeError(reply.get("evalue", str(reply)))
        return "Julia + ExaModels solved a test problem on both CPU and GPU"

    return _timed("Julia + ExaModels", run)


def library_versions(names: list[str]) -> list[tuple[str, str]]:
    rows = []
    for n in names:
        try:
            rows.append((n, md.version(n)))
        except md.PackageNotFoundError:
            rows.append((n, "NOT INSTALLED"))
    return rows
