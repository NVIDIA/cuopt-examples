# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""DC-OPF economics and network physics, independent of solver matrix layout.

Run with: python -m unittest discover -s tests
"""

import unittest

import numpy as np
from utils import opf


class DCOPFTests(unittest.TestCase):
    def assert_network_feasible(self, lp, result):
        self.assertTrue(result.ok, result.status)
        solution = lp.extract(result.x)
        p, theta, flow = (solution[key] for key in ("p", "theta", "flow"))
        case = lp.case
        np.testing.assert_allclose(theta[:, case.ref], 0, atol=1e-8)
        for j, out in enumerate([-1, *lp.outages]):
            net = np.bincount(case.from_bus, weights=flow[j], minlength=case.n)
            net -= np.bincount(case.to_bus, weights=flow[j], minlength=case.n)
            generation = np.bincount(case.gen_bus, weights=p, minlength=case.n)
            np.testing.assert_allclose(generation - net, case.demand, atol=1e-7)
            expected = case.b * (theta[j, case.from_bus] - theta[j, case.to_bus])
            if out >= 0:
                expected[out] = 0
            np.testing.assert_allclose(flow[j], expected, atol=1e-7)
        self.assertLess(max(opf.max_violation(lp, result.x).values()), 1e-7)

    def test_dispatch_and_prices(self):
        for method in ("highs-ds", "highs-ipm"):
            for congested, cost, dispatch, prices in (
                (False, 1500, [150, 0], [10, 10, 10]),
                (True, 2100, [120, 30], [10, 30, 50]),
            ):
                with self.subTest(method=method, congested=congested):
                    lp = opf.build_lp(opf.three_bus(congested), [])
                    result = opf.solve_highs(lp, method)
                    self.assert_network_feasible(lp, result)
                    self.assertAlmostEqual(result.objective, cost)
                    np.testing.assert_allclose(lp.extract(result.x)["p"], dispatch)
                    np.testing.assert_allclose(-result.duals[:3], prices)

    def test_outage_and_angle_scaling(self):
        for unit in (None, "auto", 100):
            with self.subTest(angle_unit=unit):
                lp = opf.build_lp(opf.three_bus(True), [2], angle_unit=unit)
                result = opf.solve_highs(lp)
                self.assert_network_feasible(lp, result)
                self.assertAlmostEqual(result.objective, 2340)
                np.testing.assert_allclose(lp.extract(result.x)["p"], [108, 42])
                self.assertAlmostEqual(lp.extract(result.x)["flow"][1, 2], 0)

    def test_generators_at_same_bus_and_repeated_solves(self):
        case = opf.three_bus(False)
        case.gen_bus = np.array([0, 0])
        lp = opf.build_lp(case, [])
        for _ in range(2):
            self.assert_network_feasible(lp, opf.solve_highs(lp))
        self.assertIn("balance_0", lp.model.constraints)
        self.assertIn("p", lp.model.solution)

    def test_infeasible_dispatch_has_no_solution(self):
        lp = opf.build_lp(opf.three_bus(True), [1])
        result = opf.solve_highs(lp)
        self.assertFalse(result.ok)
        self.assertIsNone(result.x)
        self.assertIsNone(result.duals)
        self.assertEqual(result.status, "infeasible")

    def test_benchmark_retains_native_and_wall_timers(self):
        for method in ("highs-ds", "highs-ipm"):
            for outages, optimal in (([], True), ([1], False)):
                with self.subTest(method=method, optimal=optimal):
                    lp = opf.build_lp(opf.three_bus(True), outages)
                    result = opf.benchmark_solve(lp, method, time_limit=10)
                    self.assertEqual(result["ok"], optimal)
                    self.assertGreater(result["seconds"], 0)
                    self.assertIsNotNone(result["solver_seconds"])
                    self.assertGreaterEqual(result["solver_seconds"], 0)
                    self.assertLessEqual(result["solver_seconds"], result["seconds"] + 1e-3)
                    if optimal:
                        self.assertAlmostEqual(result["objective"], 2100)
