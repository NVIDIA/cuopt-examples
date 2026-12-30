# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Teaching figures and the shared color palette.

Green identifies GPU execution and blue identifies CPU execution. Markers, line styles,
and hatches distinguish methods on the same hardware. Grays, purple, and amber encode
other quantities and categories. Red highlights warnings, failed checks, and outages.
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
from cycler import cycler
from matplotlib.colors import LinearSegmentedColormap, to_rgb
from matplotlib.patches import FancyBboxPatch, Rectangle

# --- palette ---------------------------------------------------------------- #
GPU = "#76B900"
CPU = "#1F6FD1"
INK = "#1E1E1E"
GRAY = "#5E5E5E"
GRAY_MID = "#9A9A9A"
GRAY_LIGHT = "#D4D4D4"
AMBER = "#AE762C"
AMBER_LIGHT = "#F1DFC1"
PURPLE = "#77528A"
PURPLE_LIGHT = "#E8DEED"
ALERT = "#C62828"

CATEGORICAL = [PURPLE, AMBER, GRAY, GRAY_MID]

DIVERGING = LinearSegmentedColormap.from_list("voltage_deviation", [PURPLE, "#F5F2EE", AMBER])
SEQUENTIAL = LinearSegmentedColormap.from_list("scalar_values", [PURPLE_LIGHT, PURPLE, "#392645"])


def text_on(color: str) -> str:
    """Pick dark or white text, whichever reads better on this fill colour."""
    r, g, b = to_rgb(color)
    luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return INK if luminance > 0.42 else "white"


def apply_theme():
    """Set Matplotlib defaults with a hardware-neutral color cycle."""
    plt.rcParams.update(
        {
            "figure.dpi": 110,
            "lines.linewidth": 2.6,
            "lines.markersize": 6.5,
            "axes.prop_cycle": cycler(color=CATEGORICAL),
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.edgecolor": GRAY,
            "axes.labelcolor": INK,
            "axes.titlecolor": INK,
            "xtick.color": GRAY,
            "ytick.color": GRAY,
            "text.color": INK,
            "legend.frameon": False,
        }
    )


# --- Notebook 0 -------------------------------------------------------------- #
def roadmap(steps):
    """A row of light cards with one title per notebook."""
    from matplotlib.patches import FancyBboxPatch as Box

    fig, ax = plt.subplots(figsize=(11, 2.8), facecolor="white")
    ax.set_xlim(-0.12, 2.1 * len(steps) + 0.1)
    ax.set_ylim(0, 2.6)
    ax.axis("off")
    for i, (num, title, sub) in enumerate(steps):
        x = i * 2.1
        ax.add_patch(Box((x, 0.3), 1.9, 1.9, boxstyle="round,pad=0.02,rounding_size=0.12", fc="white", ec=GRAY_LIGHT))
        ax.add_patch(Rectangle((x + 0.12, 2.0), 1.66, 0.06, fc=PURPLE, ec="none"))
        ax.text(x + 0.95, 1.78, f"Notebook {num}", ha="center", color=GRAY, fontsize=8.5)
        ax.text(x + 0.95, 1.4, title, ha="center", color=PURPLE, fontsize=9.5, weight="bold")
        ax.text(x + 0.95, 0.85, sub, ha="center", va="center", color=INK, fontsize=7.5, linespacing=1.4)
        if i < len(steps) - 1:
            ax.annotate(
                "", xy=(x + 2.08, 1.25), xytext=(x + 1.92, 1.25), arrowprops=dict(arrowstyle="->", color=GRAY, lw=1.5)
            )
    ax.set_title("Tutorial sequence", fontsize=11, loc="left")
    return fig


# --- Notebook 1: GPU primer -------------------------------------------------- #
def cpu_vs_gpu():
    """Schematic comparison of CPU cores and GPU execution units."""
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 3.6), gridspec_kw={"width_ratios": [1, 1.6]})

    a.set_xlim(0, 4)
    a.set_ylim(0, 4)
    a.axis("off")
    for x, y in [(0.3, 2.1), (2.1, 2.1), (0.3, 0.3), (2.1, 0.3)]:
        a.add_patch(FancyBboxPatch((x, y), 1.6, 1.6, boxstyle="round,pad=0.03,rounding_size=0.15", fc=CPU, ec="none"))
        a.text(x + 0.8, y + 0.8, "Core", ha="center", va="center", color="white", fontsize=10, weight="bold")
    a.set_title("CPU cores (schematic)", fontsize=11, loc="left")

    b.set_xlim(0, 24)
    b.set_ylim(0, 12)
    b.axis("off")
    for i in range(24):
        for j in range(12):
            b.add_patch(Rectangle((i + 0.1, j + 0.1), 0.8, 0.8, fc=GPU, ec="none"))
    b.set_title("GPU execution units (schematic)", fontsize=11, loc="left")
    fig.tight_layout()
    return fig


def thread_hierarchy(blocks: int = 4, threads: int = 8):
    """Block-local and grid-wide indices in a one-dimensional CUDA launch."""
    fig, ax = plt.subplots(figsize=(11, 3.4))
    ax.set_xlim(-0.2, blocks * (threads + 1.2) + 0.2)
    ax.set_ylim(-1.6, 3.4)
    ax.axis("off")
    for b in range(blocks):
        x0 = b * (threads + 1.2)
        ax.add_patch(
            FancyBboxPatch(
                (x0 - 0.1, 0.5),
                threads + 0.2,
                2.0,
                boxstyle="round,pad=0.02,rounding_size=0.2",
                fc=GRAY_LIGHT,
                ec="none",
            )
        )
        ax.text(x0 + threads / 2, 2.8, f"Block {b}", ha="center", fontsize=11, weight="bold", color=INK)
        for t in range(threads):
            ax.add_patch(Rectangle((x0 + t + 0.08, 1.0), 0.84, 0.84, fc=GPU, ec="none"))
            ax.text(x0 + t + 0.5, 1.42, str(t), ha="center", va="center", color=INK, fontsize=9, weight="bold")
            ax.text(x0 + t + 0.5, 0.15, str(b * threads + t), ha="center", va="center", fontsize=8, color=GRAY)
    ax.text(
        blocks * (threads + 1.2) / 2 - 0.6,
        -0.7,
        "Inside each square: thread index within the block.   " "Below each square: linear index within the grid.",
        ha="center",
        fontsize=9,
        color=GRAY,
    )
    ax.text(
        blocks * (threads + 1.2) / 2 - 0.6,
        -1.3,
        "The grid contains all blocks in the kernel launch.",
        ha="center",
        fontsize=9,
        color=GRAY,
        style="italic",
    )
    return fig


def memory_levels():
    """Scope and relative capacity of three GPU storage levels."""
    fig, ax = plt.subplots(figsize=(11, 3.4))
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 3.4)
    ax.axis("off")

    ax.add_patch(FancyBboxPatch((0.2, 0.5), 4.6, 2.4, boxstyle="round,pad=0.03,rounding_size=0.2", fc=GPU, ec="none"))
    ax.text(2.5, 2.2, "Global memory", ha="center", color=INK, fontsize=13, weight="bold")
    ax.text(2.5, 1.7, "Device-wide", ha="center", color=INK, fontsize=10)
    ax.text(2.5, 1.0, "High capacity\nHigher access latency", ha="center", va="center", color=INK, fontsize=9)

    ax.add_patch(FancyBboxPatch((5.6, 0.9), 2.4, 1.6, boxstyle="round,pad=0.03,rounding_size=0.2", fc=GPU, ec="none"))
    ax.text(6.8, 2.0, "Shared memory", ha="center", color=INK, fontsize=13, weight="bold")
    ax.text(6.8, 1.6, "Block scope", ha="center", color=INK, fontsize=10)
    ax.text(6.8, 1.15, "On-chip storage", ha="center", va="center", color=INK, fontsize=8.5)

    ax.add_patch(FancyBboxPatch((8.8, 1.2), 1.9, 1.0, boxstyle="round,pad=0.03,rounding_size=0.2", fc=GPU, ec="none"))
    ax.text(9.75, 1.85, "Registers", ha="center", color=INK, fontsize=12, weight="bold")
    ax.text(9.75, 1.5, "Thread scope", ha="center", color=INK, fontsize=9)

    for x0, x1 in [(4.85, 5.55), (8.05, 8.75)]:
        ax.annotate("", xy=(x1, 1.7), xytext=(x0, 1.7), arrowprops=dict(arrowstyle="<->", color=INK, lw=1.5))
    ax.text(5.5, 0.15, "On-chip data reuse can reduce global memory traffic.", ha="center", fontsize=9, color=INK)
    return fig


