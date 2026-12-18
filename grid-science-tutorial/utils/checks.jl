# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# Notebook 0 runs this in a temporary instance of the Notebook 4 kernel.
using ExaModels, MadNLP, MadNLPGPU, CUDA, CUDSS
function _toy(backend)
    c = ExaCore(backend = backend)
    c, x = add_var(c, 2; start = [-2.0, 1.0])
    c, _ = add_obj(c, 100 * (x[i+1] - x[i]^2)^2 + (1 - x[i])^2 for i in 1:1)
    c, _ = add_con(c, x[i] + x[i+1] - 1.0 for i in 1:1; lcon = 0.0, ucon = 0.0)
    ExaModel(c)
end
for backend in (nothing, CUDABackend())
    result = madnlp(_toy(backend); print_level = MadNLP.ERROR)
    @assert result.status == MadNLP.SOLVE_SUCCEEDED result.status
end
