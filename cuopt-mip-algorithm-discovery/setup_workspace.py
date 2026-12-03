# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Prepare five FrontierOR MIP instances and an algorithm-discovery prompt."""

import argparse
import math
import runpy
import shutil
import sys
from pathlib import Path
from unittest.mock import patch

import gurobipy as gp
from huggingface_hub import snapshot_download

INSTRUCTIONS = (
    "/cuopt-mip-algorithm-discovery design a new MIP algorithm using the instances in the `instances` directory. "
    "Research time budget: {research_time_budget:g} hours. Use a time limit of {time_limit} seconds per instance "
    "with --num-cpu-threads {num_cpu_threads}.\n\n{description}"
)

# Single-solve MIP tasks from FrontierOR
SUPPORTED_TASKS = """
alfieri2020 araujo2015 araujo2020 armbruster2012 arslan2021 bard2002 barnhart2000 bayani2024 belhoul2014 belvaux2000
bentert2022 bettinelli2017 bierwirth2017 bodur2017 borndorfer2007 bragin2022 brandao2016 caprara1999 carosi2019
carvalho1999 carvalho2022 chebil2015 chebil2019 chen1999 contreras2011 cordeau2006 cote2018 cunha2021 damcikurt2016
degraeve2007 delage2022 delorme2020 desaulniers2010 desaulniers2014 desaulniers2016 dienstknecht2024 elci2022
engineer2012 forrest2006 fragkos2016 freeman2018 freling2003 frey2017 furini2016 furini2019 gamache1999 garcia2011
gruson2021 guo2021 hadjar2006 hewitt2024 hoffman1993 hosseinian2020 ji2019 juvin2023 kang2021 klose2005 knueven2020
kowalczyk2018 kowalczyk2024 kress2019 kreter2018 legrain2020 legrain2024 letelier2022 li2020 liao2020 luo2017
mansini2020 martello1999 martin-iradi2024 mehrotra1996 mingozzi1999 morrison2016 muter2010 nagy2015 oliveira2020
ozturk2020 pecin2017 pedersen2024 pinnoi1997 potthoff2010 rahimian2017 rahmaniani2017 rahmaniani2018 rahmaniani2020
rahmaniani2022 reihaneh2019 reinhardt2016 ribeiro1994 riley2025 roberti2015 roberti2018 roberti2021 ropke2009
roshanaei2017 rostami2021 rothenbacher2018 ruiz2007 sadykov2013 salemi2022 samarghandi2017 sansegundo2016
sansegundo2023 savelsbergh1997 segundo2019 segundo2019b seker2021 song2021 spliet2015 taninmis2022 tran2018
walteros2020 wang2018 wang2019 wangk2020 wangy2020 watermeyer2020 watermeyer2022 watermeyer2023 wei2020 wei2020b
wu2018 wu2022 xie2019 zetina2019 zhang2025
""".split()


class MPSWritten(Exception):
    """Stop the reference script before it solves or reads a solution."""


def export_mps(code: Path, instance: Path, output: Path) -> None:
    """Export the reference Gurobi model at its first optimize call, without solving."""

    gp.setParam("OutputFlag", 0)

    def write(model, *args, **kwargs):
        model.write(str(output))
        raise MPSWritten

    argv = [
        str(code),
        "--instance_path",
        str(instance),
        "--solution_path",
        str(output.with_suffix(".json")),
        "--time_limit",
        "5",
    ]
    with (
        patch.object(gp.Model, "optimize", write),
        patch.object(sys, "argv", argv),
        patch.object(sys, "path", [str(code.parent), *sys.path]),
    ):
        try:
            runpy.run_path(str(code), run_name="__main__")
        except MPSWritten:
            return
    raise RuntimeError(f"{code} finished without exporting a model")


def setup_workspace(
    task: str,
    *,
    time_limit: int = 600,
    num_cpu_threads: int = 16,
    research_time_budget: float = 3,
) -> Path:
    """Download a supported task and create a workspace under this example’s experiments directory."""
    if task not in SUPPORTED_TASKS:
        raise ValueError(f"Unsupported FrontierOR task: {task}")
    root = Path(__file__).resolve().parent / "experiments" / task
    root.mkdir(parents=True)
    prefix = f"tasks/{task}"
    cache = snapshot_download(
        "frontieror/FrontierOR",
        repo_type="dataset",
        allow_patterns=[
            f"{prefix}/*.py",
            f"{prefix}/problem_description.txt",
            f"{prefix}/instance/large_instance_[1-5].json",
        ],
    )
    source = root / "source"
    task_cache = Path(cache) / prefix
    (source / "instance").mkdir(parents=True)
    for script in task_cache.glob("*.py"):
        shutil.copy2(script, source)
    shutil.copy2(task_cache / "problem_description.txt", source)
    instances = root / "instances"
    instances.mkdir()
    for i in range(1, 6):
        filename = f"large_instance_{i}.json"
        shutil.copy2(task_cache / "instance" / filename, source / "instance")
        print(f"Exporting {task}/large_{i}.mps", flush=True)
        export_mps(source / "gurobi_code.py", source / "instance" / filename, instances / f"large_{i}.mps")
    workspace = root / "workspace"
    workspace.mkdir()
    (workspace / "instances").mkdir()
    shutil.copy2(instances / "large_1.mps", workspace / "instances" / "large_1.mps")
    description = (source / "problem_description.txt").read_text(encoding="utf-8").strip()
    (workspace / "instructions.md").write_text(
        INSTRUCTIONS.format(
            research_time_budget=research_time_budget,
            time_limit=time_limit,
            num_cpu_threads=num_cpu_threads,
            description=description,
        ),
        encoding="utf-8",
    )
    return workspace


def main() -> None:
    """Parse the task ID and print the prepared workspace path."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=SUPPORTED_TASKS, metavar="TASK", help="FrontierOR task ID, e.g. carvalho2022")
    parser.add_argument("--time-limit", type=int, default=600, help="Seconds per instance (default: 600)")
    parser.add_argument("--num-cpu-threads", type=int, default=16, help="Threads per evaluation (default: 16)")
    parser.add_argument("--research-time-budget", type=float, default=3, help="Research budget in hours (default: 3)")
    args = parser.parse_args()
    try:
        workspace = setup_workspace(**vars(args))
    except (ValueError, FileExistsError) as error:
        parser.error(str(error))
    print(f"\nWorkspace ready: {workspace}")


if __name__ == "__main__":
    main()