def tiles(n: int = 64, tile: int = 16):
    """A one-dimensional array partitioned into one tile per block."""
    fig, ax = plt.subplots(figsize=(11, 1.9))
    ax.set_xlim(-0.5, n + 0.5)
    ax.set_ylim(-0.2, 2.6)
    ax.axis("off")
    for i in range(n):
        ax.add_patch(Rectangle((i + 0.05, 0.8), 0.9, 0.9, fc=GPU, ec="none"))
    for boundary in range(tile, n, tile):
        ax.vlines(boundary, 0.65, 1.85, color=INK, linewidth=1.3)
    for t in range(n // tile):
        ax.text(t * tile + tile / 2, 2.0, f"tile {t}", ha="center", fontsize=10, weight="bold", color=INK)
        ax.text(t * tile + tile / 2, 0.35, f"handled by block {t}", ha="center", fontsize=9, color=GRAY)
    return fig


def sparsity_picture(matrix, title: str):
    """Show where a sparse matrix has non-zero entries."""
    fig, ax = plt.subplots(figsize=(4.6, 4.6))
    ax.spy(matrix, markersize=2.5, color=INK)
    ax.set_title(title, fontsize=10, loc="left")
    ax.set_xlabel("column (bus)")
    ax.set_ylabel("row (bus)")
    return fig


# --- Notebook 2: power flow pictures ----------------------------------------- #
_LAYOUT_CACHE: dict = {}


def _graph(case):
    import networkx as nx

    br = case.branch
    G = nx.MultiGraph()
    G.add_nodes_from(range(case.n))
    for k in range(len(br)):
        G.add_edge(int(br[k, 0].real), int(br[k, 1].real), key=k)
    return G


def draw_grid(
    case,
    node_values=None,
    label="",
    cmap=None,
    vmin=None,
    vmax=None,
    highlight_branch=None,
    ax=None,
    title=None,
    node_size=45,
):
    """Draw a small grid. Colours show bus type, or a number (e.g. voltage) per bus."""
    import networkx as nx

    cmap = DIVERGING if cmap is None else cmap
    G = _graph(case)
    if case.name not in _LAYOUT_CACHE:
        _LAYOUT_CACHE[case.name] = nx.kamada_kawai_layout(nx.Graph(G))
    pos = _LAYOUT_CACHE[case.name]
    if ax is None:
        _, ax = plt.subplots(figsize=(6.4, 5.4))
    ax.axis("off")
    nx.draw_networkx_edges(nx.Graph(G), pos, ax=ax, edge_color=GRAY_LIGHT, width=0.9)
    if highlight_branch is not None:
        u, v = int(case.branch[highlight_branch, 0].real), int(case.branch[highlight_branch, 1].real)
        nx.draw_networkx_edges(nx.Graph(G), pos, edgelist=[(u, v)], ax=ax, edge_color=ALERT, width=3.0, style="dashed")
    nodes = np.arange(case.n)
    if node_values is None:
        colors = np.full(case.n, GRAY, dtype=object)
        colors[case.pv] = PURPLE
        colors[case.ref] = AMBER
        nx.draw_networkx_nodes(
            nx.Graph(G), pos, nodelist=nodes, node_color=list(colors), node_size=node_size, ax=ax, linewidths=0
        )
        from matplotlib.lines import Line2D

        ax.legend(
            handles=[
                Line2D([], [], marker="o", ls="", color=GRAY, label="load bus"),
                Line2D([], [], marker="o", ls="", color=PURPLE, label="generator bus"),
                Line2D([], [], marker="o", ls="", color=AMBER, label="slack bus"),
            ],
            frameon=False,
            loc="lower left",
            fontsize=8,
        )
    else:
        sc = nx.draw_networkx_nodes(
            nx.Graph(G),
            pos,
            nodelist=nodes,
            node_color=node_values,
            cmap=cmap,
            vmin=vmin,
            vmax=vmax,
            node_size=node_size,
            ax=ax,
            linewidths=0,
        )
        cb = plt.colorbar(sc, ax=ax, fraction=0.04, pad=0.01)
        cb.set_label(label)
        cb.outline.set_visible(False)
    if title:
        ax.set_title(title, loc="left", fontsize=11)
    return ax


def newton_in_one_dimension():
    """Newton–Raphson iterates and absolute error for f(x) = x² − 2."""

    def f(x):
        return x**2 - 2

    def df(x):
        return 2 * x

    xs = [3.0]
    for _ in range(5):
        xs.append(xs[-1] - f(xs[-1]) / df(xs[-1]))
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 3.8), gridspec_kw={"width_ratios": [1.3, 1]})
    grid = np.linspace(0.8, 3.3, 200)
    a.plot(grid, f(grid), color=INK, lw=2)
    a.axhline(0, color=GRAY_MID, lw=1)
    for i in range(4):
        x0, x1 = xs[i], xs[i + 1]
        a.plot([x0, x0], [0, f(x0)], color=GRAY_MID, ls=":", lw=1)
        a.plot([x0, x1], [f(x0), 0], color=CATEGORICAL[i], lw=2.8, label=f"iteration {i + 1}: x = {x0:.4f}")
        a.plot([x0], [f(x0)], "o", color=CATEGORICAL[i], markeredgecolor=INK, markeredgewidth=0.8)
    a.set_xlabel("x")
    a.set_ylabel("residual f(x) = x² − 2")
    a.set_title("Newton–Raphson tangent updates", loc="left", fontsize=11)
    a.legend(fontsize=8, loc="upper left")
    err = [abs(x - np.sqrt(2)) for x in xs]
    b.semilogy(range(len(err)), err, "o-", color=PURPLE, lw=2.8, markeredgecolor=INK)
    b.set_xlabel("step")
    b.set_ylabel("absolute error |x − √2|")
    b.set_title("Convergence to the positive root", loc="left", fontsize=11)
    fig.tight_layout()
    return fig


def jacobian_blocks(case):
    """The Jacobian's sparsity, with its four blocks labelled."""
    pat = case.pattern
    import scipy.sparse as sp

    J = sp.csr_matrix((np.ones(pat.J_nnz), pat.J_indices, pat.J_indptr), shape=(pat.dim, pat.dim))
    fig, ax = plt.subplots(figsize=(5.4, 5.4))
    ax.spy(J, markersize=2.2, color=INK)
    npvpq = len(pat.pvpq)
    ax.axhline(npvpq - 0.5, color=PURPLE, lw=1.6)
    ax.axvline(npvpq - 0.5, color=PURPLE, lw=1.6)
    ax.xaxis.set_ticks_position("bottom")
    ax.set_title(
        f"The Jacobian: {pat.dim} x {pat.dim}, {pat.J_nnz:,} non-zeros " f"({pat.J_nnz / pat.dim**2:.1%})",
        loc="left",
        fontsize=10,
    )
    ax.set_xlabel("state: phase angles (left)  |  voltage magnitudes (right)")
    ax.set_ylabel("mismatch: active power (top)  |  reactive power (bottom)")
    return fig


def time_breakdown(timings: dict, title: str):
    """Share of CPU power-flow time spent in each step of Newton-Raphson."""
    hatches = {"mismatch": "//", "jacobian": "xx", "linear solve": "", "update": ".."}
    keys = [k for k in hatches if k in timings]
    vals = np.array([timings[k] for k in keys])
    share = vals / vals.sum()
    fig, ax = plt.subplots(figsize=(9, 2.6))
    left = 0
    for k, sh in zip(keys, share):
        ax.barh([0], [sh], left=left, color=CPU, edgecolor=INK, hatch=hatches[k], height=0.5, label=f"{k}  {sh:.0%}")
        if sh > 0.12:
            ax.text(
                left + sh / 2,
                0,
                f"{k}\n{sh:.0%}",
                ha="center",
                va="center",
                color=text_on(CPU),
                bbox=dict(boxstyle="round,pad=0.18", facecolor=CPU, edgecolor="none"),
                fontsize=10,
                weight="bold",
            )
        left += sh
    ax.set_xlim(0, 1)
    ax.set_ylim(-0.5, 0.5)
    ax.axis("off")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=len(keys), fontsize=9)
    ax.set_title(title, loc="left", fontsize=11)
    return fig


# --- Notebook 2, section 5: inside a sparse solver ---------------------------- #
ANALYSIS_C, FACTOR_C, SOLVE_C = PURPLE, GRAY, AMBER


def _cell_grid(ax, M, x0, y0, fill, edge_fill=None, fmt="{:.2f}", cell=1.0, fontsize=8.5, show_zero=False):
    """Draw a small matrix as a grid of cells with its numbers."""
    n, m = M.shape
    for i in range(n):
        for j in range(m):
            v = M[i, j]
            x, y = x0 + j * cell, y0 - (i + 1) * cell
            nz = abs(v) > 1e-12
            ax.add_patch(
                Rectangle(
                    (x, y),
                    cell,
                    cell,
                    fc=fill[i][j] if nz else "white",
                    ec=edge_fill[i][j] if (edge_fill and edge_fill[i][j]) else GRAY_LIGHT,
                    lw=2.4 if (edge_fill and edge_fill[i][j]) else 0.8,
                )
            )
            if nz or show_zero:
                ax.text(
                    x + cell / 2, y + cell / 2, fmt.format(v), ha="center", va="center", fontsize=fontsize, color=INK
                )


