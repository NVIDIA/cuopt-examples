# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Newton-Raphson power flow that can solve many scenarios at once.

Written for teaching: the same code runs on the CPU (NumPy/SciPy) or the GPU
(CuPy + cuDSS). Only the *linear solve* step differs.

Vocabulary used below
---------------------
V      complex bus voltages, one per bus (magnitude and angle)
Ybus   the grid's admittance matrix (sparse)
Sbus   power injected at each bus (generation minus demand), per unit
ref    slack bus; pv = generator buses; pq = load buses
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla


# --------------------------------------------------------------------------- #
# Loading a grid
# --------------------------------------------------------------------------- #
@dataclass
class Case:
    name: str
    n: int
    baseMVA: float
    Ybus: sp.csr_matrix  # complex, sorted indices, every diagonal stored
    Sbus: np.ndarray  # complex injections (per unit)
    Sload: np.ndarray  # complex demand (per unit), used to scale load
    V0: np.ndarray  # starting guess
    V_ref: np.ndarray  # pandapower's own answer, for checking
    ref: np.ndarray
    pv: np.ndarray
    pq: np.ndarray
    branch: np.ndarray  # pandapower branch table (for line outages)
    pattern: "Pattern" = field(init=False)

    def __post_init__(self):
        self.pattern = Pattern(self)


def load_case(name: str) -> Case:
    """Load a test grid with pandapower and pull out what Newton-Raphson needs."""
    import pandapower as pp
    import pandapower.networks as pn

    net = getattr(pn, name)()
    pp.runpp(net)
    ppc = net._ppc
    internal = ppc["internal"]
    n = ppc["bus"].shape[0]
    baseMVA = float(ppc["baseMVA"])

    Y = internal["Ybus"].tocoo()
    # make sure every diagonal entry is stored, so the pattern is the same for every scenario
    rows = np.concatenate([Y.row, np.arange(n)])
    cols = np.concatenate([Y.col, np.arange(n)])
    vals = np.concatenate([Y.data, np.zeros(n, dtype=complex)])
    Ybus = sp.coo_matrix((vals, (rows, cols)), shape=(n, n)).tocsr()
    Ybus.sort_indices()

    Sload = (ppc["bus"][:, 2] + 1j * ppc["bus"][:, 3]) / baseMVA  # PD, QD columns
    V0 = np.ones(n, dtype=complex)
    gen = ppc["gen"][ppc["gen"][:, 7] > 0]  # in-service generators
    V0[gen[:, 0].astype(int)] = gen[:, 5]  # generator voltage set-points
    ref = np.asarray(internal["ref"], dtype=int)
    V0[ref] = np.abs(V0[ref]) * np.exp(1j * np.deg2rad(ppc["bus"][ref, 8]))  # the slack bus fixes the angle

    return Case(
        name=name,
        n=n,
        baseMVA=baseMVA,
        Ybus=Ybus,
        Sbus=np.asarray(internal["Sbus"], dtype=complex),
        Sload=Sload,
        V0=V0,
        V_ref=np.asarray(internal["V"], dtype=complex),
        ref=np.asarray(internal["ref"], dtype=int),
        pv=np.asarray(internal["pv"], dtype=int),
        pq=np.asarray(internal["pq"], dtype=int),
        branch=ppc["branch"],
    )


class Pattern:
    """Everything that depends only on *where* the non-zeros are (the same for every scenario)."""

    def __init__(self, case: Case):
        Y = case.Ybus
        n = case.n
        self.n, self.nnz = n, Y.nnz
        self.indptr, self.indices = Y.indptr.copy(), Y.indices.copy()
        self.rows = np.repeat(np.arange(n), np.diff(Y.indptr))
        self.cols = self.indices
        self.diag_pos = np.flatnonzero(self.rows == self.cols)  # position of each (i, i)
        assert len(self.diag_pos) == n

        self.pvpq = np.sort(np.concatenate([case.pv, case.pq]))
        self.pq = case.pq
        npvpq, npq = len(self.pvpq), len(self.pq)
        self.dim = npvpq + npq

        # "Add up each row" as a sparse 0/1 matrix: (values per entry) @ R = (sum per row)
        self.R = sp.csr_matrix((np.ones(self.nnz), (np.arange(self.nnz), self.rows)), shape=(self.nnz, n))

        # Work out which entries of the four value arrays end up where in the Jacobian.
        # We label every entry with its own number, let SciPy slice and stack the blocks,
        # and read the labels back: that tells us where each number must be copied from.
        def tagged(block):
            data = (np.arange(self.nnz) + 1 + block * self.nnz).astype(np.float64)
            return sp.csr_matrix((data, self.indices, self.indptr), shape=(n, n))

        t = [tagged(b) for b in range(4)]
        J = sp.bmat(
            [
                [t[0][self.pvpq][:, self.pvpq], t[1][self.pvpq][:, self.pq]],
                [t[2][self.pq][:, self.pvpq], t[3][self.pq][:, self.pq]],
            ],
            format="csr",
        )
        J.sort_indices()
        self.J_indptr, self.J_indices = J.indptr.copy(), J.indices.copy()
        self.J_gather = J.data.astype(np.int64) - 1
        self.J_nnz = J.nnz


