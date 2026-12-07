# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0 AND CC-BY-4.0
# Apache-2.0 applies only to NVIDIA's contributions. The incorporated FrontierOR
# material remains licensed under CC BY 4.0.

"""Prepare the FrontierOR Carvalho 2022 lot-sizing models for cuOpt discovery."""

import argparse
import json
import shutil
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from cuopt.linear_programming.problem import INTEGER, Problem
from huggingface_hub import hf_hub_download


# Adapted from FrontierOR's carvalho2022/gurobi_code.py.
# Attribution: FrontierOR contributors.
# Original material licensed under CC BY 4.0:
# https://creativecommons.org/licenses/by/4.0/
# Source:
# https://huggingface.co/datasets/frontieror/FrontierOR/blob/ef42a2eac13595453f986d9df0b62e86e75ab596/tasks/carvalho2022/gurobi_code.py
# Changes: ported from Gurobi to cuOpt and reorganized model construction.
def build_model(data: dict) -> Problem:
    """Build a cuOpt model based on FrontierOR's carvalho2022 formulation."""
    items = range(data["dimensions"]["n"])
    machines = range(data["dimensions"]["m"])
    periods = range(data["dimensions"]["p"])
    end = len(periods)
    problem = Problem("ILSSP_NT")
    add = problem.addConstraint
    var = problem.addVariable
    slots = list(product(items, machines, periods))
    arcs = list(product(items, items, machines, periods))
    q = data["max_setups_per_item"]

    # Production in period t can meet demand in any period u >= t.
    x = {
        (i, k, t, u): var(name=f"x_{i}_{k}_{t}_{u}", obj=(u - t) * data["inventory_costs"][i])
        for i, k, t in slots
        for u in range(t, end)
    }
    before = {(i, k, t): var(name=f"xb_{i}_{k}_{t}") for i, k, t in slots}
    after = {(i, k, t): var(name=f"xa_{i}_{k}_{t}") for i, k, t in slots}

    # State includes the final boundary so the last period can carry a setup out.
    state = {
        (i, k, t): var(name=f"z_{i}_{k}_{t}", vtype=INTEGER, ub=1)
        for i, k, t in product(items, machines, range(end + 1))
    }
    changes = {
        (i, j, k, t): var(name=f"y_{i}_{j}_{k}_{t}", vtype=INTEGER, ub=q[j][k][t], obj=data["setup_costs"][i][j][k])
        for i, j, k, t in arcs
    }
    reset = {(k, t): var(name=f"R_{k}_{t}", vtype=INTEGER, ub=1) for k, t in product(machines, periods)}
    ready = {(i, k, t): var(name=f"G_{i}_{k}_{t}", vtype=INTEGER, ub=1) for i, k, t in slots}
    origin = {(i, k, t): var(name=f"F0_{i}_{k}_{t}") for i, k, t in slots}
    flow = {(i, j, k, t): var(name=f"F_{i}_{j}_{k}_{t}") for i, j, k, t in arcs}

    for i, u in product(items, periods):
        add(sum(x[i, k, t, u] for k in machines for t in range(u + 1)) == data["demands"][i][u], name=f"demand_{i}_{u}")

    for k, t in product(machines, range(end + 1)):
        add(sum(state[i, k, t] for i in items) == 1, name=f"one_state_{k}_{t}")

    for k, t in product(machines, periods):
        production = sum(x[i, k, t, u] for i in items for u in range(t, end))
        setup_time = sum(data["setup_times"][i][j][k] * changes[i, j, k, t] for i, j in product(items, repeat=2))
        add(
            data["processing_time"] * production + setup_time <= data["machine_capacities"][k][t],
            name=f"capacity_{k}_{t}",
        )
        total_changes = sum(changes[i, j, k, t] for i, j in product(items, repeat=2))
        add(total_changes >= reset[k, t], name=f"R_lb_{k}_{t}")
        limit = len(items) * sum(q[i][k][t] for i in items)
        if limit:
            add(total_changes <= limit * reset[k, t], name=f"R_ub_{k}_{t}")
        add(sum(origin[i, k, t] for i in items) == sum(ready[i, k, t] for i in items), name=f"flow_origin_{k}_{t}")

    for i, k, t in slots:
        key = (i, k, t)
        tag = f"{i}_{k}_{t}"
        maximum = data["max_production"][i][t]
        minimum = data["minimum_lot_sizes"][i]
        arrivals = sum(changes[j, i, k, t] for j in items)
        visits = state[key] + arrivals
        departures = sum(changes[i, j, k, t] for j in items)
        add(visits == departures + state[i, k, t + 1], name=f"flow_cons_{tag}")
        add(visits >= ready[key], name=f"G_link_{tag}")
        add(visits <= q[i][k][t] * ready[key], name=f"max_setup_{tag}")
        for u in range(t, end):
            add(x[i, k, t, u] <= maximum * ready[key], name=f"prod_setup_{tag}_{u}")
        add(sum(x[i, k, t, u] for u in range(t, end)) == after[key] + before[key], name=f"split_{tag}")
        add(before[key] <= maximum * state[key], name=f"before_setup_{tag}")
        add(after[key] >= minimum * (arrivals - state[i, k, t + 1]), name=f"min_lot_{tag}")
        for u in range(t + 1, end):
            carried = sum(before[i, k, v] for v in range(t + 1, u + 1))
            slack = 1 - reset[k, u] + sum(reset[k, v] for v in range(t + 1, u))
            add(after[key] + carried >= minimum * arrivals - maximum * slack, name=f"min_lot_co_{tag}_{u}")

        # Send one unit from the initial setup state to each visited item.
        add(
            origin[key] + sum(flow[j, i, k, t] for j in items) == ready[key] + sum(flow[i, j, k, t] for j in items),
            name=f"flow_bal_{tag}",
        )
        add(origin[key] <= len(items) * state[key], name=f"flow_cap_origin_{tag}")
        for j in items:
            add(flow[i, j, k, t] <= len(items) * changes[i, j, k, t], name=f"flow_cap_{i}_{j}_{k}_{t}")
        if "machine_eligibility" in data and not data["machine_eligibility"][i][k]:
            add(ready[key] == 0, name=f"elig_{tag}")
    return problem