def lu_example():
    """LU factorization and triangular solves for the five-bus ring."""
    from .sparse_demo import lu_small

    A, L, U, b, y, x = lu_small()
    n = len(A)
    fig, ax = plt.subplots(figsize=(11.5, 6.6))
    ax.set_xlim(-0.3, 22.2)
    ax.set_ylim(-10.2, 7.2)
    ax.axis("off")

    zeroA = np.abs(A) < 1e-12

    def fillin_edges(M):
        return [
            [AMBER if (zeroA[i, j] and abs(M[i, j]) > 1e-12 and i != j) else None for j in range(n)] for i in range(n)
        ]

    def grid_colors(color):
        return [[color] * n for _ in range(n)]

    top = 5.8
    ax.text(0.0, top + 0.9, "NUMERICAL FACTORIZATION", fontsize=11, weight="bold", color=INK)
    _cell_grid(ax, A, 0, top, grid_colors(GRAY_LIGHT), fmt="{:.0f}", fontsize=9)
    ax.text(2.5, top + 0.3, "A", ha="center", fontsize=12, weight="bold")
    ax.text(5.6, top - 2.5, "=", fontsize=22, ha="center", va="center")
    _cell_grid(ax, L, 6.6, top, grid_colors(PURPLE_LIGHT), edge_fill=fillin_edges(L))
    ax.text(9.1, top + 0.3, "L (lower triangular)", ha="center", fontsize=11, weight="bold")
    ax.text(12.4, top - 2.5, "×", fontsize=22, ha="center", va="center")
    _cell_grid(ax, U, 13.4, top, grid_colors("#E4E4E4"), edge_fill=fillin_edges(U))
    ax.text(15.9, top + 0.3, "U (upper triangular)", ha="center", fontsize=11, weight="bold")
    ax.text(19.0, top - 2.5, "Amber outlines mark\nfill-in in L and U.", fontsize=9, color=AMBER, va="center")

    base = -2.2
    ax.text(0.0, base + 0.9, "TRIANGULAR SOLVES FOR RIGHT-HAND SIDE b", fontsize=11, weight="bold", color=INK)

    def column(x0, vec, label, color):
        _cell_grid(ax, vec[:, None], x0, base, [[color]] * n, fmt="{:.2f}", fontsize=9)
        ax.text(x0 + 0.5, base + 0.3, label, ha="center", fontsize=12, weight="bold")

    column(0.0, b, "b", GRAY_LIGHT)
    column(8.4, y, "y", PURPLE_LIGHT)
    column(16.8, x, "x", AMBER_LIGHT)
    for x0, x1, t1, t2 in [
        (1.3, 8.1, "1. forward: L y = b", "top to bottom, one unknown at a time"),
        (9.7, 16.5, "2. backward: U x = y", "bottom to top, one unknown at a time"),
    ]:
        ax.annotate(
            "", xy=(x1, base - 2.5), xytext=(x0, base - 2.5), arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.8)
        )
        ax.text((x0 + x1) / 2, base - 1.9, t1, ha="center", fontsize=10, weight="bold")
        ax.text((x0 + x1) / 2, base - 3.3, t2, ha="center", fontsize=9, color=GRAY)
    ax.text(18.5, base - 2.5, "solution", fontsize=10, color=INK, weight="bold", va="center")
    return fig


def elimination_graphs():
    """Eliminating a bus connects all its neighbours. Order decides how many new links appear."""
    import networkx as nx

    from .sparse_demo import eliminate

    hub, leaves = 0, [1, 2, 3, 4, 5]
    adj = {hub: set(leaves), **{leaf: {hub} for leaf in leaves}}
    ang = np.linspace(0, 2 * np.pi, len(leaves), endpoint=False) + np.pi / 2
    pos = {hub: (0, 0), **{leaf: (np.cos(a), np.sin(a)) for leaf, a in zip(leaves, ang)}}
    base_edges = [(hub, leaf) for leaf in leaves]

    order_bad, order_good = [hub] + leaves, leaves + [hub]
    fill_bad = eliminate(adj, order_bad)
    fill_good = eliminate(adj, order_good)

    fig, axes = plt.subplots(1, 3, figsize=(11.5, 4.2))
    panels = [
        ("The grid: one hub bus\nwith five neighbours", [], None),
        (f"Eliminate the hub first:\n{len(fill_bad)} new links (fill-in)", fill_bad, order_bad),
        (f"Eliminate the neighbours first:\n{len(fill_good)} new links", fill_good, order_good),
    ]
    for ax, (title, fill, order) in zip(axes, panels):
        ax.set_xlim(-1.5, 1.5)
        ax.set_ylim(-1.35, 1.35)
        ax.axis("off")
        ax.set_aspect("equal")
        G = nx.Graph()
        G.add_nodes_from(adj)
        nx.draw_networkx_edges(G, pos, edgelist=base_edges, ax=ax, edge_color=GRAY_MID, width=1.8)
        if fill:
            nx.draw_networkx_edges(G, pos, edgelist=fill, ax=ax, edge_color=AMBER, width=2.0, style="dashed")
        colors = [AMBER if n == hub else GRAY for n in adj]
        nx.draw_networkx_nodes(G, pos, ax=ax, node_color=colors, node_size=420, linewidths=0)
        if order:
            labels = {v: str(i + 1) for i, v in enumerate(order)}
            nx.draw_networkx_labels(G, pos, labels=labels, ax=ax, font_size=9, font_color="white", font_weight="bold")
        ax.set_title(title, fontsize=10.5, loc="center", pad=8)
    fig.text(
        0.5,
        0.02,
        "Numbers on the buses show the order they are eliminated in. "
        "Eliminating a bus links all of its remaining neighbours to each other.",
        ha="center",
        fontsize=9,
        color=GRAY,
    )
    fig.subplots_adjust(left=0.02, right=0.98, top=0.82, bottom=0.1, wspace=0.05)
    return fig


def fill_in_spy(J, natural, smart):
    """Where the factors of a real Jacobian are non-zero, for two elimination orders."""
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 5.2))
    for ax, (title, (patA, fill, nnz, _)) in zip(
        axes, [("Natural order (as numbered)", natural), ("Fill-reducing ordering", smart)]
    ):
        ax.spy(patA, markersize=2.4, color=INK)
        if fill.nnz:
            ax.spy(fill, markersize=2.4, color=AMBER)
        ax.set_title(f"{title}\n{nnz:,} factor nonzeros", fontsize=10.5, loc="left")
        ax.xaxis.set_ticks_position("bottom")
        ax.set_xlabel("black = was already non-zero   |   amber = fill-in", fontsize=9)
    fig.tight_layout()
    return fig


def fill_in_bars(rows):
    """rows: list of (label, nnz_matrix, nnz_natural, nnz_smart)."""
    fig, ax = plt.subplots(figsize=(9, 3.8))
    x = np.arange(len(rows))
    w = 0.26
    ax.bar(x - w, [r[1] for r in rows], w, color=GRAY_LIGHT, label="the matrix itself")
    ax.bar(x, [r[2] for r in rows], w, color=GRAY, label="factors, natural order")
    ax.bar(x + w, [r[3] for r in rows], w, color=PURPLE, label="factors, fill-reducing ordering")
    for i, r in enumerate(rows):
        ax.text(i, r[2] * 1.25, f"{r[2] / r[3]:.0f}× more", ha="center", fontsize=9, color=INK)
    ax.set_yscale("log")
    ax.set_xticks(x)
    ax.set_xticklabels([r[0] for r in rows])
    ax.set_ylim(top=max(r[2] for r in rows) * 6)
    ax.set_ylabel("number of nonzeros")
    ax.set_title("Factor storage by elimination order", loc="left", fontsize=11)
    ax.legend(fontsize=9, loc="upper left")
    return fig


def three_phases():
    """The three phases of a sparse direct solver, side by side."""
    fig, ax = plt.subplots(figsize=(11.5, 4.3))
    ax.set_xlim(0, 11.5)
    ax.set_ylim(0, 4.3)
    ax.axis("off")
    cards = [
        (
            "1  ANALYSIS",
            ANALYSIS_C,
            "Looks only at:",
            "stored sparsity pattern",
            "Does:",
            "chooses an ordering, predicts fill-in,\nand plans factorization and storage",
            "Repeat when:",
            "the stored structure changes",
        ),
        (
            "2  FACTORIZATION",
            FACTOR_C,
            "Looks at:",
            "matrix coefficients",
            "Does:",
            "computes the numerical\ntriangular factors",
            "Repeat when:",
            "coefficients change\n(e.g., at each Newton iteration)",
        ),
        (
            "3  SOLVE",
            SOLVE_C,
            "Looks at:",
            "the right-hand side b",
            "Does:",
            "applies forward and backward\nsubstitution with L and U",
            "Repeat when:",
            "the factors or right-hand side change",
        ),
    ]
    for i, (head, color, l1, t1, l2, t2, l3, t3) in enumerate(cards):
        x = 0.1 + i * 3.85
        ax.add_patch(
            FancyBboxPatch(
                (x, 0.1), 3.5, 4.0, boxstyle="round,pad=0.02,rounding_size=0.15", fc="white", ec=GRAY_LIGHT, lw=1.2
            )
        )
        ax.add_patch(
            FancyBboxPatch((x, 3.4), 3.5, 0.7, boxstyle="round,pad=0.02,rounding_size=0.15", fc=color, ec="none")
        )
        ax.text(x + 0.2, 3.75, head, fontsize=12, weight="bold", color=text_on(color), va="center")
        ax.text(x + 0.2, 3.15, l1, fontsize=8.5, color=GRAY, weight="bold")
        ax.text(x + 0.2, 2.95, t1, fontsize=9, color=INK, va="top")
        ax.text(x + 0.2, 2.2, l2, fontsize=8.5, color=GRAY, weight="bold")
        ax.text(x + 0.2, 2.0, t2, fontsize=9, color=INK, va="top")
        ax.text(x + 0.2, 1.1, l3, fontsize=8.5, color=GRAY, weight="bold")
        ax.text(x + 0.2, 0.9, t3, fontsize=9, color=INK, va="top")
        if i < 2:
            ax.annotate(
                "", xy=(x + 3.82, 2.1), xytext=(x + 3.53, 2.1), arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.8)
            )
    return fig


