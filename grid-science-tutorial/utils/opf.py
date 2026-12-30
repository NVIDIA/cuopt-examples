# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""DC optimal power flow (and its N-1 secure version) with Linopy.

Linopy defines the variables, constraints and objective. Matrix exports support
the standard-form illustrations and linear algebra experiments in Notebook 3:

    minimize    c^T x
    subject to  A x = b
                l <= x <= u

* ``x`` holds generator outputs ``p`` (shared by every scenario), then, for each scenario,
  the bus angles ``theta`` and the line flows ``f``.
* Each scenario is the base grid, or the grid with exactly one line removed.
* A removed line keeps its place in the matrix: its flow is simply fixed to zero.
  (The same "keep the pattern, change the numbers" trick as Notebook 2.)

Units: MW for power, radians for angles, susceptance in MW per radian.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from functools import cached_property, partial

import linopy
import numpy as np
import pandas as pd
import scipy.sparse as sp
import xarray as xr


# --------------------------------------------------------------------------- #
# A grid, reduced to what DC-OPF needs
# --------------------------------------------------------------------------- #
@dataclass
class OPFCase:
    name: str
    n: int  # buses
    baseMVA: float
    gen_bus: np.ndarray  # (G,) bus of each generator
    pmin: np.ndarray  # (G,) MW
    pmax: np.ndarray  # (G,) MW
    cost: np.ndarray  # (G,) cost per MWh (linear)
    demand: np.ndarray  # (N,) MW
    from_bus: np.ndarray  # (L,)
    to_bus: np.ndarray  # (L,)
    b: np.ndarray  # (L,) susceptance, MW per radian
    rating: np.ndarray  # (L,) normal flow limit, MW
    ref: int  # slack bus (its angle is fixed to 0)
    notes: dict = field(default_factory=dict)
    outage_order: np.ndarray | None = None  # outages ranked from most to least damaging (set by load_opf_case)

    @property
    def G(self):
        return len(self.gen_bus)

    @property
    def L(self):
        return len(self.from_bus)


def three_bus(congested: bool, limit: float = 90.0) -> OPFCase:
    """The classic 3-bus example: cheap generator at bus 0, expensive one at bus 1, all demand at bus 2."""
    base = 100.0
    x = 0.1  # per-unit reactance of every line
    return OPFCase(
        name="three_bus",
        n=3,
        baseMVA=base,
        gen_bus=np.array([0, 1]),
        pmin=np.array([0.0, 0.0]),
        pmax=np.array([200.0, 200.0]),
        cost=np.array([10.0, 30.0]),
        demand=np.array([0.0, 0.0, 150.0]),
        from_bus=np.array([0, 1, 0]),
        to_bus=np.array([2, 2, 1]),
        b=np.full(3, base / x),
        rating=np.array([limit if congested else 1e4, 1e4, 1e4]),
        ref=0,
    )


