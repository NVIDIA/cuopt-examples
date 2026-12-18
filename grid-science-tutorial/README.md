# Grid Science on GPUs: a hands-on tutorial

Five Jupyter notebooks for power systems researchers with limited GPU programming experience.
The tutorial examines how problem size, sparsity, and batching affect GPU performance for power flow
and optimal power flow. The notebooks include worked examples, figures, glossaries, and references.
Notebooks 1–4 also include review questions.

## System requirements

- A computer with an **NVIDIA GPU** and a driver for **CUDA 13** (driver 580 or newer).
- About **20 GB** of free disk space (Python wheels, Julia packages and CUDA libraries).
- Internet access for the first run.

The saved benchmarks use an **NVIDIA RTX PRO 6000 Blackwell Workstation Edition** and an
Intel Core Ultra 9 285K. The NumPy linear solves use one BLAS thread, and KLU uses one CPU
core. Each DC-OPF process uses two CPU cores. The AC-OPF run uses one Julia thread and one
BLAS thread.
Timings depend on hardware and workload. All five notebooks were also validated on this GPU
using Python 3.13.13.

## Notebook sequence

| # | Notebook | Topics | Estimated time |
|---|---|---|---|
| 0 | [`00_setup.ipynb`](notebooks/00_setup.ipynb) | Environment validation for GPU access, cuDSS, cuOpt, and Julia. | 10 min |
| 1 | [`01_why_gpus.ipynb`](notebooks/01_why_gpus.ipynb) | GPU execution and memory, workload size, data transfer, and batching. Examples use CuPy, Numba, and cuTile. | 30 min |
| 2 | [`02_batched_power_flow.ipynb`](notebooks/02_batched_power_flow.ipynb) | Batched Newton–Raphson power flow for thousands of load scenarios and contingencies. Sparse solver analysis, factorization, and solve. Comparison of CPU KLU and GPU cuDSS. | 45 min |
| 3 | [`03_optimal_power_flow.ipynb`](notebooks/03_optimal_power_flow.ipynb) | Linear DC-OPF with Linopy, locational marginal prices, and security-constrained OPF. Simplex, barrier, and PDLP. Comparison of cuOpt and HiGHS, and use of cuDSS in a barrier method. | 45 min |
| 4 | [`04_ac_opf_examodels.ipynb`](notebooks/04_ac_opf_examodels.ipynb) | Nonlinear AC-OPF with JuMP and GenOpt.jl, conversion to ExaModels.jl, and GPU solves with MadNLP and cuDSS. Condensed KKT systems, computational challenges, and a discussion of unit commitment. | 45 min |

For a 2-hour tutorial, run Notebook 0 beforehand. Present Notebooks 1 and 2 in the first hour, and Notebooks 3 and 4 in the second hour.

## Quick start

Run the commands below from the `grid-science-tutorial/` directory.

### Option A: Docker (for NVIDIA Brev or any GPU machine)

For an image you plan to distribute, build from a clean checkout of the tutorial.

```bash
docker build -t grid-science-tutorial .
```

```bash
docker run --rm --gpus all -p 127.0.0.1:8888:8888 grid-science-tutorial
```

If Docker runs on a remote GPU machine, forward remote port 8888 to port 8888 on your computer.
For NVIDIA Brev, run `brev port-forward my-instance --port 8888:8888` from your computer, replacing `my-instance` with your instance name. [Brev port forwarding](https://docs.nvidia.com/brev/cli/connectivity#brev-port-forward)

Open the `http://127.0.0.1:8888` URL that JupyterLab prints, including its token, then open `notebooks/00_setup.ipynb`.
The Docker image installs the exact Python and Julia package versions listed below.
The first build downloads the Python and Julia dependencies and compiles Julia packages, so allow several minutes.

### Option B: a local environment with uv

Install [uv](https://docs.astral.sh/uv/), then:

```bash
uv sync
uv run python docker/prepare_julia.py
```

```bash
uv run jupyter lab
```

The setup script locates or downloads Julia 1.11.9, installs the pinned Julia packages and registers
the Grid Science Julia kernel in the Python environment. Docker runs this step during the build.
Open all five notebooks in the same JupyterLab session. Notebooks 0–3 use Python and Notebook 4
selects Julia automatically. Notebook 0 also starts a temporary Julia kernel to test both solvers.
The first GPU solve can take several minutes to compile.

## Tested software versions

| Part | Version |
|---|---|
| Python | 3.13.13 (notebook validation and AC-OPF benchmark), 3.12 (saved runs of Notebooks 1–3) |
| nvmath-python (cuDSS from Python) | 0.9.0 with cuDSS 0.7.1.6 |
| cuOpt | 26.10.1 |
| Linopy / HiGHS | 0.10.1 / 1.15.1 |
| pandapower | 4.0.0 development commit `57458aafd68c18dc60e3e78fc2f866991067ee43` |
| pandas | 3.0.6 |
| CuPy | 14.2.0 (CUDA 13) |
| Julia | 1.11.9 |
| JuMP / GenOpt | 1.33.0 / 0.3.0 |
| ExaModels / MadNLP / MadNLPGPU | 0.14.2 / 0.11.0 / 0.11.1 |
| CUDA.jl / CUDSS.jl (cuDSS 1.0.0) | 6.5.1 / 1.0.0 |

The pinned Python and Julia package versions are recorded in `uv.lock` and `julia/Manifest.toml`,
respectively. The pandapower commit in `pyproject.toml` supports pandas 3, which the cuDF dependency
of cuOpt 26.10 requires. nvmath-python 0.9.0 and cuOpt share cuDSS 0.7.

## Benchmark scope and limitations

- **cuDSS versions.** The Python environment uses cuDSS 0.7 with nvmath-python 0.9 and cuOpt 26.10.
  The Julia environment uses cuDSS 1.0.0. In Python, cuOpt supports PDLP, dual simplex, barrier, and concurrent mode.
- **Double-precision performance.** FP64 throughput and memory bandwidth vary by GPU model. Compare CPU and GPU timings within each benchmark.
- **CPU baselines.** Most runs use one or two CPU cores. Notebook 3's cuOpt barrier rerun uses eight-core affinity. Notebooks 3 and 4 document the solver settings and timing methods.
- **Cached results.** The largest benchmarks are stored in `data/`, along with hardware and software metadata.
  The notebooks load these results to reduce execution time.
- **Synthetic inputs.** The large-grid cases in Notebooks 3 and 4 use synthetic line limits and generator costs to examine solver performance.
  The ratings and prices are specific to the benchmark models.

## Repository layout

```text
notebooks/   the five notebooks
utils/       helper code: figures (viz.py), power flow, OPF, AC-OPF (Python and Julia)
data/        cached benchmark results and generated line limits
julia/       pinned Julia packages (Project.toml, Manifest.toml)
Dockerfile   the tutorial image
```

## Further reading

- **Notebook 2** covers PyKLU, cuDSS, and `nvmath-python`.
- **Notebook 3** covers cuOpt, HiGHS, and the PDLP papers (arXiv:2106.04756 and arXiv:2311.12180).
- **Notebook 4** covers JuMP, GenOpt.jl, ExaModels.jl, MadNLP, and the work of Shin, Pacaud, and Anitescu (arXiv:2307.16830).