def phase_timeline(steps: int = 5):
    """Schematic (not to scale): analysis once, then factorize + solve at every Newton step."""
    fig, ax = plt.subplots(figsize=(11.5, 2.7))
    ax.set_xlim(0, 30.5)
    ax.set_ylim(-0.3, 3.3)
    ax.axis("off")
    x = 0.2
    ax.add_patch(Rectangle((x, 1.0), 4.6, 1.0, fc=ANALYSIS_C, ec="white"))
    ax.text(x + 2.3, 1.5, "analysis", ha="center", va="center", color=text_on(ANALYSIS_C), fontsize=9, weight="bold")
    x += 4.8
    for run, label in enumerate(["first power-flow run", "next run (new scenarios, same grid)"]):
        start = x
        for s in range(steps):
            ax.add_patch(Rectangle((x, 1.0), 1.35, 1.0, fc=FACTOR_C, ec="white"))
            ax.add_patch(Rectangle((x + 1.35, 1.0), 0.65, 1.0, fc=SOLVE_C, ec="white"))
            ax.text(x + 0.68, 1.5, "F", ha="center", va="center", fontsize=8, weight="bold", color=text_on(FACTOR_C))
            ax.text(x + 1.68, 1.5, "S", ha="center", va="center", fontsize=8, weight="bold", color=text_on(SOLVE_C))
            x += 2.0
        ax.plot([start, x - 0.05], [0.7, 0.7], color=GRAY, lw=1.5)
        ax.text((start + x) / 2, 0.35, label, ha="center", fontsize=9, color=GRAY)
        x += 0.5
    ax.text(0.2, 2.9, "Time → (schematic, not to scale)", fontsize=9, color=GRAY)
    from matplotlib.patches import Patch

    ax.legend(
        handles=[
            Patch(fc=ANALYSIS_C, label="analysis (once)"),
            Patch(fc=FACTOR_C, label="F = factorize"),
            Patch(fc=SOLVE_C, label="S = solve"),
        ],
        loc="upper right",
        ncol=3,
        fontsize=9,
        bbox_to_anchor=(1.0, 1.12),
    )
    return fig


def phase_costs(analysis_ms, factorize_ms, solve_ms, subtitle=""):
    """Measured cost of each phase, on a log axis."""
    fig, ax = plt.subplots(figsize=(9, 2.9))
    labels = ["analysis  (once)", "factorize  (each step)", "solve  (each step)"]
    vals = [analysis_ms, factorize_ms, solve_ms]
    ax.barh(range(3)[::-1], vals, color=GPU, height=0.55)
    for yy, v in zip(range(3)[::-1], vals):
        ax.text(v * 1.15, yy, f"{v:,.1f} ms", va="center", fontsize=10, color=INK)
    ax.set_yticks(range(3)[::-1])
    ax.set_yticklabels(labels)
    ax.set_xscale("log")
    ax.set_xlim(right=max(vals) * 12)
    ax.set_xlabel("time in milliseconds (log scale)")
    ax.set_title("Measured on the GPU" + (f": {subtitle}" if subtitle else ""), loc="left", fontsize=11)
    fig.tight_layout()
    return fig


def elimination_waves_plot(widths, batch: int):
    """How many eliminations can run at once, wave after wave, with and without batching."""
    fig, ax = plt.subplots(figsize=(10, 4.0))
    x = np.arange(len(widths))
    ax.bar(x, widths, width=1.0, color=GRAY, label="one grid")
    ax.step(x, widths * batch, where="mid", color=PURPLE, lw=2.2, ls="--", label=f"a batch of {batch} grids")
    ax.set_yscale("log")
    ax.set_xlabel("wave of the factorization  (wave 1 is the first, the last waves are the root of the tree)")
    ax.set_ylabel("eliminations that can run at once")
    ax.set_title("Parallel work inside one factorization (a simplified picture)", loc="left", fontsize=11)
    ax.annotate(
        f"start: {widths[0]} at once",
        xy=(0, widths[0]),
        xytext=(120, widths[0] * 0.8),
        fontsize=9,
        color=INK,
        arrowprops=dict(arrowstyle="-", color=GRAY),
    )
    tail = int(np.argmax(widths <= 1))
    ax.annotate(
        f"a long tail of {len(widths) - tail:,} waves where only 1 elimination runs at a time",
        xy=((tail + len(widths)) / 2, 1.0),
        xytext=((tail + len(widths)) / 2 - 450, 6),
        fontsize=9,
        color=INK,
        arrowprops=dict(arrowstyle="-", color=GRAY),
    )
    ax.legend(fontsize=9, loc="upper right")
    fig.tight_layout()
    return fig


# --- Notebook 3: optimal power flow ------------------------------------------ #
def dc_assumption_plot():
    """Why the DC model works: for small angle differences, sin(x) is almost exactly x."""
    deg = np.linspace(0, 40, 200)
    x = np.deg2rad(deg)
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 3.6))
    a.plot(deg, np.sin(x), color=INK, label="sin(x)  (the real AC formula)")
    a.plot(deg, x, color=PURPLE, ls="--", label="x  (the DC approximation)")
    a.set_xlabel("angle difference between two buses (degrees)")
    a.set_ylabel("value")
    a.set_title("Almost the same for small angles", loc="left", fontsize=11)
    a.legend(fontsize=9)
    err = 100 * (x - np.sin(x)) / np.sin(np.maximum(x, 1e-9))
    b.plot(deg[1:], err[1:], color=PURPLE)
    for d, (tx, ty) in {5: (3.0, 1.6), 10: (10.5, 0.2), 30: (31.0, 3.4)}.items():
        e = 100 * (np.deg2rad(d) - np.sin(np.deg2rad(d))) / np.sin(np.deg2rad(d))
        b.plot([d], [e], "o", color=INK, markersize=5)
        b.annotate(
            f"{d}°: {e:.1f}% off",
            xy=(d, e),
            xytext=(tx, ty),
            fontsize=9,
            color=INK,
            arrowprops=dict(arrowstyle="-", color=GRAY_MID),
        )
    b.set_xlabel("angle difference (degrees)")
    b.set_ylabel("error of the approximation (%)")
    b.set_title("The error stays small in normal operation", loc="left", fontsize=11)
    fig.tight_layout()
    return fig


def three_bus_pictures(panels):
    """panels: list of dict(title, case, p, flow, lmp). Draw the dispatch, flows and prices."""
    fig, axes = plt.subplots(1, len(panels), figsize=(5.8 * len(panels), 5.0))
    axes = np.atleast_1d(axes)
    pos = {0: (0.0, 0.0), 1: (4.0, 0.0), 2: (2.0, 3.2)}
    for ax, pnl in zip(axes, panels):
        case, p, flow, lmp = pnl["case"], pnl["p"], pnl["flow"], pnl["lmp"]
        ax.set_xlim(-1.5, 5.5)
        ax.set_ylim(-1.7, 4.6)
        ax.axis("off")
        ax.set_aspect("equal")
        for k in range(case.L):
            u, v = int(case.from_bus[k]), int(case.to_bus[k])
            hot = abs(abs(flow[k]) - case.rating[k]) < 1e-6
            col = ALERT if hot else GRAY
            ax.plot([pos[u][0], pos[v][0]], [pos[u][1], pos[v][1]], color=col, lw=4 if hot else 2.5, zorder=1)
            s, e = (u, v) if flow[k] >= 0 else (v, u)
            mx, my = (pos[u][0] + pos[v][0]) / 2, (pos[u][1] + pos[v][1]) / 2
            dx, dy = pos[e][0] - pos[s][0], pos[e][1] - pos[s][1]
            nrm = np.hypot(dx, dy)
            ax.annotate(
                "",
                xy=(mx + 0.28 * dx / nrm, my + 0.28 * dy / nrm),
                xytext=(mx - 0.28 * dx / nrm, my - 0.28 * dy / nrm),
                arrowprops=dict(arrowstyle="-|>", color=col, lw=2.2),
                zorder=3,
            )
            off = (-0.55 if (u, v) == (0, 2) else 0.55 if (u, v) == (1, 2) else 0.0, 0.3 if (u, v) == (0, 1) else 0.0)
            lab = f"{abs(flow[k]):.0f} MW" + (f"\n(limit {case.rating[k]:.0f})" if case.rating[k] < 1e3 else "")
            ax.text(
                mx + off[0],
                my + off[1] - (0.55 if (u, v) == (0, 1) else 0),
                lab,
                ha="center",
                va="center",
                fontsize=9.5,
                color=col,
                weight="bold" if hot else "normal",
                zorder=4,
                bbox=dict(fc="white", ec="none", pad=1.2),
            )
        for i, (x, y) in pos.items():
            ax.add_patch(plt.Circle((x, y), 0.32, fc=INK, ec="none", zorder=5))
            ax.text(x, y, str(i + 1), color="white", ha="center", va="center", fontsize=11, weight="bold", zorder=6)
            ax.text(
                x + (-0.95 if i == 0 else 0.95 if i == 1 else -1.35),
                y + 0.0,
                f"price\n${lmp[i]:.0f}/MWh",
                ha="center",
                va="center",
                fontsize=10,
                weight="bold",
                color=INK,
                bbox=dict(boxstyle="round,pad=0.25", fc=PURPLE_LIGHT, ec="none"),
                zorder=7,
            )
        for g in range(case.G):
            b = int(case.gen_bus[g])
            x, y = pos[b]
            gx, gy = x + (-0.1 if b == 0 else 0.1), y - 1.05
            ax.add_patch(
                FancyBboxPatch(
                    (gx - 0.85, gy - 0.32),
                    1.7,
                    0.64,
                    boxstyle="round,pad=0.02,rounding_size=0.1",
                    fc=AMBER_LIGHT,
                    ec="none",
                    zorder=5,
                )
            )
            ax.text(
                gx,
                gy,
                f"G{g + 1}: {p[g]:.0f} MW\n(cost ${case.cost[g]:.0f})",
                ha="center",
                va="center",
                fontsize=8.5,
                color=INK,
                zorder=6,
            )
            ax.plot([x, gx], [y - 0.32, gy + 0.32], color=GRAY, lw=1.5, zorder=2)
        ax.annotate("", xy=(2.0, 3.55), xytext=(2.0, 4.35), arrowprops=dict(arrowstyle="-|>", color=INK, lw=2))
        ax.text(2.25, 4.0, f"demand {case.demand[2]:.0f} MW", ha="left", va="center", fontsize=9.5)
        ax.set_title(pnl["title"], loc="left", fontsize=11)
    fig.tight_layout()
    return fig