def load_opf_case(name: str, seed: int = 0, margin: float = 1.6, cache_dir: str | None = "data") -> OPFCase:
    """Load an IEEE / PEGASE grid from pandapower and make it LP-ready.

    Decisions (also told to the reader in Notebook 3):
    * Generator cost: the linear part of the case's own cost table, if the costs differ between
      generators. The PEGASE cases ship with the same cost (1.0) for every generator, which would make
      the problem pointless, so we draw synthetic costs between 10 and 60 per MWh (fixed seed).
    * Line limits: IEEE-118 has none in pandapower (9900 MW = "unlimited") and the PEGASE limits are not
      designed for a DC dispatch, so we derive them from the flows of a reference dispatch (``set_ratings``).
    """
    import pandapower as pp
    import pandapower.networks as pn

    net = getattr(pn, name)()
    pp.runpp(net)
    ppc = net._ppc
    n = ppc["bus"].shape[0]
    baseMVA = float(ppc["baseMVA"])
    lk = net._pd2ppc_lookups

    # ---- generators: row 0 of the ppc table is the slack (ext_grid), then the ordinary generators
    rows = np.concatenate([np.asarray(lk["ext_grid"], dtype=int), np.asarray(lk["gen"], dtype=int)])
    gen_bus = ppc["gen"][rows, 0].real.astype(int)
    pmin = np.concatenate(
        [
            net.ext_grid.get("min_p_mw", np.full(len(net.ext_grid), np.nan)).to_numpy(float),
            net.gen["min_p_mw"].to_numpy(float),
        ]
    )
    pmax = np.concatenate(
        [
            net.ext_grid.get("max_p_mw", np.full(len(net.ext_grid), np.nan)).to_numpy(float),
            net.gen["max_p_mw"].to_numpy(float),
        ]
    )
    cost_tbl = net.poly_cost
    cost = np.full(len(rows), np.nan)
    for i, (et, idx) in enumerate([("ext_grid", j) for j in net.ext_grid.index] + [("gen", j) for j in net.gen.index]):
        sel = cost_tbl[(cost_tbl.et == et) & (cost_tbl.element == idx)]
        if len(sel):
            cost[i] = float(sel.iloc[0]["cp1_eur_per_mw"])
    notes = {}
    # fill missing limits with something safe
    demand = ppc["bus"][:, 2].real.copy()
    total = demand.sum()
    pmin = np.where(np.isnan(pmin), 0.0, pmin)
    pmax = np.where(np.isnan(pmax), total, pmax)
    if np.nanstd(cost) < 1e-9 or np.isnan(cost).any():
        rng = np.random.default_rng(seed)
        cost = rng.uniform(10.0, 60.0, size=len(rows))
        notes["costs"] = "synthetic (uniform 10-60 per MWh, seed %d): the case ships one identical cost" % seed
    else:
        notes["costs"] = "from the case (linear part only; the quadratic term is dropped)"

    # ---- lines
    br = ppc["branch"]
    live = br[:, 10].real > 0
    f = br[live, 0].real.astype(int)
    t = br[live, 1].real.astype(int)
    x = br[live, 3].real
    tap = np.where(br[live, 8].real == 0, 1.0, br[live, 8].real)
    b = baseMVA / (x * tap)
    rate = br[live, 5].real.copy()

    case = OPFCase(
        name=name,
        n=n,
        baseMVA=baseMVA,
        gen_bus=gen_bus,
        pmin=pmin,
        pmax=pmax,
        cost=cost,
        demand=demand,
        from_bus=f,
        to_bus=t,
        b=b,
        rating=rate,
        ref=int(np.flatnonzero(ppc["bus"][:, 1].real == 3)[0]),
        notes=notes,
    )
    import json
    import pathlib

    cache = None
    if cache_dir is not None:
        cache = pathlib.Path(cache_dir) / f"opf_limits_{name}_m{margin}.npz"
    if cache is not None and cache.exists():
        z = np.load(cache, allow_pickle=False)
        case.rating = z["rating"]
        case.outage_order = z["outage_order"]
        case.notes.update(json.loads(str(z["notes"])))
        return case
    p0 = set_ratings(case, margin)
    case.outage_order = rank_outages(case, p0)[0]  # most damaging first, for the cheapest dispatch
    if cache is not None:
        cache.parent.mkdir(exist_ok=True)
        np.savez(cache, rating=case.rating, outage_order=case.outage_order, notes=json.dumps(case.notes))
    return case


def _dc_engine(case: OPFCase):
    """Factor the DC network matrix once; reused for every 'what if this line fails?' question."""
    import scipy.sparse.linalg as spla

    N, L = case.n, case.L
    inc = sp.csr_matrix(
        (
            np.concatenate([np.ones(L), -np.ones(L)]),
            (np.concatenate([np.arange(L), np.arange(L)]), np.concatenate([case.from_bus, case.to_bus])),
        ),
        shape=(L, N),
    )
    Bbus = (inc.T @ sp.diags(case.b) @ inc).tocsc()
    keep = np.setdiff1d(np.arange(N), [case.ref])
    return spla.splu(Bbus[keep][:, keep].tocsc()), keep


