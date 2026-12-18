# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# From Notebook 4, call run_examples() to refresh all saved configurations.
using JSON

if abspath(PROGRAM_FILE) == @__FILE__
    include("acopf.jl")
end

const configs = (
    cpu_umfpack = (kkt_system=MadNLP.SparseKKTSystem, linear_solver=MadNLP.UmfpackSolver),
    cpu_cholmod = (kkt_system=MadNLP.SparseCondensedKKTSystem, linear_solver=MadNLP.CHOLMODSolver),
    gpu_ldl = (kkt_system=MadNLP.SparseCondensedKKTSystem, linear_solver=MadNLPGPU.CUDSSSolver),
)

function run_config(case, key; models=Dict(), trials=1)
    gpu = startswith(string(key), "gpu")
    options = gpu ? configs.gpu_ldl : configs[key]
    if key == :gpu_cholesky
        options = (; options..., cudss_algorithm=MadNLP.CHOLESKY)
    elseif key == :gpu_ldl_sync
        options = (; options..., cudss_asynchronous=false)
    end
    model, vars, build_s = get!(models, gpu) do
        backend = gpu ? CUDABackend() : nothing
        acopf_model(backend; case.arrays...)
        gpu && CUDA.synchronize()
        elapsed = @elapsed begin
            m, v = acopf_model(backend; case.arrays...)
            gpu && CUDA.synchronize()
        end
        (m, v, elapsed)
    end
    function timed_solve()
        elapsed = @elapsed begin
            r = madnlp(model; options..., tol=1e-6, max_wall_time=300.0, print_level=MadNLP.ERROR)
            gpu && CUDA.synchronize()
        end
        return r, elapsed
    end
    _, first_s = timed_solve()
    # Keep the solution and profiling counters from the median wall-time trial.
    runs = [timed_solve() for _ in 1:trials]
    times = last.(runs)
    result, solve_s = runs[sortperm(times)[cld(trials, 2)]]
    c = result.counters
    meta = model.meta
    row = Dict{String,Any}(
        "case"=>case.name, "config"=>string(key), "backend"=>gpu ? "gpu" : "cpu",
        "kkt"=>key == :cpu_umfpack ? "reduced" : "condensed",
        "linear_solver"=>gpu ? "cudss" : last(split(string(key), "_")),
        "build_s"=>build_s, "status"=>string(result.status), "ok"=>result.status == MadNLP.SOLVE_SUCCEEDED,
        "iterations"=>result.iter, "objective"=>result.objective,
        "solve_s"=>solve_s, "first_solve_s"=>first_s, "warm_solve_s"=>times,
        "counters"=>Dict(string(k)=>getfield(c,k) for k in fieldnames(typeof(c))
                         if getfield(c,k) isa Number && isfinite(getfield(c,k))),
        "nvar"=>meta.nvar, "ncon"=>meta.ncon, "nnzj"=>meta.nnzj, "nnzh"=>meta.nnzh,
        "nbus"=>length(case.arrays[:pd]), "nbranch"=>length(case.arrays[:rate]),
        "ngen"=>length(case.arrays[:gbus]))
    gpu && (row["gpu_mem_mb"] = CUDA.cached_memory() / 2^20)
    return merge!(row, check_solution(case, result, vars))
end

const grids = ["case118", "case1354pegase", "case2869pegase", "case9241pegase"]
const benchmark_path = joinpath(@__DIR__, "..", "data", "acopf_results.json")
read_benchmark(path=benchmark_path) = JSON.parsefile(path; dicttype=Dict{String,Any})["rows"]

function run_examples(names=grids; path=benchmark_path)
    packages = (JuMP, GenOpt, ExaModels, MadNLP, MadNLPGPU, CUDA, CUDSS)
    metadata = Dict(
        "cpu" => Sys.cpu_info()[1].model, "gpu" => CUDA.name(CUDA.device()),
        "julia_threads" => Threads.nthreads(), "blas_threads" => BLAS.get_num_threads(),
        "julia" => string(VERSION),
        "packages" => Dict(string(pkg) => string(pkgversion(pkg)) for pkg in packages),
    )
    rows = Any[]
    if names != grids && isfile(path)
        saved = JSON.parsefile(path; dicttype=Dict{String,Any})
        # Only combine partial runs made with the same hardware and Julia packages.
        saved["metadata"] == metadata ||
            error("Benchmark settings differ. Use a new output path or rerun all grids.")
        append!(rows, saved["rows"])
    end
    for name in names
        case = load_ac_case(name; costs=name == "case118" ? "original" : "synthetic")
        models = Dict()
        for key in (:gpu_ldl, :gpu_cholesky, :gpu_ldl_sync, :cpu_umfpack, :cpu_cholmod)
            row = run_config(case, key; models, trials=3)
            filter!(r -> !(r["case"] == name && r["config"] == string(key)), rows)
            push!(rows, row)
            println(name, " ", key, " ", row["status"], " ", row["solve_s"], " s")
            flush(stdout)
        end
        empty!(models)
        GC.gc()
        CUDA.reclaim()
    end
    JSON.json(path, (; metadata, rows); pretty=1)
    return nothing
end

if abspath(PROGRAM_FILE) == @__FILE__
    run_examples(isempty(ARGS) ? grids : split(only(ARGS), ','))
end