def _halfplane_vertices(A, b):
    """Corners of the 2-D region {x : A x <= b}, in counter-clockwise order."""
    pts = []
    n = len(b)
    for i in range(n):
        for j in range(i + 1, n):
            M = np.array([A[i], A[j]])
            if abs(np.linalg.det(M)) < 1e-9:
                continue
            x = np.linalg.solve(M, [b[i], b[j]])
            if np.all(A @ x <= b + 1e-7):
                pts.append(x)
    pts = np.unique(np.round(np.array(pts), 7), axis=0)
    c = pts.mean(axis=0)
    return pts[np.argsort(np.arctan2(pts[:, 1] - c[1], pts[:, 0] - c[0]))]


# A two-generator toy LP:  minimise 10 x1 + 30 x2  (cost of two generators, in $/h)
_LP2 = dict(
    c=np.array([10.0, 30.0]),
    A=np.array([[-1, -1], [1, 0], [0, 1], [1, 2], [-1, 0], [0, -1]], dtype=float),
    b=np.array([-100, 70, 60, 170, -20, -10], dtype=float),
    labels=[
        "demand: x1 + x2 ≥ 100",
        "G1 max: x1 ≤ 70",
        "G2 max: x2 ≤ 60",
        "line limit: x1 + 2·x2 ≤ 170",
        "G1 min: x1 ≥ 20",
        "G2 min: x2 ≥ 10",
    ],
)


def lp_polygon(ax=None, labels=True):
    """The feasible region of the toy LP, with cost contours and the optimum."""
    c, A, b = _LP2["c"], _LP2["A"], _LP2["b"]
    V = _halfplane_vertices(A, b)
    if ax is None:
        _, ax = plt.subplots(figsize=(5.6, 5.0))
    ax.fill(V[:, 0], V[:, 1], color=PURPLE_LIGHT, alpha=0.7, zorder=1)
    ax.plot(np.append(V[:, 0], V[0, 0]), np.append(V[:, 1], V[0, 1]), color=INK, lw=2, zorder=3)
    xs = np.linspace(0, 100, 50)
    for level in np.arange(1400, 3200, 400):
        ax.plot(xs, (level - c[0] * xs) / c[1], color=GRAY_MID, ls=":", lw=1.2, zorder=2)
    best = V[np.argmin(V @ c)]
    ax.plot(*best, "*", color=PURPLE, markersize=20, markeredgecolor=INK, zorder=6)
    ax.plot(*V.T, "o", color=INK, markersize=6, zorder=5)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.set_xlabel("x1 = output of generator 1 (MW)")
    ax.set_ylabel("x2 = output of generator 2 (MW)")
    if labels:
        ax.text(
            2,
            4,
            "dotted lines: objective contours\n(lower cost toward the lower left)",
            fontsize=8.5,
            color=GRAY,
            va="bottom",
            ha="left",
        )
    return ax, V, best


def lp_in_two_variables():
    """Picture for 'what is an LP': the feasible polygon, the cost lines, and the optimal corner."""
    fig, ax = plt.subplots(figsize=(6.8, 5.4))
    ax, V, best = lp_polygon(ax)
    ax.annotate(
        f"optimal vertex\nx = ({best[0]:.0f}, {best[1]:.0f}), cost ${_LP2['c'] @ best:,.0f}",
        xy=best,
        xytext=(best[0] - 5, best[1] - 26),
        fontsize=9.5,
        color=INK,
        arrowprops=dict(arrowstyle="-", color=GRAY),
        ha="center",
    )
    ax.text(48, 74, "feasible region", fontsize=9.5, ha="center", color=INK)
    ax.set_title("Feasible set and objective contours", loc="left", fontsize=11)
    fig.tight_layout()
    return fig


def _simplex_walk(V, c):
    """In 2-D the simplex method walks from corner to corner along the edges, always downhill."""
    cur = int(np.argmax(V @ c))
    path = [cur]
    while True:
        nbrs = [(cur - 1) % len(V), (cur + 1) % len(V)]
        better = [n for n in nbrs if V[n] @ c < V[cur] @ c - 1e-9]
        if not better:
            break
        cur = min(better, key=lambda n: V[n] @ c)
        path.append(cur)
    return V[path]


def _barrier_path(c, A, b, start):
    """The central path: minimise t*c^T x - sum(log(slack)) for growing t."""
    x = np.array(start, dtype=float)
    path = [x.copy()]
    for t in np.logspace(-3, 1.2, 40):
        for _ in range(25):
            s = b - A @ x
            g = t * c + (A.T @ (1 / s))
            H = (A.T * (1 / s**2)) @ A
            dx = -np.linalg.solve(H, g)
            step = 1.0
            while np.any(b - A @ (x + step * dx) <= 0):
                step *= 0.5
            x = x + step * dx
            if np.linalg.norm(dx) < 1e-9:
                break
        path.append(x.copy())
    return np.array(path)


def _pdhg_path(c, A, b, iters=3000):
    """Primal-dual hybrid gradient (the engine of PDLP): only matrix-vector products, no factorisation."""
    nA = np.linalg.norm(A, 2)
    tau = sigma = 0.95 / nA
    x = np.array([0.0, 0.0])
    y = np.zeros(len(b))
    path = [x.copy()]
    for _ in range(iters):
        x_new = x - tau * (c + A.T @ y)
        y = np.maximum(0.0, y + sigma * (A @ (2 * x_new - x) - b))
        x = x_new
        path.append(x.copy())
    return np.array(path)


def lp_paths():
    """Three ways to find the optimal corner: simplex, barrier, PDLP."""
    c, A, b = _LP2["c"], _LP2["A"], _LP2["b"]
    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.7), sharey=True)
    titles = ["Simplex basis pivots", "Barrier iterates", "Primal-dual hybrid gradient iterates"]
    for ax, t in zip(axes, titles):
        ax, V, best = lp_polygon(ax, labels=False)
        ax.set_title(t, loc="left", fontsize=10.5)
        ax.set_xlabel("x1 (MW)")
    axes[0].set_ylabel("x2 (MW)")
    for a in axes[1:]:
        a.set_ylabel("")
    V = _halfplane_vertices(A, b)

    walk = _simplex_walk(V, c)
    ax = axes[0]
    for i in range(len(walk) - 1):
        ax.annotate("", xy=walk[i + 1], xytext=walk[i], arrowprops=dict(arrowstyle="-|>", color=INK, lw=2.4), zorder=7)
    ax.plot(*walk.T, "o", color=GRAY, markersize=9, markeredgecolor=INK, zorder=8)
    ax.text(walk[0][0] + 2, walk[0][1] + 3, "start", fontsize=9.5)
    ax.text(98, 96, f"{len(walk) - 1} pivots", fontsize=9.5, color=INK, ha="right", va="top")

    bp = _barrier_path(c, A, b, start=[55.0, 50.0])
    ax = axes[1]
    ax.plot(bp[:, 0], bp[:, 1], "-", color=AMBER, lw=2.4, zorder=7)
    ax.plot(*bp[0], "o", color=AMBER, markeredgecolor=INK, markersize=8, zorder=8)
    ax.plot(bp[::4, 0], bp[::4, 1], ".", color=INK, markersize=6, zorder=8)
    ax.annotate(
        "interior starting point", xy=bp[0], xytext=(8, 76), fontsize=9.5, arrowprops=dict(arrowstyle="-", color=GRAY)
    )
    ax.text(98, 96, "Each Newton step requires\na linear solve", fontsize=9.5, color=INK, ha="right", va="top")

    pd = _pdhg_path(c, A, b)
    ax = axes[2]
    ax.plot(pd[:300, 0], pd[:300, 1], "-", color=PURPLE, lw=1.0, alpha=0.7, zorder=7)
    ax.plot(pd[:60:3, 0], pd[:60:3, 1], ".", color=PURPLE, markersize=7, zorder=8)
    ax.plot(pd[-1, 0], pd[-1, 1], "o", color=PURPLE, markeredgecolor=INK, markersize=8, zorder=8)
    ax.text(98, 96, "First-order updates use\nmatrix-vector products", fontsize=9.5, color=INK, ha="right", va="top")
    ax.text(14, 3, "start at (0, 0)", fontsize=9.5)
    fig.tight_layout()
    return fig