# --------------------------------------------------------------------------- #
# Scenarios
# --------------------------------------------------------------------------- #
def load_scenarios(case: Case, scales: np.ndarray) -> np.ndarray:
    """Injection vector for each load level (1.0 = the base case). Shape (B, n)."""
    scales = np.asarray(scales, dtype=float)[:, None]
    return case.Sbus[None, :] + (1.0 - scales) * case.Sload[None, :]


def line_outage_admittances(case: Case):
    """For N-1 studies: Ybus values with one branch removed, for every branch.

    Returns (Y_values (B, nnz), branch_ids (B,)). Branches whose removal would cut off part of the
    grid (an "island") are left out. They need special handling that we skip here.
    """
    pat = case.pattern
    Y = case.Ybus
    br = case.branch
    status = br[:, 10] > 0
    f = br[:, 0].real.astype(int)
    t = br[:, 1].real.astype(int)
    r, x, b = br[:, 2].real, br[:, 3].real, br[:, 4].real
    tap = np.where(br[:, 8].real == 0, 1.0, br[:, 8].real)
    shift = np.deg2rad(br[:, 9].real)
    tapc = tap * np.exp(1j * shift)
    ys = 1.0 / (r + 1j * x)
    yff = (ys + 1j * b / 2) / (tap * tap)
    yft = -ys / np.conj(tapc)
    ytf = -ys / tapc
    ytt = ys + 1j * b / 2

    # where does entry (i, j) live in the value array?
    pos = {(int(i), int(j)): k for k, (i, j) in enumerate(zip(pat.rows, pat.cols))}

    # An outage "islands" part of the grid when the branch is the only link (a bridge).
    import collections

    import networkx as nx

    in_service = np.flatnonzero(status)
    edges = [(min(f[k], t[k]), max(f[k], t[k])) for k in in_service]
    multiplicity = collections.Counter(edges)
    bridges = {(min(u, v), max(u, v)) for u, v in nx.bridges(nx.Graph(edges))}

    out_vals, out_ids = [], []
    base = Y.data.copy()
    for k, e in zip(in_service, edges):
        if multiplicity[e] == 1 and e in bridges:
            continue
        v = base.copy()
        for (i, j, y) in ((f[k], f[k], yff[k]), (f[k], t[k], yft[k]), (t[k], f[k], ytf[k]), (t[k], t[k], ytt[k])):
            v[pos[(int(i), int(j))]] -= y
        out_vals.append(v)
        out_ids.append(k)
    return np.array(out_vals), np.array(out_ids)


# --------------------------------------------------------------------------- #
# Newton-Raphson, many scenarios at once
# --------------------------------------------------------------------------- #
@dataclass
class Result:
    V: np.ndarray  # (B, n) complex voltages
    converged: np.ndarray  # (B,) bool
    iterations: int
    mismatch: np.ndarray  # (B,) final worst power error
    seconds: float  # total, including the one-time analysis
    timings: dict
    analysis_seconds: float = 0.0  # one-time cost of studying the matrix pattern (GPU only)
    history: list = field(default_factory=list)  # worst power error after each iteration

    @property
    def seconds_reusing_analysis(self) -> float:
        """Time when the pattern analysis was already done earlier (the usual case in practice)."""
        return self.seconds - self.analysis_seconds