def post_outage_flows(case: OPFCase, p: np.ndarray, outages=None):
    """Line flows for dispatch ``p``: the base case, then after each single outage.

    Uses one factorization of the network matrix and a rank-one correction per outage
    (the "line outage distribution factor" trick power engineers know), so it is cheap.
    Yields (outage line or -1, flows in MW).
    """
    lu, keep = _dc_engine(case)
    N = case.n
    inj = -case.demand.copy()
    np.add.at(inj, case.gen_bus, p)
    theta = np.zeros(N)
    theta[keep] = lu.solve(inj[keep])
    flow = case.b * (theta[case.from_bus] - theta[case.to_bus])
    yield -1, flow
    for k in valid_outages(case) if outages is None else outages:
        e = np.zeros(N)
        e[case.from_bus[k]] += 1
        e[case.to_bus[k]] -= 1
        z = np.zeros(N)
        z[keep] = lu.solve(e[keep])
        resp = case.b * (z[case.from_bus] - z[case.to_bus])  # how every line reacts to a transfer across line k
        denom = 1 - resp[k]
        if abs(denom) < 1e-9:
            continue
        after = flow + resp / denom * flow[k]
        after[k] = 0.0
        yield int(k), after


def reference_dispatch(case: OPFCase) -> np.ndarray:
    """A plain 'pro-rata' dispatch: every generator makes the same share of its capacity (cost is ignored)."""
    cap = np.maximum(np.minimum(case.pmax, 0.1 * case.demand.sum()), case.pmin)  # ignore absurdly large capacities
    share = (case.demand.sum() - case.pmin.sum()) / (cap - case.pmin).sum()
    return case.pmin + float(np.clip(share, 0.0, 1.0)) * (cap - case.pmin)


def set_ratings(case: OPFCase, margin: float = 1.6, emergency: float = 1.2, floor_mw: float = 30.0):
    """Give every line a flow limit, so that the secure problem is guaranteed to have a solution.

    1. Take a reference dispatch that ignores cost (every generator at the same share of its capacity).
    2. Compute every line's flow for it: in the intact grid and after every single outage.
    3. Set  limit = margin x max( intact flow, worst post-outage flow / emergency ),  at least ``floor_mw``.

    The reference dispatch then satisfies every limit in every scenario, so the problem always has a
    solution (the reference itself). But it is not the CHEAPEST dispatch, so the cheap dispatch breaks
    some limits and the optimiser must find a better compromise: some limits bind, which is what makes
    the problem interesting. These limits are NOT real ratings.
    Returns the cheapest dispatch when limits are ignored (used to rank outages).
    """
    p_ref = reference_dispatch(case)
    peak_base = np.zeros(case.L)
    peak_post = np.zeros(case.L)
    for k, f in post_outage_flows(case, p_ref):
        if k < 0:
            peak_base = np.abs(f)
        else:
            peak_post = np.maximum(peak_post, np.abs(f))
    rating = np.maximum(margin * np.maximum(peak_base, peak_post / emergency), floor_mw)
    case.rating = np.full(case.L, 1e6)
    lp = build_lp(case, outages=[])
    free = solve_highs(lp, method="highs-ds")
    case.rating = rating
    case.notes["rating_rule"] = (
        f"flows of a cost-blind reference dispatch (every generator at the same share of capacity), "
        f"intact and after every single outage, x {margin}; at least {floor_mw:.0f} MW"
    )
    case.notes["free_cost"] = float(free.objective)
    case.notes["reference_cost"] = float(case.cost @ p_ref)
    return free.x[: case.G]


# --------------------------------------------------------------------------- #
# The linear program
# --------------------------------------------------------------------------- #
@dataclass
class LP:
    """Linopy formulation with matrix views for the notebook's illustrations."""

    model: linopy.Model
    case: OPFCase
    outages: list
    G: int
    N: int
    L: int
    n_blocks: int
    angle_unit: float = 1.0  # angles are stored as phi = theta * angle_unit (a pure change of units, for good scaling)

    # Linopy owns the formulation; these exports keep the notebook's matrix
    # illustrations and sparse linear algebra experiments available.
    @cached_property
    def A(self):
        return self.model.matrices.A.tocsr()

    @cached_property
    def b(self):
        return self.model.matrices.b

    @cached_property
    def c(self):
        return self.model.matrices.c

    @cached_property
    def lb(self):
        return self.model.matrices.lb

    @cached_property
    def ub(self):
        return self.model.matrices.ub

    @property
    def shape(self):
        return self.A.shape

    def block_offset(self, j):
        return self.G + j * (self.N + self.L)

    def extract(self, x):
        """Split a solution vector into generation, angles and flows (one row per scenario)."""
        x = np.asarray(x)
        p = x[: self.G]
        theta = np.empty((self.n_blocks, self.N))
        flow = np.empty((self.n_blocks, self.L))
        for j in range(self.n_blocks):
            o = self.block_offset(j)
            theta[j] = x[o : o + self.N] / self.angle_unit
            flow[j] = x[o + self.N : o + self.N + self.L]
        return {"p": p, "theta": theta, "flow": flow}