def scopf_structure(lp, names=None):
    """The constraint matrix of a security-constrained OPF: shared columns, then one block per scenario."""
    G, N, L = lp.G, lp.N, lp.L
    blocks = lp.n_blocks
    fig, ax = plt.subplots(figsize=(8.4, 7.2))
    ax.spy(lp.A, markersize=1.3, color=INK, zorder=3)
    ax.axvspan(-0.5, G - 0.5, color=PURPLE_LIGHT, zorder=1)
    for j in range(blocks + 1):
        ax.axhline(j * (N + L) - 0.5, color=GRAY_MID, lw=0.8, zorder=2)
        ax.axvline(G + j * (N + L) - 0.5, color=GRAY_MID, lw=0.8, zorder=2)
    ax.xaxis.set_ticks_position("top")
    ax.xaxis.set_label_position("top")
    centers = [G / 2] + [G + j * (N + L) + (N + L) / 2 for j in range(blocks)]
    labs = ["shared\np"] + ["base case"] + [f"outage {j}" for j in range(1, blocks)]
    ax.set_xticks(centers)
    ax.set_xticklabels(labs, fontsize=8.5)
    ax.set_yticks([j * (N + L) + (N + L) / 2 for j in range(blocks)])
    ax.set_yticklabels(["base case"] + [f"outage {j}" for j in range(1, blocks)], fontsize=9)
    ax.set_xlabel("unknowns", fontsize=10)
    ax.set_ylabel("equations", fontsize=10)
    ax.set_title(
        f"A secure OPF with {blocks - 1} outages: {lp.A.shape[0]:,} equations, {lp.A.shape[1]:,} unknowns, "
        f"{lp.A.nnz:,} non-zeros\n(green strip = the generation p shared by every scenario)",
        loc="left",
        fontsize=10,
        pad=34,
    )
    return fig


def draw_opf_grid(case, values, label, congested=(), ax=None, title=None, cmap=None, vmin=None, vmax=None):
    """Draw an OPF grid with a number per bus (e.g. the electricity price) and congested lines in red."""
    import networkx as nx

    cmap = SEQUENTIAL if cmap is None else cmap
    G = nx.Graph()
    G.add_nodes_from(range(case.n))
    G.add_edges_from(zip(case.from_bus.tolist(), case.to_bus.tolist()))
    key = "opf_" + case.name
    if key not in _LAYOUT_CACHE:
        _LAYOUT_CACHE[key] = nx.kamada_kawai_layout(G)
    pos = _LAYOUT_CACHE[key]
    if ax is None:
        _, ax = plt.subplots(figsize=(7.0, 5.6))
    ax.axis("off")
    nx.draw_networkx_edges(G, pos, ax=ax, edge_color=GRAY_LIGHT, width=0.9)
    hot = [(int(case.from_bus[k]), int(case.to_bus[k])) for k in congested]
    if hot:
        nx.draw_networkx_edges(G, pos, edgelist=hot, ax=ax, edge_color=ALERT, width=3.0)
    gens = np.unique(case.gen_bus)
    sc = nx.draw_networkx_nodes(
        G,
        pos,
        nodelist=list(range(case.n)),
        node_color=values,
        cmap=cmap,
        vmin=vmin,
        vmax=vmax,
        node_size=55,
        ax=ax,
        linewidths=0,
    )
    nx.draw_networkx_nodes(
        G, pos, nodelist=gens.tolist(), node_color="none", node_size=110, ax=ax, edgecolors=INK, linewidths=1.2
    )
    cb = plt.colorbar(sc, ax=ax, fraction=0.04, pad=0.01)
    cb.set_label(label)
    cb.outline.set_visible(False)
    from matplotlib.lines import Line2D

    handles = [Line2D([], [], color=ALERT, lw=3, label="congested line (at its limit)")] if hot else []
    handles.append(
        Line2D([], [], marker="o", ls="", markerfacecolor="none", markeredgecolor=INK, label="has a generator")
    )
    ax.legend(handles=handles, frameon=False, loc="lower left", fontsize=8)
    if title:
        ax.set_title(title, loc="left", fontsize=11)
    return ax


_SOLVER_STYLE = {
    "highs-ds": dict(color=CPU, marker="o", ls="-", hatch="", label="HiGHS simplex (CPU)"),
    "highs-ipm": dict(color=CPU, marker="s", ls="--", hatch="//", label="HiGHS barrier (CPU)"),
    "cuopt-dual-simplex": dict(color=CPU, marker="^", ls=":", hatch="xx", label="cuOpt dual simplex (CPU)"),
    "cuopt-barrier": dict(color=GPU, marker="v", ls="--", hatch="..", label="cuOpt barrier (GPU)"),
    "cuopt-pdlp": dict(color=GPU, marker="D", ls="-", hatch="", label="cuOpt PDLP (GPU)"),
}


_GRID_LABEL = {"case118": "118-bus", "case1354pegase": "1,354-bus", "case2869pegase": "2,869-bus"}


def runtime_vs_size(rows, time_limit=None, time_key="seconds"):
    """Plot wall-clock or solver-reported times, with failed solves hatched."""
    time_label = {"seconds": "wall-clock time", "solver_seconds": "solver-reported time"}[time_key]
    problems = sorted({(r["case"], r["K"], r["nnz"]) for r in rows}, key=lambda t: t[2])
    keys = list(_SOLVER_STYLE)
    fig, ax = plt.subplots(figsize=(11.5, 5.4))
    w = 0.8 / len(keys)
    for si, key in enumerate(keys):
        st = _SOLVER_STYLE[key]
        for pi, (case, K, nnz) in enumerate(problems):
            r = next((r for r in rows if r["case"] == case and r["K"] == K and r["solver"] == key), None)
            if r is None or r[time_key] is None:
                continue
            x = pi + (si - (len(keys) - 1) / 2) * w
            if r["ok"]:
                ax.bar(
                    x,
                    r[time_key],
                    w * 0.92,
                    color=st["color"],
                    label=st["label"] if pi == 0 else None,
                    edgecolor=INK,
                    hatch=st["hatch"],
                    linewidth=0.8,
                )
            else:
                ax.bar(x, r[time_key], w * 0.92, color="white", edgecolor=ALERT, hatch="///", linewidth=0.8, label=None)
                ax.plot([x], [r[time_key] * 1.25], "x", color=ALERT, markersize=8, markeredgewidth=2)
    ax.set_yscale("log")
    ax.set_ylim(1e-3, (time_limit or 300) * 4)
    ax.set_xticks(range(len(problems)))
    ax.set_xticklabels(
        [
            f"{_GRID_LABEL.get(c, c)}\n{K} outages\n"
            + (f"{n / 1e6:.2f}M" if n >= 1e6 else f"{n / 1e3:.0f}k")
            + " non-zeros"
            for c, K, n in problems
        ],
        fontsize=8.5,
    )
    if time_limit:
        ax.axhline(time_limit, color=ALERT, ls=":", lw=1.2)
        ax.text(
            0.005,
            time_limit * 1.4,
            "time limit   •   white bar with red ×: no optimal solution",
            color=ALERT,
            fontsize=8.5,
            transform=ax.get_yaxis_transform(),
        )
    ax.set_ylabel(f"{time_label} (seconds, lower is better)")
    ax.set_title("Time to solve the secure OPF, problems ordered from small to large", loc="left", fontsize=11)
    ax.legend(fontsize=9, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=len(keys))
    fig.tight_layout()
    return fig


