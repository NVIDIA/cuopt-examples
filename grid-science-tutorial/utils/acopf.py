# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Pandapower data and independent AC-OPF solution checks for Notebook 4."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp

UNLIMITED_MVA = 9000.0  # pandapower uses 9,900 MVA as "no limit"; we treat anything above 9,000 as no limit


@dataclass
class ACCase:
    name: str
    base: float
    arrays: dict  # everything the Julia model needs
    ppc: dict  # raw MATPOWER-style tables, for the independent check
    notes: dict = field(default_factory=dict)

    @property
    def nbus(self):
        return len(self.arrays["pd"])

    @property
    def ngen(self):
        return len(self.arrays["gbus"])

    @property
    def nbranch(self):
        return len(self.arrays["fbus"])


def load_ac_case(name: str, costs: str = "original", seed: int = 0, rating_margin: float = 1.5) -> ACCase:
    """Load a grid from pandapower as MATPOWER-style tables and turn it into model arrays.

    costs: "original" = the case's own quadratic costs; "linear" = only its linear term;
           "synthetic" = random linear costs 10..60 per MWh, as in Notebook 3.
           The PEGASE cases ship one identical cost.
    """
    import pandapower.networks as pn
    from pandapower.converter.matpower import to_mpc

    net = getattr(pn, name)()
    mpc = to_mpc(net, filename=None, init="flat")
    mpc = mpc.get("mpc", mpc)
    base = float(mpc["baseMVA"])
    bus, gen, br, gc = (np.asarray(mpc[k], dtype=float) for k in ("bus", "gen", "branch", "gencost"))
    bus_ids = bus[:, 0].astype(int)
    pos = {b: i for i, b in enumerate(bus_ids)}
    ref = [pos[b] for b in bus_ids[bus[:, 1] == 3]]

    live_g = gen[:, 7] > 0
    gen = gen[live_g]
    gc = gc[live_g]
    if gc.shape[1] < 7:
        gc = np.hstack([gc, np.zeros((len(gc), 7 - gc.shape[1]))])
    live_b = br[:, 10] > 0
    br = br[live_b]

    ng = len(gen)
    # costs: MATPOWER polynomial rows [2, startup, shutdown, n, c2, c1, c0]
    ncoef = gc[:, 3].astype(int)
    c2 = np.where(ncoef == 3, gc[:, 4], 0.0)
    c1 = np.where(ncoef == 3, gc[:, 5], np.where(ncoef == 2, gc[:, 4], 0.0))
    c0 = np.where(ncoef == 3, gc[:, 6], np.where(ncoef == 2, gc[:, 5], 0.0))
    note = "the case's own costs"
    if costs == "linear":
        c2[:] = 0.0
        c0[:] = 0.0
        note = "the linear part of the case's costs"
    elif costs == "synthetic":
        c1 = np.random.default_rng(seed).uniform(10.0, 60.0, ng)
        c2[:] = 0.0
        c0[:] = 0.0
        note = f"synthetic linear costs, 10 to 60 per MWh (seed {seed})"

    # The coefficient numbering follows Sungho Shin’s ExaModels OPF example.
    # branch coefficients: two-port model with tap ratio and phase shift
    r, x, bc = br[:, 2], br[:, 3], br[:, 4]
    tap = np.where(br[:, 8] == 0, 1.0, br[:, 8]) * np.exp(1j * np.deg2rad(br[:, 9]))
    y = 1.0 / (r + 1j * x)
    g, b = y.real, y.imag
    tr, ti = tap.real, tap.imag
    ttm = tr**2 + ti**2
    k = dict(
        k1=(-g * tr - b * ti) / ttm,
        k2=(-b * tr + g * ti) / ttm,
        k3=(-g * tr + b * ti) / ttm,
        k4=(-b * tr - g * ti) / ttm,
        k5=g / ttm,
        k6=(b + bc / 2) / ttm,
        k7=g,
        k8=b + bc / 2,
    )
    # Line ratings. Some PEGASE ratings are placeholders (100 MVA on lines that carry 300 MVA in the base case),
    # so we raise every rating to at least `rating_margin` times the loading of the base-case power flow.
    rating = br[:, 5].copy()
    if rating_margin:
        rating = np.maximum(rating, rating_margin * _base_case_loading(net, br, pos, base))
    rate = np.where(rating >= UNLIMITED_MVA, np.inf, rating / base)

    pmin, pmax = gen[:, 9] / base, gen[:, 8] / base
    arrays = dict(
        base=base,
        pd=bus[:, 2] / base,
        qd=bus[:, 3] / base,
        gs=bus[:, 4] / base,
        bs=bus[:, 5] / base,
        vmin=bus[:, 12],
        vmax=bus[:, 11],
        ref=np.array(ref) + 1,
        gbus=np.array([pos[int(v)] for v in gen[:, 0]]) + 1,
        pmin=pmin,
        pmax=pmax,
        qmin=gen[:, 4] / base,
        qmax=gen[:, 3] / base,
        c0=c0,
        c1=c1,
        c2=c2,
        fbus=np.array([pos[int(v)] for v in br[:, 0]]) + 1,
        tbus=np.array([pos[int(v)] for v in br[:, 1]]) + 1,
        rate=rate,
        **k,
    )
    ppc = dict(bus=bus, gen=gen, branch=br, base=base, bus_pos=pos)
    return ACCase(name, base, arrays, ppc, notes={"costs": note})