def setup_workspace(
    *, time_limit: int = 600, num_cpu_threads: int = 16, research_time_budget_hours: float = 3
) -> Path:
    """Prepare the Carvalho source data, evaluation models, and discovery workspace."""
    task = Path(__file__).resolve().parent / "carvalho2022"
    if task.exists():
        raise FileExistsError(f"Task directory already exists: {task}")
    with TemporaryDirectory(dir=task.parent) as directory:
        staged = Path(directory) / task.name
        source = staged / "source"
        instances = staged / "instances"
        workspace = staged / "workspace"
        (source / "instance").mkdir(parents=True)
        instances.mkdir()
        (workspace / "instances").mkdir(parents=True)

        def download(relative_path: str) -> Path:
            cached = hf_hub_download(
                repo_id="frontieror/FrontierOR",
                repo_type="dataset",
                filename=f"tasks/carvalho2022/{relative_path}",
                revision="ef42a2eac13595453f986d9df0b62e86e75ab596",
            )
            return Path(shutil.copyfile(cached, source / relative_path))

        description = download("problem_description.txt").read_text(encoding="utf-8").strip()
        for number in range(1, 6):
            path = download(f"instance/large_instance_{number}.json")
            with path.open(encoding="utf-8") as stream:
                model = build_model(json.load(stream))
            print(f"Writing large_{number}.mps", flush=True)
            model.writeMPS(str(instances / f"large_{number}.mps"))
        shutil.copyfile(instances / "large_1.mps", workspace / "instances" / "large_1.mps")
        (workspace / "instructions.md").write_text(
            "/cuopt-mip-algorithm-discovery design a new MIP algorithm using the instances in the `instances` directory. "
            f"Research time budget: {research_time_budget_hours:g} hours. Use a time limit of {time_limit} "
            f"seconds per instance with --num-cpu-threads {num_cpu_threads}.\n\n{description}\n",
            encoding="utf-8",
        )
        staged.rename(task)
    return task / "workspace"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--time-limit", type=int, default=600, help="Seconds per evaluation")
    parser.add_argument("--num-cpu-threads", type=int, default=16, help="CPU threads per evaluation")
    parser.add_argument("--research-time-budget-hours", type=float, default=3, help="Discovery budget in hours")
    try:
        print(f"Workspace ready: {setup_workspace(**vars(parser.parse_args()))}")
    except FileExistsError as error:
        parser.error(str(error))