def accuracy_view(rows, ref_key="highs-ds"):
    """Objective gap and constraint violation for each solver and problem size."""
    fig, (a, b) = plt.subplots(1, 2, figsize=(11.5, 4.0))
    ref = {(r["case"], r["K"]): r["objective"] for r in rows if r["solver"] == ref_key and r["ok"]}
    for key, st in _SOLVER_STYLE.items():
        pts = [r for r in rows if r["solver"] == key and r["ok"]]
        with_ref = [r for r in pts if (r["case"], r["K"]) in ref]
        gap = [
            max(abs(r["objective"] - ref[(r["case"], r["K"])]) / abs(ref[(r["case"], r["K"])]), 1e-12) for r in with_ref
        ]
        vio = [max(max(r["violation"].values()), 1e-12) for r in pts]
        style = dict(
            color=st["color"],
            marker=st["marker"],
            ls="none",
            markersize=8,
            markeredgecolor=INK if key == "cuopt-pdlp" else st["color"],
        )
        a.plot([r["nnz"] for r in with_ref], gap, **style)
        b.plot([r["nnz"] for r in pts], vio, label=st["label"], **style)
    for ax_, yl, t in [
        (a, "relative difference in total cost\n(vs HiGHS simplex)", "Relative objective difference"),
        (b, "maximum constraint violation (MW)", "Constraint feasibility"),
    ]:
        ax_.set_xscale("log")
        ax_.set_yscale("log")
        ax_.set_xlabel("size of the problem (non-zeros)")
        ax_.set_ylabel(yl)
        ax_.set_title(t, loc="left", fontsize=11)
    a.axhline(1e-12, color=GRAY_LIGHT, lw=0.8)
    a.text(a.get_xlim()[0], 2e-12, "plotting floor: 1e-12", fontsize=8.5, color=GRAY)
    handles, labels = b.get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=len(_SOLVER_STYLE), fontsize=9, bbox_to_anchor=(0.5, -0.04))
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    return fig


def normal_equation_pictures(A, M, K):
    """Side by side: the constraint matrix A, and the matrix M = A D A^T that a barrier step factorizes."""
    fig, axs = plt.subplots(1, 2, figsize=(10.5, 5.2))
    axs[0].spy(A, markersize=0.9, color=INK)
    axs[0].set_title(f"A  (the LP matrix)\n{A.nnz:,} non-zeros", loc="left", fontsize=10.5)
    axs[1].spy(M, markersize=0.9, color=PURPLE)
    axs[1].set_title(f"M = A D Aᵀ  (what barrier factorizes)\n{M.nnz:,} non-zeros", loc="left", fontsize=10.5)
    for ax in axs:
        ax.set_xticks([])
        ax.set_yticks([])
    fig.suptitle(
        f"Security-constrained OPF with {K} outages. "
        "The shared generation links every scenario, so M has extra non-zeros.",
        x=0.01,
        ha="left",
        fontsize=10.5,
    )
    fig.tight_layout()
    return fig


def cudss_scaling(rows):
    """Factorization time on CPU (SuperLU) and GPU (cuDSS) as the secure OPF grows, plus fill-in."""
    K = [r["K"] for r in rows]
    fig, axs = plt.subplots(1, 2, figsize=(10.5, 3.8))
    axs[0].plot(K, [r["cpu_factor"] for r in rows], "o-", color=CPU, label="CPU factorize (SciPy SuperLU)")
    axs[0].plot(K, [r["gpu_factor"] for r in rows], "^-", color=GPU, label="GPU factorize (cuDSS)")
    axs[0].plot(K, [r["gpu_analysis"] for r in rows], "s--", color=GPU, lw=1.8, label="GPU analysis (done once)")
    axs[0].set_yscale("log")
    axs[0].set_xlabel("number of outages K")
    axs[0].set_ylabel("seconds")
    axs[0].set_title("Time to factorize M", loc="left", fontsize=10.5)
    axs[0].legend(fontsize=8.5, frameon=False)
    axs[1].plot(K, [r["nnz_A"] for r in rows], "o-", color=GRAY_MID, label="A (LP matrix)")
    axs[1].plot(K, [r["nnz"] for r in rows], "s--", color=PURPLE, label="M = A D Aᵀ")
    axs[1].plot(K, [r["factor_nnz"] for r in rows], "o-", color=AMBER, label="factors of M (after fill-in)")
    axs[1].set_yscale("log")
    axs[1].set_xlabel("number of outages K")
    axs[1].set_ylabel("non-zeros")
    axs[1].set_title("Fill-in grows faster than the problem", loc="left", fontsize=10.5)
    axs[1].legend(fontsize=8.5, frameon=False)
    fig.tight_layout()
    return fig


# --- Notebook 4 -------------------------------------------------------------- #
def _box(ax, x, y, w, h, text, fc=INK, tc="white", fs=9.5, ec="none", lw=1.0, weight="normal"):
    from matplotlib.patches import FancyBboxPatch

    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=lw))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", color=tc, fontsize=fs, weight=weight)


def simd_idea():
    """One expression, many data rows, one GPU kernel."""
    fig, ax = plt.subplots(figsize=(11, 4.3))
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 4.3)
    ax.axis("off")
    ax.text(0.0, 4.05, "1. Data: one row per branch", fontsize=10, weight="bold")
    hdr = ["branch", "from", "to", "k3", "k4"]
    rows = [
        ["1", "1", "2", "−9.9", "−1.1"],
        ["2", "1", "5", "−4.3", "−0.9"],
        ["3", "2", "3", "−6.0", "−2.2"],
        ["…", "…", "…", "…", "…"],
        ["L", "117", "118", "−7.5", "−1.6"],
    ]
    for j, h in enumerate(hdr):
        ax.text(0.15 + j * 0.62, 3.6, h, fontsize=8, color=GRAY)
    for i, r in enumerate(rows):
        for j, v in enumerate(r):
            ax.text(0.15 + j * 0.62, 3.2 - i * 0.5, v, fontsize=8.5)
        ax.plot([0.05, 3.2], [3.12 - i * 0.5] * 2, color=GRAY_LIGHT, lw=0.8)
    ax.text(3.85, 4.05, "2. Shared expression", fontsize=10, weight="bold")
    _box(
        ax,
        3.7,
        1.7,
        3.2,
        1.8,
        "p[i] = k5·vm[f[i]]²\n + k3·vm[f[i]]·vm[t[i]]·cos(θf − θt)\n + k4·vm[f[i]]·vm[t[i]]·sin(θf − θt)",
        fc=INK,
        tc=PURPLE_LIGHT,
        fs=8.6,
    )
    ax.text(5.3, 1.3, "for i in 1:nl", ha="center", fontsize=9, color=GRAY, style="italic")
    ax.text(7.6, 4.05, "3. Parallel GPU evaluation", fontsize=10, weight="bold")
    for i in range(5):
        for j in range(8):
            ax.add_patch(
                plt.Rectangle(
                    (7.7 + j * 0.37, 3.2 - i * 0.5 + 0.0),
                    0.3,
                    0.38,
                    fc=GPU,
                    ec="none",
                )
            )
    ax.text(9.3, 0.55, "Each thread evaluates\nthe expression for its data", ha="center", fontsize=9)
    for x0, x1 in [(3.3, 3.65), (7.0, 7.6)]:
        ax.annotate("", xy=(x1, 2.6), xytext=(x0, 2.6), arrowprops=dict(arrowstyle="-|>", color=INK, lw=2))
    ax.text(
        0.0,
        0.25,
        "ExaModels generates derivative code for the expression and evaluates it in parallel across the data.",
        fontsize=9,
        color=GRAY,
    )
    ax.text(0.0, 0.0, "Values shown are illustrative.", fontsize=7.5, color=GRAY_MID)
    return fig


def nlp_iteration():
    """What one interior-point iteration does, and who does it."""
    fig, ax = plt.subplots(figsize=(11, 3.3))
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 3.3)
    ax.axis("off")
    steps = [
        ("1. Evaluate", "constraints g(x)\nJacobian J\nHessian W", GPU, "ExaModels\n(GPU kernels)"),
        ("2. Assemble", "KKT matrix from\nW, J and\nbarrier terms", GPU, "MadNLP\n(GPU vector ops)"),
        ("3. Analyse (once)", "ordering and\nfactor pattern", GRAY_LIGHT, "cuDSS\n(symbolic analysis)"),
        ("4. Factorize", "K = L D Lᵀ\nor  K = L Lᵀ", GPU, "cuDSS\n(GPU factorization)"),
        (
            "5. Solve + step",
            "forward / backward\nsubstitution, then\nupdate x, y",
            GPU,
            "cuDSS + MadNLP\n(GPU solve and step)",
        ),
    ]
    for i, (t, s, fc, who) in enumerate(steps):
        x = 0.1 + i * 2.15
        _box(ax, x, 0.95, 1.85, 1.75, "", fc=fc)
        ax.text(x + 0.92, 2.42, t, ha="center", fontsize=9.5, weight="bold", color=INK)
        ax.text(x + 0.92, 1.72, s, ha="center", va="center", fontsize=8.5, color=INK)
        ax.text(x + 0.92, 0.62, who, ha="center", va="center", fontsize=8.5, color=GRAY)
        if i < 4:
            ax.annotate(
                "", xy=(x + 2.12, 1.82), xytext=(x + 1.88, 1.82), arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.8)
            )
    ax.plot([10.55, 10.8, 10.8, 0.03, 0.03], [1.35, 1.35, 0.22, 0.22, 1.35], color=GRAY, lw=1.2)
    ax.annotate("", xy=(0.1, 1.35), xytext=(0.03, 1.35), arrowprops=dict(arrowstyle="-|>", color=GRAY, lw=1.2))
    ax.text(
        5.5,
        3.1,
        "Repeat to the convergence tolerance. Reuse symbolic analysis while the pattern is fixed.",
        ha="center",
        fontsize=9.5,
    )
    return fig