def _base_case_loading(net, br, pos, base):
    """Apparent power (MVA) on each live branch in pandapower's ordinary power flow."""
    import pandapower as pp

    pp.runpp(net, init="flat", calculate_voltage_angles=True)
    P = net._ppc
    V = P["bus"][:, 7] * np.exp(1j * np.deg2rad(P["bus"][:, 8]))
    f = np.array([pos[int(v)] for v in br[:, 0]])
    t = np.array([pos[int(v)] for v in br[:, 1]])
    ys = 1 / (br[:, 2] + 1j * br[:, 3])
    tap = np.where(br[:, 8] == 0, 1.0, br[:, 8]) * np.exp(1j * np.deg2rad(br[:, 9]))
    ytt = ys + 1j * br[:, 4] / 2
    If = ytt / (tap * np.conj(tap)) * V[f] - ys / np.conj(tap) * V[t]
    It = -ys / tap * V[f] + ytt * V[t]
    return np.maximum(np.abs(V[f] * np.conj(If)), np.abs(V[t] * np.conj(It))) * base


def ybus(case: ACCase) -> sp.csr_matrix:
    """The admittance matrix, built from the raw tables (independent of the Julia model)."""
    bus, br, base, pos = case.ppc["bus"], case.ppc["branch"], case.ppc["base"], case.ppc["bus_pos"]
    n = len(bus)
    f = np.array([pos[int(v)] for v in br[:, 0]])
    t = np.array([pos[int(v)] for v in br[:, 1]])
    ys = 1 / (br[:, 2] + 1j * br[:, 3])
    bc = br[:, 4]
    tap = np.where(br[:, 8] == 0, 1.0, br[:, 8]) * np.exp(1j * np.deg2rad(br[:, 9]))
    ytt = ys + 1j * bc / 2
    yff = ytt / (tap * np.conj(tap))
    yft = -ys / np.conj(tap)
    ytf = -ys / tap
    L = len(br)
    idx = np.arange(L)
    Cf = sp.csr_matrix((np.ones(L), (idx, f)), shape=(L, n))
    Ct = sp.csr_matrix((np.ones(L), (idx, t)), shape=(L, n))
    Yf = sp.diags(yff) @ Cf + sp.diags(yft) @ Ct
    Yt = sp.diags(ytf) @ Cf + sp.diags(ytt) @ Ct
    Ysh = (bus[:, 4] + 1j * bus[:, 5]) / base
    return (Cf.T @ Yf + Ct.T @ Yt + sp.diags(Ysh)).tocsr()


def check(case: ACCase, sol: dict) -> dict:
    """Independent check of a solution: power balance with our own admittance matrix, and the limits."""
    a = case.arrays
    V = sol["vm"] * np.exp(1j * sol["va"])
    S = V * np.conj(ybus(case) @ V)
    Sg = np.zeros(case.nbus, dtype=complex)
    np.add.at(Sg, a["gbus"] - 1, sol["pg"] + 1j * sol["qg"])
    mis = Sg - (a["pd"] + 1j * a["qd"]) - S
    viol_v = max(np.max(sol["vm"] - a["vmax"]), np.max(a["vmin"] - sol["vm"]), 0.0)
    viol_p = max(np.max(sol["pg"] - a["pmax"]), np.max(a["pmin"] - sol["pg"]), 0.0)
    viol_q = max(np.max(sol["qg"] - a["qmax"]), np.max(a["qmin"] - sol["qg"]), 0.0)
    # line loading from the voltages (independent of the model's flow variables)
    br, pos = case.ppc["branch"], case.ppc["bus_pos"]
    # flows at the from end, to end
    f = np.array([pos[int(v)] for v in br[:, 0]])
    t = np.array([pos[int(v)] for v in br[:, 1]])
    ys = 1 / (br[:, 2] + 1j * br[:, 3])
    bc = br[:, 4]
    tap = np.where(br[:, 8] == 0, 1.0, br[:, 8]) * np.exp(1j * np.deg2rad(br[:, 9]))
    ytt = ys + 1j * bc / 2
    If = ytt / (tap * np.conj(tap)) * V[f] - ys / np.conj(tap) * V[t]
    It = -ys / tap * V[f] + ytt * V[t]
    Sf, St = V[f] * np.conj(If), V[t] * np.conj(It)
    rate = a["rate"]
    over = np.maximum(np.abs(Sf), np.abs(St)) - rate
    return dict(
        balance_mw=float(np.abs(mis).max() * case.base),
        bound_violation=float(max(viol_v, viol_p, viol_q)),
        line_overload_mva=float(max(0.0, np.nanmax(np.where(np.isfinite(rate), over, -1)) * case.base)),
        losses_mw=float(np.real(S.sum()) * case.base),
        cost=float(np.sum(a["c2"] * (case.base * sol["pg"]) ** 2 + a["c1"] * case.base * sol["pg"] + a["c0"])),
    )
