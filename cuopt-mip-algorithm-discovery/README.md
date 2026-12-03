# MIP algorithm discovery with cuOpt

Use the [cuOpt MIP algorithm discovery skill](https://github.com/NVIDIA/cuopt/tree/main/skills/cuopt-mip-algorithm-discovery)
and a coding agent to design and evaluate new algorithms for the Carvalho 2022 integrated lot-sizing and scheduling problem on parallel machines from
[FrontierOR](https://huggingface.co/datasets/frontieror/FrontierOR/tree/main/tasks/carvalho2022).

## Prerequisites

- A Python environment with [cuOpt installed](https://docs.nvidia.com/cuopt/user-guide/latest/install.html)
  and access to at least one compatible NVIDIA GPU.
- A coding agent, such as Claude Code or Codex, using that environment.
- Node.js/npm for the skill installation command below.

Install the packages in your Python environment (use `cuopt-cu13` instead of `cuopt-cu12` for CUDA 13):

```bash
pip install cuopt-cu12 huggingface_hub numpy scipy pandas
```

From the repository root, enter the tutorial directory:

```bash
cd cuopt-mip-algorithm-discovery
```

Install the skill from [NVIDIA/skills](https://github.com/NVIDIA/skills):

```bash
npx skills add nvidia/skills --skill cuopt-mip-algorithm-discovery --yes
```

## Prepare the workspace

From this directory, run:

```bash
python setup_workspace.py \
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

The cuOpt model is based on FrontierOR’s
[carvalho2022 lot-sizing and scheduling formulation](https://huggingface.co/datasets/frontieror/FrontierOR/blob/ef42a2eac13595453f986d9df0b62e86e75ab596/tasks/carvalho2022/gurobi_code.py).
Setup downloads the problem description and five instance JSON files from FrontierOR, then uses cuOpt
to write each model in MPS format. Setup stops if the task directory already exists.

```text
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
cd carvalho2022/workspace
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

After discovery, run the following prompt from the same workspace:

```text
Evaluate the final solve.py and the unmodified reference baseline on large_2.mps through large_5.mps in ../instances/ and save the results in a new `heldout` directory.
```

The evaluations produce `metrics.csv` and `report.json` for comparison.

## Attribution

The FrontierOR contributors provide the [instance data](https://huggingface.co/datasets/frontieror/FrontierOR)
and [reference model](https://huggingface.co/datasets/frontieror/FrontierOR/blob/ef42a2eac13595453f986d9df0b62e86e75ab596/tasks/carvalho2022/gurobi_code.py)
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We ported the model from Gurobi to cuOpt,
reorganized model construction, and added MPS export and workspace preparation.

Carvalho and Nascimento (2022), [“Hybrid matheuristics to solve the integrated lot sizing and scheduling problem on parallel machines with sequence-dependent and non-triangular setup.”](https://doi.org/10.1016/j.ejor.2021.03.050)