def build_lp(case: OPFCase, outages, emergency: float = 1.2, angle_unit: float | str | None = None) -> LP:
    """Assemble the (security-constrained) DC-OPF.

    outages    list of line numbers; one extra scenario per entry. Empty list = plain DC-OPF.
    emergency  after an outage, lines may carry ``emergency`` x their normal limit for a short time.
    angle_unit  optional change of units for the angle unknowns (phi = theta * angle_unit). "auto" or a number
               keeps the matrix entries similar in size, which helps solvers on grids whose susceptances
               span several orders of magnitude (PEGASE). It does not change the problem.
    """
    if angle_unit == "auto":
        angle_unit = float(np.median(case.b))
    unit = 1.0 if angle_unit is None else float(angle_unit)
    G, N, L = case.G, case.n, case.L
    outages = [int(k) for k in outages]
    model = linopy.Model()
    buses = pd.RangeIndex(N, name="bus")
    lines = pd.RangeIndex(L, name="line")
    generators = pd.RangeIndex(G, name="generator")
    p = model.add_variables(lower=case.pmin, upper=case.pmax, coords=[generators], name="p")
    model.add_objective((p * xr.DataArray(case.cost, dims="generator")).sum())

    def by_bus(variable, mapping, dim):
        group = xr.DataArray(mapping, dims=dim, name="bus")
        return variable.groupby(group).sum().reindex(bus=buses, fill_value=0)

    generation = by_bus(p, case.gen_bus, "generator")
    for j, out in enumerate([-1, *outages]):
        angle_lower = np.full(N, -np.inf)
        angle_upper = np.full(N, np.inf)
        angle_lower[case.ref] = angle_upper[case.ref] = 0.0
        theta = model.add_variables(lower=angle_lower, upper=angle_upper, coords=[buses], name=f"theta_{j}")
        limit = case.rating * (1.0 if j == 0 else emergency)
        susceptance = case.b.copy() / unit
        if out >= 0:
            limit[out] = 0.0
            susceptance[out] = 0.0
        flow = model.add_variables(lower=-limit, upper=limit, coords=[lines], name=f"flow_{j}")

        # Shared generation, with separate network equations for each scenario.
        net_flow = by_bus(flow, case.from_bus, "line") - by_bus(flow, case.to_bus, "line")
        model.add_constraints(net_flow - generation == -xr.DataArray(case.demand, dims="bus"), name=f"balance_{j}")
        theta_from = theta.isel(bus=case.from_bus).rename(bus="line").assign_coords(line=lines)
        theta_to = theta.isel(bus=case.to_bus).rename(bus="line").assign_coords(line=lines)
        model.add_constraints(
            flow - xr.DataArray(susceptance, dims="line") * (theta_from - theta_to) == 0, name=f"dc_flow_{j}"
        )

    model.constraints.sanitize_zeros()
    return LP(model=model, case=case, outages=outages, G=G, N=N, L=L, n_blocks=len(outages) + 1, angle_unit=unit)


# --------------------------------------------------------------------------- #
# Solving: HiGHS on the CPU, cuOpt on the GPU
# --------------------------------------------------------------------------- #
@dataclass
class Solved:
    x: np.ndarray | None
    objective: float
    seconds: float
    status: str
    solver: str
    duals: np.ndarray | None = None  # one value per row
    detail: dict = field(default_factory=dict)

    @property
    def ok(self):
        return self.x is not None


def _solve(lp: LP, solver_name: str, solver_label: str, **options) -> Solved:
    """Solve through Linopy, retaining the notebook's vector and dual ordering."""
    model = lp.model
    started = time.perf_counter()
    try:
        status, termination = model.solve(solver_name=solver_name, io_api="direct", **options)
        seconds = time.perf_counter() - started
        ok = status == "ok" and termination == "optimal"
        x = np.concatenate([v.solution.values.ravel() for _, v in model.variables.items()]) if ok else None
        duals = np.concatenate([c.dual.values.ravel() for _, c in model.constraints.items()]) if ok else None
        detail = {"solve_time_reported": model.solver.report.runtime}
        return Solved(
            x=x,
            objective=float(model.objective.value) if ok else np.nan,
            seconds=seconds,
            status=termination,
            solver=solver_label,
            duals=duals,
            detail=detail,
        )
    finally:
        # Avoid retaining native solver/GPU allocations between benchmark runs.
        model.solver = None