def _jacobian_data(xp, pat, Yv, V, current, prod):
    """Numbers of the Jacobian for every scenario at once, laid out as (B, J_nnz)."""
    Vm = xp.abs(V)
    Vn = V / Vm
    Vr = V[:, pat.rows]
    dVa = -1j * Vr * xp.conj(prod)
    dVm = Vr * xp.conj(Yv) * xp.conj(Vn[:, pat.cols])
    dVa[:, pat.diag_pos] += 1j * V * xp.conj(current)
    dVm[:, pat.diag_pos] += xp.conj(current) * Vn
    vals = xp.concatenate([dVa.real, dVm.real, dVa.imag, dVm.imag], axis=1)
    return vals[:, pat.J_gather_dev]


def newton_power_flow(
    case: Case,
    Sbus,
    Yvals=None,
    device: str = "cpu",
    tol: float = 1e-8,
    max_iter: int = 20,
    solver=None,
    cpu_solver: str = "klu",
    V_start=None,
) -> Result:
    """Solve many power flows. Sbus has shape (B, n); Yvals is None (shared grid) or (B, nnz)."""
    pat = case.pattern
    on_gpu = device == "gpu"
    if on_gpu:
        import cupy as xp
        import cupyx.scipy.sparse as xsp
    else:
        xp = np
        xsp = sp

    B, n = Sbus.shape
    if Yvals is None:
        Yvals = np.broadcast_to(case.Ybus.data, (B, pat.nnz))
    Yv = xp.asarray(np.ascontiguousarray(Yvals))
    Sb = xp.asarray(Sbus)
    R = xsp.csr_matrix(pat.R)
    pat.J_gather_dev = xp.asarray(pat.J_gather)
    pvpq, pq = xp.asarray(pat.pvpq), xp.asarray(pat.pq)
    npvpq = len(pat.pvpq)

    start = case.V0 if V_start is None else V_start
    V = xp.tile(xp.asarray(start), (B, 1))
    Vm, Va = xp.abs(V), xp.angle(V)
    timings = {"mismatch": 0.0, "jacobian": 0.0, "linear solve": 0.0, "update": 0.0}
    analysis = 0.0

    def sync():
        if on_gpu:
            xp.cuda.Device().synchronize()

    def tick():
        sync()
        return time.perf_counter()

    t_start = tick()
    mism = xp.full(B, xp.inf)
    history = []
    it = 0
    for it in range(max_iter + 1):
        t0 = tick()
        prod = Yv * V[:, pat.cols]  # every Y_ij * V_j
        current = (R.T @ prod.T).T  # add up each row -> bus currents
        S = V * xp.conj(current)
        mis = S - Sb
        F = xp.concatenate([mis.real[:, pvpq], mis.imag[:, pq]], axis=1)
        mism = xp.abs(F).max(axis=1)
        history.append(float(xp.nanmax(mism)))
        t1 = tick()
        timings["mismatch"] += t1 - t0
        if bool(xp.nanmax(mism) < tol) or it == max_iter:
            break

        data = _jacobian_data(xp, pat, Yv, V, current, prod)
        t2 = tick()
        timings["jacobian"] += t2 - t1

        if solver is None:
            solver = make_solver(device, cpu_solver)
        dx = solver(data, -F, pat)
        t3 = tick()
        spent = getattr(solver, "pop_analysis_seconds", lambda: 0.0)()
        analysis += spent
        timings["linear solve"] += t3 - t2 - spent

        Va[:, pvpq] += dx[:, :npvpq]
        Vm[:, pq] += dx[:, npvpq:]
        V = Vm * xp.exp(1j * Va)
        t4 = tick()
        timings["update"] += t4 - t3

    total = tick() - t_start
    mism_h = xp.asnumpy(mism) if on_gpu else np.asarray(mism)
    V_h = xp.asnumpy(V) if on_gpu else np.asarray(V)
    timings["analysis (once)"] = analysis
    return Result(
        V=V_h,
        converged=mism_h < tol,
        iterations=it,
        mismatch=mism_h,
        seconds=total,
        timings=timings,
        analysis_seconds=analysis,
        history=history,
    )


# --------------------------------------------------------------------------- #
# The linear solve: J dx = -F  (this is where the CPU and the GPU differ)
# --------------------------------------------------------------------------- #
def make_solver(device: str, backend: str = "superlu"):
    """Return solve(J_data (B, nnz), rhs (B, m), pattern) -> dx (B, m)."""
    if device == "cpu":

        def solve_cpu(data, rhs, pat):
            m = pat.dim
            out = np.empty_like(rhs)
            for b in range(data.shape[0]):
                J = sp.csc_matrix(sp.csr_matrix((data[b], pat.J_indices, pat.J_indptr), shape=(m, m)))
                if backend == "klu":
                    from PyKLU import Klu  # KLU from SuiteSparse, made for circuit-like matrices

                    out[b] = Klu(J).solve(rhs[b])
                else:
                    out[b] = spla.splu(J).solve(rhs[b])  # SuperLU, comes with SciPy
            return out

        return solve_cpu
    return GpuBatchSolver()


