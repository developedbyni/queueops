import unittest

from queueops.metrics import (
    build_pareto,
    compute_imr_limits,
    compute_littles_law_wip,
    compute_sigma_summary,
    percentile,
)


class TestMetrics(unittest.TestCase):
    def test_sigma_summary_zero_defects(self):
        summary = compute_sigma_summary(total_units=100, total_defects=0, opportunities_per_unit=3)
        self.assertEqual(summary.dpmo, 0.0)
        self.assertEqual(summary.yield_pct, 100.0)
        self.assertEqual(summary.sigma_level, 6.0)

    def test_sigma_summary_known_defect_rate(self):
        summary = compute_sigma_summary(total_units=1000, total_defects=200, opportunities_per_unit=3)
        self.assertAlmostEqual(summary.dpmo, 66666.7, places=1)
        self.assertAlmostEqual(summary.sigma_level, 3.0, delta=0.05)

    def test_imr_detects_outlier_spike(self):
        series = [20.0, 21.0, 19.5, 20.5, 21.2, 20.1, 88.0, 19.8, 20.4]
        limits = compute_imr_limits(series)
        self.assertIn(6, limits.outlier_indices)
        self.assertGreater(limits.ucl, limits.center_line)
        self.assertGreaterEqual(limits.lcl, 0.0)

    def test_littles_law_wip(self):
        self.assertEqual(compute_littles_law_wip(12.0, 30.0), 6.0)

    def test_pareto_orders_and_accumulates(self):
        items = build_pareto({"billing": 5, "auth": 15, "spam": 5})
        self.assertEqual([i.label for i in items], ["auth", "billing", "spam"])
        self.assertEqual(items[0].share_pct, 60.0)
        self.assertEqual(items[-1].cumulative_pct, 100.0)

    def test_percentile_interpolation(self):
        self.assertEqual(percentile([10.0, 20.0, 30.0, 40.0], 50), 25.0)
        self.assertEqual(percentile([10.0, 20.0, 30.0, 40.0], 90), 37.0)


if __name__ == "__main__":
    unittest.main()