def solve_highs(lp: LP, method: str = "highs-ds", time_limit: float = 300.0, tol: float | None = None) -> Solved:
    """CPU baseline: HiGHS through Linopy, using simplex or interior point."""
    algorithms = {"highs-ds": "simplex", "highs-ipm": "ipm"}
    opts = {"time_limit": time_limit, "solver": algorithms[method], "output_flag": False}
    if method == "highs-ds":
        opts["simplex_strategy"] = 1  # dual simplex
    if tol is not None:
        opts.update(primal_feasibility_tolerance=tol, dual_feasibility_tolerance=tol)
        if method == "highs-ipm":
            opts["ipm_optimality_tolerance"] = tol
    return _solve(lp, "highs", method, **opts)


def solve_cuopt(
    lp: LP,
    method: str = "pdlp",
    time_limit: float = 300.0,
    rel_tol: float | None = None,
    log: bool = False,
    log_file: str | None = None,
    pdlp_mode: str | None = None,
    *,
    solver_options: dict[str, bool | int | float | str] | None = None,
) -> Solved:
    """Solve through Linopy's direct cuOpt interface.

    Methods: "pdlp" and "barrier" on the GPU, "dual_simplex" on the CPU,
    or "concurrent". Named arguments take precedence over solver_options.
    """
    codes = {"concurrent": 0, "pdlp": 1, "dual_simplex": 2, "barrier": 3}
    opts = dict(solver_options or {})
    opts.update(method=codes[method], time_limit=float(time_limit), log_to_console=bool(log))
    if log_file:
        opts["log_file"] = str(log_file)
    if pdlp_mode:
        from cuopt.linear_programming import PDLPSolverMode

        opts["pdlp_solver_mode"] = int(getattr(PDLPSolverMode, pdlp_mode).value)
    if rel_tol is not None:
        opts.update(relative_primal_tolerance=rel_tol, relative_dual_tolerance=rel_tol, relative_gap_tolerance=rel_tol)
    return _solve(lp, "cuopt", f"cuopt-{method}", **opts)


def max_violation(lp: LP, x: np.ndarray) -> dict:
    """How badly does a solution break the constraints? (MW; zero means perfectly feasible.)"""
    x = np.asarray(x)
    eq = np.abs(lp.A @ x - lp.b).max()
    low = np.maximum(lp.lb - x, 0).max()
    up = np.maximum(x - lp.ub, 0).max()
    return {"balance_and_flow_equations": float(eq), "bounds": float(max(low, up))}


CUOPT_BARRIER_OPTIONS = {
    "augmented": 1,
    "barrier_adaptive_regularization": 1,
    "barrier_dual_initial_point": 1,
}


BENCHMARK_SOLVERS = {
    "highs-ds": (solve_highs, "highs-ds"),
    "highs-ipm": (solve_highs, "highs-ipm"),
    "cuopt-dual-simplex": (solve_cuopt, "dual_simplex"),
    "cuopt-barrier": (partial(solve_cuopt, solver_options=CUOPT_BARRIER_OPTIONS), "barrier"),
    "cuopt-pdlp": (solve_cuopt, "pdlp"),
}


def benchmark_solve(lp: LP, solver: str, time_limit: float) -> dict:
    """Record wall and solver-reported times, status, and solution accuracy.

    ``seconds`` measures the Linopy solve call, including conversion and result
    assignment. ``solver_seconds`` is the native solver timer, or None when
    unavailable; it is never replaced with wall time.
    """
    solve, method = BENCHMARK_SOLVERS[solver]
    result = solve(lp, method, time_limit=time_limit)
    return {
        "solver": solver,
        "seconds": result.seconds,
        "solver_seconds": result.detail.get("solve_time_reported"),
        "objective": result.objective if result.ok else None,
        "ok": result.ok,
        "status": result.status,
        "violation": max_violation(lp, result.x) if result.ok else None,
    }


