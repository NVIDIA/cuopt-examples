# MIP algorithm discovery with cuOpt

Use the [cuOpt MIP algorithm discovery skill](https://github.com/NVIDIA/cuopt/tree/main/skills/cuopt-mip-algorithm-discovery)
and a coding agent to design and evaluate new algorithms for a family of MIP instances from
[FrontierOR](https://huggingface.co/datasets/frontieror/FrontierOR/tree/main/tasks).

## Prerequisites

- A Python environment with [cuOpt installed](https://docs.nvidia.com/cuopt/user-guide/latest/install.html)
  and access to at least one compatible NVIDIA GPU.
- A coding agent, such as Claude Code or Codex, using that environment.
- Node.js/npm for the skill installation command below.

Install the packages in your Python environment (use `cuopt-cu13` instead of `cuopt-cu12` for CUDA 13):

```bash
pip install cuopt-cu12 huggingface_hub gurobipy numpy scipy pandas
```

The setup script uses `gurobipy` to export FrontierOR reference models to MPS and requires a
[Gurobi license appropriate for your use](https://www.gurobi.com/product/pricing-and-licensing).
cuOpt solves the exported models.

From the repository root, enter the tutorial directory:

```bash
cd cuopt-mip-algorithm-discovery
```

Install the skill from [NVIDIA/skills](https://github.com/NVIDIA/skills):

```bash
npx skills add nvidia/skills --skill cuopt-mip-algorithm-discovery --yes
```

## Prepare a task

From this directory, run:

```bash
python setup_workspace.py carvalho2022 \
    --time-limit 600 \
    --num-cpu-threads 16 \
    --research-time-budget 3
```

Choose an allocation that fits your machine:

| Option | Meaning | Default |
| --- | --- | --- |
| `--time-limit` | Seconds per instance | `600` |
| `--num-cpu-threads` | CPU threads per evaluation | `16` |
| `--research-time-budget` | Total research time in hours | `3` |

When running evaluations concurrently on multiple GPUs, make sure enough CPU threads are available for each evaluation.

You can substitute any of the 127 supported FrontierOR task IDs listed in
[`setup_workspace.py`](setup_workspace.py). An existing task directory raises an error.
The script downloads the task's Python sources, problem description, and five large JSON instances, then exports MPS files under this example’s `experiments/` directory.

```text
experiments/
└── carvalho2022/
    ├── source/                 # Downloaded FrontierOR files
    ├── instances/              # large_1.mps through large_5.mps
    └── workspace/
        ├── instances/          # large_1.mps only, for discovery
        └── instructions.md     # Ready-to-use prompt with the problem description
```

Discovery uses `large_1.mps`. Reserve `large_2.mps` through `large_5.mps` for evaluation.
The generated `instructions.md` contains:

```text
/cuopt-mip-algorithm-discovery design a new MIP algorithm using the instances in the `instances` directory. Research time budget: <research-time-budget> hours. Use a time limit of <time-limit> seconds per instance with --num-cpu-threads <num-cpu-threads>.

[Problem description downloaded from FrontierOR]
```

The script fills in your chosen budgets, thread allocation, and the full FrontierOR problem description.

## Run the autoresearch loop

Enter the workspace:

```bash
cd experiments/carvalho2022/workspace
```

Choose one of the following commands to launch your agent with the generated prompt.

```bash
codex --model gpt-6.2-sol "$(cat instructions.md)"
```

```bash
claude --model claude-opus-5-5 "$(cat instructions.md)"
```

Monitor progress in the agent's `dashboard.html` using the URL it provides. You can message the agent
at any time to steer the research. The resulting `solve.py` contains the selected strategy;
`summary.md` explains the results.

The [example research report for carvalho2022](cuopt-research-carvalho2022.html) shows results from the discovery
instance run on four NVIDIA H100 GPUs using Fable 5.2 with `xhigh` reasoning effort.

## Evaluate on held-out instances

After discovery, ask the agent to evaluate on `../instances/`, which contains all five instances,
including the four held-out instances:

```text
Evaluate the final solve.py and the unmodified reference baseline on large_2.mps through large_5.mps in ../instances/ and save the results in a new `heldout` directory.
```

The evaluations produce `metrics.csv` and `report.json` for comparison.

FrontierOR sources and descriptions are provided by [FrontierOR](https://huggingface.co/datasets/frontieror/FrontierOR)
under CC BY 4.0.