def kkt_pictures(aug, cond, names=("augmented (reduced) KKT matrix", "condensed matrix")):
    """Side by side patterns of the two systems a solver can factorize."""
    fig, axs = plt.subplots(1, 2, figsize=(10.5, 5.2))
    axs[0].spy(aug, markersize=0.8, color=INK)
    axs[0].set_title(
        f"{names[0]}\n{aug.shape[0]:,} × {aug.shape[0]:,},  {aug.nnz:,} non-zeros\nindefinite: needs pivoting",
        loc="left",
        fontsize=10,
    )
    axs[1].spy(cond, markersize=0.8, color=PURPLE)
    axs[1].set_title(
        f"{names[1]}\n{cond.shape[0]:,} × {cond.shape[0]:,},  {cond.nnz:,} non-zeros\npositive definite: no pivoting",
        loc="left",
        fontsize=10,
    )
    for ax in axs:
        ax.set_xticks([])
        ax.set_yticks([])
    fig.tight_layout()
    return fig


_AC_STYLE = {
    "cpu_umfpack": (CPU, "//", "CPU: UMFPACK (LU, augmented KKT)"),
    "cpu_cholmod": (CPU, "", "CPU: CHOLMOD (Cholesky, condensed)"),
    "gpu_ldl": (GPU, "", "GPU: cuDSS (LDLᵀ, condensed)"),
}
_AC_LABEL = {
    "case118": "118 buses",
    "case1354pegase": "1,354 buses",
    "case2869pegase": "2,869 buses",
    "case9241pegase": "9,241 buses",
}


def acopf_runtime(rows):
    """Warm solve time for each configuration and grid, with the speed-up over the best CPU run."""
    cases = [c for c in _AC_LABEL if any(r["case"] == c for r in rows)]
    fig, ax = plt.subplots(figsize=(10.5, 4.6))
    w = 0.26
    for si, (key, (color, hatch, label)) in enumerate(_AC_STYLE.items()):
        for pi, c in enumerate(cases):
            r = next((r for r in rows if r["case"] == c and r["config"] == key), None)
            if r is None:
                continue
            ax.bar(
                pi + (si - 1) * w,
                r["solve_s"],
                w * 0.92,
                color=color,
                label=label if pi == 0 else None,
                edgecolor=INK,
                hatch=hatch,
                linewidth=0.8,
            )
    for pi, c in enumerate(cases):
        g = next(r for r in rows if r["case"] == c and r["config"] == "gpu_ldl")
        cpu = min(r["solve_s"] for r in rows if r["case"] == c and r["config"].startswith("cpu"))
        tallest = max(r["solve_s"] for r in rows if r["case"] == c and r["config"] in _AC_STYLE)
        ax.text(pi, tallest * 1.4, f"best CPU / GPU\n= {cpu / g['solve_s']:.1f}×", ha="center", fontsize=9)
    ax.set_yscale("log")
    ax.set_ylim(5e-3, 3e2)
    ax.set_xticks(range(len(cases)))
    ax.set_xticklabels(
        [_AC_LABEL[c] + "\n" + f"{next(r for r in rows if r['case'] == c)['nvar']:,} variables" for c in cases],
        fontsize=9,
    )
    ax.set_ylabel("solve time, seconds (lower is better)")
    ax.set_title("AC-OPF solve time (after warm-up), tolerance 1e-6", loc="left", fontsize=11)
    ax.legend(fontsize=8.5, loc="upper left")
    fig.tight_layout()
    return fig


def acopf_time_split(rows):
    """Where the time goes: linear solver, function evaluation, everything else."""
    from matplotlib.patches import Patch

    picks = [("cpu_cholmod", "CPU\nCHOLMOD", CPU), ("gpu_ldl_sync", "GPU\ncuDSS", GPU)]
    phases = [
        ("", "linear solver (factorize + solve)"),
        ("//", "function evaluation (ExaModels)"),
        ("..", "remaining solve time"),
    ]
    cases = [c for c in _AC_LABEL if any(r["case"] == c and r["config"] == "gpu_ldl_sync" for r in rows)]
    fig, ax = plt.subplots(figsize=(10.5, 4.2))
    ticks, labs = [], []
    for pi, c in enumerate(cases):
        for si, (key, lab, color) in enumerate(picks):
            r = next(r for r in rows if r["case"] == c and r["config"] == key)
            tot = r["counters"]["total_time"]
            lin = r["counters"]["linear_solver_time"]
            ev = r["counters"]["eval_function_time"]
            other = max(tot - lin - ev, 0.0)
            x = pi * 3 + si
            bottom = 0
            for phase_time, (hatch, _) in zip((lin, ev, other), phases):
                share = phase_time / tot * 100
                ax.bar(x, share, 0.8, bottom=bottom, color=color, edgecolor=INK, hatch=hatch, linewidth=0.6)
                bottom += share
            ax.text(x, 101.5, f"{tot:.2f} s", ha="center", fontsize=8.5)
            ticks.append(x)
            labs.append(lab)
    ax.set_xticks(ticks)
    ax.set_xticklabels(labs, fontsize=8.5)
    for pi, c in enumerate(cases):
        ax.text(pi * 3 + 0.5, -27, _AC_LABEL[c], ha="center", fontsize=9.5, weight="bold")
    ax.set_ylim(0, 112)
    ax.set_ylabel("share of total solve time (%)")
    ax.set_title("AC-OPF runtime breakdown", loc="left", fontsize=11, pad=14)
    ax.legend(
        handles=[Patch(facecolor=GRAY_LIGHT, edgecolor=INK, hatch=hatch, label=label) for hatch, label in phases],
        fontsize=8.5,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.33),
        ncol=3,
    )
    fig.tight_layout()
    return fig


def cold_vs_warm(items):
    """items: list of (label, cold_seconds, warm_seconds, backend)."""

    def format_seconds(seconds):
        return f"{seconds:.1f} s" if seconds >= 1 else f"{seconds * 1000:.0f} ms"

    fig, ax = plt.subplots(figsize=(10, 3.4))
    for i, (lab, cold, warm, be) in enumerate(items):
        color = GPU if be == "gpu" else CPU
        ax.barh(i + 0.2, cold, 0.36, color=color, edgecolor=INK, hatch="//")
        ax.barh(i - 0.2, warm, 0.36, color=color, edgecolor=INK)
        ax.text(cold * 1.15, i + 0.2, format_seconds(cold), va="center", fontsize=9)
        ax.text(warm * 1.15, i - 0.2, format_seconds(warm), va="center", fontsize=9)
    ax.set_xscale("log")
    ax.set_yticks(range(len(items)))
    ax.set_yticklabels([x[0] for x in items])
    ax.set_xlabel("seconds (log scale)")
    ax.set_xlim(5e-4, 4e2)
    ax.set_title("First and second model builds and solves", loc="left", fontsize=11)
    from matplotlib.patches import Patch

    ax.legend(
        [Patch(facecolor=GRAY_LIGHT, edgecolor=INK, hatch="//"), Patch(facecolor=GRAY_LIGHT, edgecolor=INK)],
        ["first call (includes compilation)", "second call (after compilation)"],
        fontsize=8.5,
        loc="lower right",
    )
    fig.tight_layout()
    return fig


def bnb_tree():
    """A small branch-and-bound tree for a unit commitment decision."""
    fig, ax = plt.subplots(figsize=(10.5, 4.8))
    ax.set_xlim(0, 10.5)
    ax.set_ylim(0, 4.8)
    ax.axis("off")
    nodes = {
        "r": (5.25, 4.0, "Relaxation\nu₁,u₂,u₃ ∈ [0,1]\ncost 960\nu₂ = 0.4", PURPLE_LIGHT, INK),
        "a": (2.6, 2.4, "Fix u₂ = 0\ncost 1010\nu₃ = 0.7", PURPLE_LIGHT, INK),
        "b": (7.9, 2.4, "Fix u₂ = 1\ncost 975\nu₁ = 0.5", PURPLE_LIGHT, INK),
        "c": (1.2, 0.7, "u₃ = 0\ninfeasible", GRAY_LIGHT, INK),
        "d": (4.0, 0.7, "u₃ = 1\ninteger, cost 1010\nbest so far", PURPLE, "white"),
        "e": (6.5, 0.7, "u₁ = 0\ncost 1030\npruned (> 1010)", GRAY_LIGHT, INK),
        "f": (9.3, 0.7, "u₁ = 1\ncost 980\nkeep exploring", PURPLE_LIGHT, INK),
    }
    edges = [("r", "a"), ("r", "b"), ("a", "c"), ("a", "d"), ("b", "e"), ("b", "f")]
    for a, b in edges:
        ax.plot([nodes[a][0], nodes[b][0]], [nodes[a][1] - 0.45, nodes[b][1] + 0.5], color=GRAY, lw=1.6, zorder=1)
    for k, (x, y, t, fc, tc) in nodes.items():
        _box(ax, x - 0.95, y - 0.5, 1.9, 1.0, t, fc=fc, tc=tc, fs=8.2)
    ax.text(0.05, 4.6, "Each box is one LP. Each LP is solved with simplex, barrier or PDLP.", fontsize=9.5, color=INK)
    ax.text(10.4, 4.6, "illustrative numbers", fontsize=8, color=GRAY_MID, ha="right")
    return fig