# --------------------------------------------------------------------------- #
# Which outages matter? (needed for the bigger grids)
# --------------------------------------------------------------------------- #
def rank_outages(case: OPFCase, p: np.ndarray, emergency: float = 1.2, top: int | None = None):
    """Rank every outage by how badly it overloads lines for dispatch ``p`` (worst first)."""
    limit = emergency * case.rating
    ids, worst = [], []
    for k, f in post_outage_flows(case, p):
        if k < 0:
            continue
        ids.append(k)
        worst.append(float(np.max(np.abs(f) - limit)))
    ids = np.array(ids)
    worst = np.array(worst)
    order = np.argsort(-worst)
    if top is not None:
        order = order[:top]
    return ids[order], worst[order]


def valid_outages(case: OPFCase) -> np.ndarray:
    """All line outages that do not split the grid."""
    import collections

    import networkx as nx

    edges = [(min(a, c), max(a, c)) for a, c in zip(case.from_bus, case.to_bus)]
    mult = collections.Counter(edges)
    bridges = {(min(u, v), max(u, v)) for u, v in nx.bridges(nx.Graph(edges))}
    return np.array([k for k, e in enumerate(edges) if not (mult[e] == 1 and e in bridges)])


# --------------------------------------------------------------------------- #
# Notebook 3, section 8: the linear system inside a barrier (interior-point) step.
# --------------------------------------------------------------------------- #
def normal_equations(lp: LP, seed: int = 0, shift: float = 1e-3):
    """Build M = A D A^T + shift*I, the matrix a barrier method factorizes in every step.

    D is a positive diagonal that changes every iteration. Here we use random numbers as a stand-in.
    The small shift keeps M positive definite (real solvers regularize in a similar way).
    """
    import scipy.sparse as sp

    A = lp.A.tocsr()
    D = np.random.default_rng(seed).uniform(0.1, 10.0, A.shape[1])
    M = (A @ sp.diags(D) @ A.T).tocsr()
    return ((M + M.T) / 2 + shift * sp.eye(A.shape[0])).tocsr()


def time_normal_equations(M) -> dict:
    """Factorize M on the CPU (SciPy SuperLU) and on the GPU (cuDSS, Cholesky-type, symmetric)."""
    import time

    import cupy as cp
    import cupyx.scipy.sparse as csp
    import scipy.sparse as sp
    import scipy.sparse.linalg as spla
    from nvmath.sparse.advanced import (
        DirectSolver,
        DirectSolverMatrixType,
        DirectSolverMatrixViewType,
        DirectSolverOptions,
    )

    m = M.shape[0]
    b = np.ones(m)
    t0 = time.perf_counter()
    lu = spla.splu(M.tocsc(), permc_spec="MMD_AT_PLUS_A")
    cpu_factor = time.perf_counter() - t0
    t0 = time.perf_counter()
    lu.solve(b)
    cpu_solve = time.perf_counter() - t0
    opts = DirectSolverOptions(
        sparse_system_type=DirectSolverMatrixType.SPD, sparse_system_view=DirectSolverMatrixViewType.UPPER
    )
    s = DirectSolver(csp.csr_matrix(sp.triu(M).tocsr()), cp.asarray(b), options=opts)
    t0 = time.perf_counter()
    s.plan()
    cp.cuda.Device().synchronize()
    analysis = time.perf_counter() - t0
    s.factorize()
    cp.cuda.Device().synchronize()  # warm-up
    t0 = time.perf_counter()
    s.factorize()
    cp.cuda.Device().synchronize()
    gpu_factor = time.perf_counter() - t0
    s.solve()
    t0 = time.perf_counter()
    x = s.solve()
    cp.cuda.Device().synchronize()
    gpu_solve = time.perf_counter() - t0
    resid = float(np.abs(M @ cp.asnumpy(x) - b).max())
    s.free()
    return dict(
        n=m,
        nnz=int(M.nnz),
        factor_nnz=int(lu.L.nnz + lu.U.nnz),
        cpu_factor=cpu_factor,
        cpu_solve=cpu_solve,
        gpu_analysis=analysis,
        gpu_factor=gpu_factor,
        gpu_solve=gpu_solve,
        residual=resid,
    )