class GpuBatchSolver:
    """Solve a batch of sparse systems that share one non-zero pattern, with cuDSS.

    The expensive "analysis" of the pattern is done once and reused in every later call.
    """

    def __init__(self):
        self.solver = None
        self.key = None
        self._analysis = 0.0

    def pop_analysis_seconds(self) -> float:
        spent, self._analysis = self._analysis, 0.0
        return spent

    def __call__(self, data, rhs, pat):
        import cupy as cp
        import cupyx.scipy.sparse as csp
        from nvmath.sparse.advanced import DirectSolver

        B, m = rhs.shape
        key = (B, m, pat.J_nnz)
        if self.solver is None or self.key != key:
            self.close()
            # Keep our own buffers. Later calls overwrite their contents *in place*, so the
            # solver keeps the analysis it did for this pattern (that is the expensive part).
            self.data_buf = cp.ascontiguousarray(data).copy()
            self.rhs_buf = cp.ascontiguousarray(rhs).copy()
            indptr, indices = cp.asarray(pat.J_indptr), cp.asarray(pat.J_indices)
            mats = [csp.csr_matrix((self.data_buf[b], indices, indptr), shape=(m, m)) for b in range(B)]
            rhss = [self.rhs_buf[b] for b in range(B)]
            self.solver = DirectSolver(mats, rhss)
            t0 = time.perf_counter()
            self.solver.plan()  # analysis: done once for this pattern
            cp.cuda.Device().synchronize()
            self._analysis = time.perf_counter() - t0
            self.key = key
        else:
            self.data_buf[...] = data  # new numbers, same pattern
            self.rhs_buf[...] = rhs
        self.solver.factorize()  # numbers changed, so factor again
        xs = self.solver.solve()
        return cp.stack(list(xs))

    def close(self):
        if self.solver is not None:
            self.solver.free()
            self.solver = None


def newton_power_flow_chunked(
    case: Case, Sbus, Yvals=None, chunk: int = 256, V_start=None, solver=None, **kw
) -> Result:
    """Solve a long list of scenarios in equal-sized chunks.

    The GPU has limited memory, so very large batches are cut into chunks. The last chunk is
    padded by repeating its final scenario, so every chunk has the same size and the solver's
    one-time analysis can be reused for all of them.
    """
    B = Sbus.shape[0]
    solver = solver or GpuBatchSolver()
    outs = []
    for lo in range(0, B, chunk):
        hi = min(lo + chunk, B)
        idx = np.arange(lo, lo + chunk).clip(max=B - 1)  # pad the final chunk
        Y = None if Yvals is None else Yvals[idx]
        outs.append(
            (hi - lo, newton_power_flow(case, Sbus[idx], Yvals=Y, device="gpu", solver=solver, V_start=V_start, **kw))
        )
    V = np.concatenate([r.V[:k] for k, r in outs])
    conv = np.concatenate([r.converged[:k] for k, r in outs])
    mis = np.concatenate([r.mismatch[:k] for k, r in outs])
    timings = {k: sum(r.timings[k] for _, r in outs) for k in outs[0][1].timings}
    return Result(
        V=V,
        converged=conv,
        iterations=max(r.iterations for _, r in outs),
        mismatch=mis,
        seconds=sum(r.seconds for _, r in outs),
        timings=timings,
        analysis_seconds=sum(r.analysis_seconds for _, r in outs),
    )


def cpu_seconds_per_scenario(case: Case, Sbus, Yvals=None, n: int = 8, V_start=None) -> float:
    """Measure the CPU on the first few scenarios and report seconds per scenario.

    (Running every scenario on the CPU would take a long time, and the cost per scenario is steady.)
    """
    n = min(n, Sbus.shape[0])
    Y = None if Yvals is None else Yvals[:n]
    r = newton_power_flow(case, Sbus[:n], Yvals=Y, device="cpu", V_start=V_start)
    return r.seconds / n
