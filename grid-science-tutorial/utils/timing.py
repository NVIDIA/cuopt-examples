# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tiny timing helper so notebook cells stay short and honest.

GPU work runs in the background, so a stopwatch must wait for the GPU to finish
(`synchronize`) before it stops. Otherwise we would time only how long it took to
*ask* for the work, not to do it.
"""

from __future__ import annotations

import statistics
import time


def bench(fn, repeat: int = 5, gpu: bool = False) -> float:
    """Return the median time in seconds of calling fn(). One warm-up call is not timed."""
    if gpu:
        import cupy as cp

        sync = cp.cuda.Device().synchronize
    else:

        def sync():
            return None

    fn()
    sync()
    times = []
    for _ in range(repeat):
        sync()
        start = time.perf_counter()
        fn()
        sync()
        times.append(time.perf_counter() - start)
    return statistics.median(times)
