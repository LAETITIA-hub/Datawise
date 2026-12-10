"""Tests for the DataWise usage, alert, and comparison algorithms."""

from __future__ import annotations

import unittest

from datawise.calculator import (
    INSUFFICIENT_ESTIMATE,
    BundleMonitor,
    DataUsageCalculator,
    PackageRanker,
)
from datawise.models import InternetBundle, InternetPackage, UsageReading


class DataUsageCalculatorTests(unittest.TestCase):
    def setUp(self):
        self.calc = DataUsageCalculator()

    def test_data_consumed_is_initial_minus_remaining(self):
        self.assertAlmostEqual(self.calc.data_consumed(10, 4), 6)

    def test_remaining_cannot_exceed_initial(self):
        with self.assertRaises(ValueError):
            self.calc.data_consumed(5, 6)

    def test_average_usage_divides_by_time(self):
        self.assertAlmostEqual(self.calc.average_usage(6, 3), 2)

    def test_average_usage_rejects_zero_time(self):
        with self.assertRaises(ValueError):
            self.calc.average_usage(6, 0)

    def test_estimated_time_divides_remaining_by_average(self):
        self.assertAlmostEqual(self.calc.estimated_remaining_time(4, 2), 2)

    def test_estimated_time_is_unavailable_when_average_is_zero(self):
        self.assertIsNone(self.calc.estimated_remaining_time(4, 0))

    def test_percentage_consumed(self):
        self.assertAlmostEqual(self.calc.percentage_consumed(6, 10), 60)

    def test_alert_at_and_below_threshold(self):
        self.assertTrue(self.calc.usage_alert(80, 80))
        self.assertFalse(self.calc.usage_alert(79.9, 80))

    def test_cost_per_gb(self):
        self.assertAlmostEqual(self.calc.cost_per_gb(18, 25), 0.72)

    def test_worked_example_stays_under_the_warning(self):
        report = self.calc.analyse(10, 4, 6, 80)
        self.assertAlmostEqual(report.consumed_gb, 6)
        self.assertAlmostEqual(report.average_per_day, 1)
        self.assertAlmostEqual(report.estimated_days, 4)
        self.assertAlmostEqual(report.percentage_consumed, 60)
        self.assertFalse(report.alert)
        self.assertIsNone(report.estimate_note)
        self.assertIn("6 GB", report.steps[0])

    def test_zero_consumption_explains_the_missing_estimate(self):
        report = self.calc.analyse(10, 10, 4, 80)
        self.assertEqual(report.average_per_day, 0)
        self.assertIsNone(report.estimated_days)
        self.assertEqual(report.estimate_note, INSUFFICIENT_ESTIMATE)
        self.assertIn("10 GB remaining", report.alert_message)
        self.assertNotIn("Warning", report.alert_message)

    def test_threshold_reached_shows_a_warning(self):
        report = self.calc.analyse(10, 2, 4, 80)
        self.assertTrue(report.alert)
        self.assertIn("Warning", report.alert_message)

    def test_validity_can_end_before_the_data(self):
        report = self.calc.analyse(10, 8, 9, 80, validity_days=10)
        self.assertIn("validity period ends", report.expiry_note)


class BundleMonitorTests(unittest.TestCase):
    def test_latest_reading_drives_the_report(self):
        bundle = InternetBundle(
            id="b1",
            name="Campus",
            initial_gb=10,
            started_on="2026-12-01",
            threshold_percent=80,
            validity_days=30,
            readings=[
                UsageReading("r1", "2026-12-05", 8),
                UsageReading("r2", "2026-12-11", 2),
            ],
        )
        report = BundleMonitor(bundle).report()
        self.assertAlmostEqual(report.consumed_gb, 8)
        self.assertAlmostEqual(report.percentage_consumed, 80)
        self.assertTrue(report.alert)
        self.assertAlmostEqual(report.average_per_day, 0.8)
        self.assertAlmostEqual(report.estimated_days, 2.5)

    def test_same_day_reading_cannot_estimate_time(self):
        bundle = InternetBundle(
            id="b2",
            name="Daily",
            initial_gb=2,
            started_on="2026-12-01",
            readings=[UsageReading("r1", "2026-12-01", 1)],
        )
        report = BundleMonitor(bundle).report()
        self.assertIsNone(report.estimated_days)
        self.assertEqual(report.estimate_note, INSUFFICIENT_ESTIMATE)

    def test_no_reading_has_no_report(self):
        bundle = InternetBundle(id="b3", name="Empty", initial_gb=5, started_on="2026-12-01")
        self.assertIsNone(BundleMonitor(bundle).report())


class PackageRankerTests(unittest.TestCase):
    def test_lowest_cost_per_gb_is_first(self):
        packages = [
            InternetPackage("a", "Daily", 10, 2, 1, "USD"),
            InternetPackage("b", "Week", 9, 3, 7, "USD"),
            InternetPackage("c", "Month", 4, 4, 30, "USD"),
        ]
        ranking = PackageRanker().rank(packages)
        self.assertEqual([item.package.name for item in ranking[0].ranked], ["Month", "Week", "Daily"])
        self.assertTrue(ranking[0].ranked[0].best_value)
        self.assertFalse(ranking[0].ranked[1].best_value)
        self.assertAlmostEqual(ranking[0].ranked[0].cost_per_gb, 1)

    def test_equal_costs_share_best_value(self):
        packages = [
            InternetPackage("a", "A", 10, 5, 7, "USD"),
            InternetPackage("b", "B", 20, 10, 30, "USD"),
        ]
        ranked = PackageRanker().rank(packages)[0].ranked
        self.assertTrue(all(item.best_value for item in ranked))

    def test_currencies_are_ranked_separately(self):
        packages = [
            InternetPackage("a", "Local", 5000, 5, 7, "ugx"),
            InternetPackage("b", "Dollar", 2, 1, 1, "USD"),
        ]
        groups = PackageRanker().rank(packages)
        self.assertEqual([group.currency for group in groups], ["UGX", "USD"])


if __name__ == "__main__":
    unittest.main()
