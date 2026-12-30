# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Small helpers that make sparse direct solvers visible (Notebook 2, section 5).

Nothing here is needed to *use* a solver. These functions exist so we can look inside one:
the factors L and U, the extra non-zeros ("fill-in") they create, and how much of the
elimination work can happen at the same time.
"""

from __future__ import annotations

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

from . import powerflow as pf


def jacobian_matrix(case) -> sp.csr_matrix:
    """The Newton-Raphson Jacobian of a case, evaluated at its solved voltages."""
    pat = case.pattern
    pat.J_gather_dev = pat.J_gather
    V = case.V_ref[None]
    Yv = case.Ybus.data[None]
    prod = Yv * V[:, pat.cols]
    current = (pat.R.T @ prod.T).T
    data = pf._jacobian_data(np, pat, Yv, V, current, prod)
    return sp.csr_matrix((data[0], pat.J_indices, pat.J_indptr), shape=(pat.dim, pat.dim))


def lu_small():
    """A 5-bus ring: small enough to read every number, with one fill-in to point at."""
    A = np.array(
        [[4, -1, 0, 0, -1], [-1, 4, -1, 0, 0], [0, -1, 4, -1, 0], [0, 0, -1, 4, -1], [-1, 0, 0, -1, 4]], dtype=float
    )
    n = len(A)
    L, U = np.eye(n), A.copy()
    for k in range(n - 1):  # plain Gaussian elimination, no row swaps
        for i in range(k + 1, n):
            L[i, k] = U[i, k] / U[k, k]
            U[i, :] -= L[i, k] * U[k, :]
    b = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    y = np.linalg.solve(L, b)  # forward substitution
    x = np.linalg.solve(U, y)  # backward substitution
    assert np.allclose(A @ x, b)
    return A, L, np.triu(U), b, y, x


def eliminate(adj: dict, order: list):
    """Eliminate buses one by one. Returns the list of NEW links created (the fill-in)."""
    adj = {k: set(v) for k, v in adj.items()}
    fill = []
    for v in order:
        nbrs = sorted(adj[v])
        for i, a in enumerate(nbrs):
            for b in nbrs[i + 1 :]:
                if b not in adj[a]:
                    adj[a].add(b)
                    adj[b].add(a)
                    fill.append((a, b))
        for a in nbrs:
            adj[a].discard(v)
        del adj[v]
    return fill


def factor(J: sp.spmatrix, ordering: str):
    """LU-factorize with SciPy's SuperLU. Returns (L+U pattern, fill-in mask, nnz of factors).

    ordering: "natural" (as the buses happen to be numbered) or "smart" (a fill-reducing order).
    """
    J = sp.csc_matrix(J)
    n = J.shape[0]
    if ordering == "natural":
        lu = spla.splu(J, permc_spec="NATURAL", diag_pivot_thresh=0.0)
    else:
        lu = spla.splu(J, permc_spec="MMD_AT_PLUS_A")
    factors = (sp.tril(lu.L, -1) + lu.U).tocsr()
    Pr = sp.csc_matrix((np.ones(n), (lu.perm_r, np.arange(n))))
    Pc = sp.csc_matrix((np.ones(n), (np.arange(n), lu.perm_c)))
    permuted = (Pr @ J @ Pc).tocsr()
    pattern_A = sp.csr_matrix((np.ones(permuted.nnz), permuted.indices, permuted.indptr), shape=(n, n))
    pattern_F = sp.csr_matrix((np.ones(factors.nnz), factors.indices, factors.indptr), shape=(n, n))
    fill = (pattern_F - pattern_A.multiply(pattern_F)).tocsr()
    fill.eliminate_zeros()
    return pattern_A, fill, factors.nnz + n, lu


def elimination_waves(J: sp.spmatrix, perm_c) -> np.ndarray:
    """How many eliminations can run at the same time, wave after wave.

    Uses the "elimination tree": a bus can be eliminated once all buses below it in the tree are done.
    Buses at the same height are independent, so they can run in parallel.
    """
    S = (abs(sp.csc_matrix(J)) + abs(sp.csc_matrix(J)).T).tocsc()
    S = S[perm_c][:, perm_c].tocsc()
    n = S.shape[0]
    parent = -np.ones(n, dtype=int)
    ancestor = -np.ones(n, dtype=int)
    for j in range(n):
        for i in S.indices[S.indptr[j] : S.indptr[j + 1]]:
            while i != -1 and i < j:
                nxt = ancestor[i]
                ancestor[i] = j
                if nxt == -1:
                    parent[i] = j
                i = nxt
    height = np.zeros(n, dtype=int)
    for i in range(n):
        if parent[i] != -1:
            height[parent[i]] = max(height[parent[i]], height[i] + 1)
    return np.bincount(height)
