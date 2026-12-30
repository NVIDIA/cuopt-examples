# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# AC optimal power flow with JuMP and GenOpt.jl (polar form). Used by Notebook 4.
# The constraint expressions follow Sungho Shin’s ExaModels OPF example.
# Each block below is "one expression, repeated over many data items".
using JuMP, GenOpt, ExaModels, MadNLP, MadNLPGPU, CUDA, CUDSS
using PythonCall, SparseArrays, LinearAlgebra

# Use the same cases and independent NumPy checks as the other notebooks.
pyimport("sys").path.insert(0, dirname(@__DIR__))
const case_data = pyimport("utils.acopf")

function load_ac_case(name; costs="original")
    data = case_data.load_ac_case(name; costs)
    arrays = Dict{Symbol,Any}(:base => pyconvert(Float64, data.base))
    for (key, value) in PyDict{String,Py}(data.arrays)
        key == "base" && continue
        T = key in ("ref", "gbus", "fbus", "tbus") ? Int : Float64
        arrays[Symbol(key)] = pyconvert(Vector{T}, value)
    end
    return (; name, data, arrays)
end

function acopf_model(backend; base, pd, qd, gs, bs, vmin, vmax, ref,
                     gbus, pmin, pmax, qmin, qmax, c0, c1, c2,
                     fbus, tbus, k1, k2, k3, k4, k5, k6, k7, k8, rate)
    nb, ng, nl = length(pd), length(gbus), length(rate)
    model = Model()
    set_string_names_on_creation(model, false)

    # Each branch has two directed ends, indexed by i and i + nl.
    rating = vcat(rate, rate)
    arc_bus = vcat(fbus, tbus)
    @variable(model, va[1:nb], start = 0)
    @variable(model, vmin[i] <= vm[i=1:nb] <= vmax[i], start = 1)
    @variable(model, pmin[i] <= pg[i=1:ng] <= pmax[i], start = (pmin[i] + pmax[i]) / 2)
    @variable(model, qmin[i] <= qg[i=1:ng] <= qmax[i], start = (qmin[i] + qmax[i]) / 2)
    @variable(model, -rating[i] <= p[i=1:2nl] <= rating[i], start = 0)
    @variable(model, -rating[i] <= q[i=1:2nl] <= rating[i], start = 0)

    @objective(model, Min, lazy_sum(
        c2[i] * (base * pg[i])^2 + c1[i] * base * pg[i] + c0[i] for i in 1:ng))
    @constraint(model, [i in ref], va[i] == 0, container = ConstraintGroup)

    # Swap the endpoints and coefficients for the receiving end.
    for (f, t, a, b, c, d, offset) in ((fbus, tbus, k5, k6, k3, k4, 0),
                                       (tbus, fbus, k7, k8, k1, k2, nl))
        arc = collect(1:nl) .+ offset
        @constraint(model, [i in 1:nl],
            p[arc[i]] - a[i] * vm[f[i]]^2 -
            c[i] * (vm[f[i]] * vm[t[i]] * cos(va[f[i]] - va[t[i]])) -
            d[i] * (vm[f[i]] * vm[t[i]] * sin(va[f[i]] - va[t[i]])) == 0,
            container = ConstraintGroup)
        @constraint(model, [i in 1:nl],
            q[arc[i]] + b[i] * vm[f[i]]^2 +
            d[i] * (vm[f[i]] * vm[t[i]] * cos(va[f[i]] - va[t[i]])) -
            c[i] * (vm[f[i]] * vm[t[i]] * sin(va[f[i]] - va[t[i]])) == 0,
            container = ConstraintGroup)
    end

    # Apply apparent-power limits at both ends of each rated branch.
    limited = findall(<(1e3), rate)
    if !isempty(limited)
        for ends in (limited, limited .+ nl)
            @constraint(model, [i in ends], p[i]^2 + q[i]^2 <= rating[i]^2,
                        container = ConstraintGroup)
        end
    end

    # Balance demand, shunts, outgoing flows, and generation at each bus.
    @constraint(model, [i in 1:nb], pd[i] + gs[i] * vm[i]^2 +
        lazy_sum(p[j] for j in 1:2nl if arc_bus[j] == i) ==
        lazy_sum(pg[j] for j in 1:ng if gbus[j] == i), container = ConstraintGroup)
    @constraint(model, [i in 1:nb], qd[i] - bs[i] * vm[i]^2 +
        lazy_sum(q[j] for j in 1:2nl if arc_bus[j] == i) ==
        lazy_sum(qg[j] for j in 1:ng if gbus[j] == i), container = ConstraintGroup)

    nlp = ExaModel(model; backend)
    # Conversion preserves the JuMP variable order for this parameter-free model.
    indices = map(x -> [JuMP.index(v).value for v in x], (; va, vm, pg, qg, p, q))
    return nlp, indices
end

function check_solution(case, result, vars)
    numpy = pyimport("numpy")
    sol = pydict()
    x = Array(result.solution)
    for (key, indices) in pairs(vars)
        sol[string(key)] = numpy.asarray(x[indices])
    end
    return pyconvert(Dict{String,Float64}, case_data.check(case.data, sol))
end

# Compare the two sparsity patterns without factoring either system.
function kkt_systems(model)
    n, m = model.meta.nvar, model.meta.ncon
    jr, jc = ExaModels.NLPModels.jac_structure(model)
    hr, hc = ExaModels.NLPModels.hess_structure(model)
    J = sparse(jr, jc, 1.0, m, n)
    H = sparse(hr, hc, 1.0, n, n)
    W = H + H' + I
    return [W J'; J I], W + J' * J
end
