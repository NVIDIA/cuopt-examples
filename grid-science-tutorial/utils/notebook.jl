# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# Display helpers for the Julia notebook. Reuse the figures from the Python lessons.
using Markdown, PythonCall
pyimport("matplotlib").use("Agg")
const viz = pyimport("utils.viz")
viz.apply_theme()

function figure(fig)
    buf = pyimport("io").BytesIO()
    fig.savefig(buf; format="png", bbox_inches="tight")
    pyimport("matplotlib.pyplot").close(fig)
    display("image/png", pyconvert(Vector{UInt8}, buf.getvalue()))
end

function table(columns, rows)
    format(x) = string(x)
    format(x::AbstractFloat) = isinteger(x) ? string(Int(x)) : string(round(x; sigdigits=7))
    format(x::AbstractString) = replace(x, "_" => " ", "|" => "/")
    lines = [join(columns, " | "), join(fill("---", length(columns)), " | ")]
    append!(lines, (join(format.(row), " | ") for row in rows))
    Markdown.parse(join(("| " * line * " |" for line in lines), "\n"))
end

function scipy_matrix(A)
    i, j, v = findnz(A)
    pyimport("scipy.sparse").csr_matrix((v, (i .- 1, j .- 1)); shape=size(A))
end
