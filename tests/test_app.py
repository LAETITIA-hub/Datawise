"""Tests for the DataWise pages."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import app as web
from datawise.store import DataStore


class WebsiteTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        web.store = DataStore(Path(self.temporary.name) / "store.json")
        web.app.config["TESTING"] = True
        self.client = web.app.test_client()

    def tearDown(self):
        self.temporary.cleanup()

    def test_usage_check_shows_the_worked_example(self):
        response = self.client.post(
            "/",
            data={
                "initial_gb": "10",
                "remaining_gb": "4",
                "time_elapsed": "6",
                "threshold_percent": "80",
            },
            follow_redirects=True,
        )
        page = response.get_data(as_text=True)
        self.assertIn("60%", page)
        self.assertIn("4 days", page)
        self.assertIn("4 GB remaining", page)
        self.assertNotIn("Warning:", page)

    def test_high_usage_shows_a_warning(self):
        response = self.client.post(
            "/",
            data={
                "initial_gb": "10",
                "remaining_gb": "1",
                "time_elapsed": "5",
                "threshold_percent": "80",
            },
            follow_redirects=True,
        )
        self.assertIn("Warning:", response.get_data(as_text=True))

    def test_zero_usage_states_that_the_estimate_is_unavailable(self):
        response = self.client.post(
            "/",
            data={
                "initial_gb": "5",
                "remaining_gb": "5",
                "time_elapsed": "2",
                "threshold_percent": "80",
            },
            follow_redirects=True,
        )
        self.assertIn(
            "insufficient usage information to calculate the estimated time",
            response.get_data(as_text=True),
        )

    def test_packages_are_ordered_by_cost_per_gb(self):
        self.client.post(
            "/compare",
            data={"name": "Pricey", "price": "10", "size_gb": "2", "validity_days": "1", "currency": "USD"},
        )
        response = self.client.post(
            "/compare",
            data={"name": "Saver", "price": "4", "size_gb": "4", "validity_days": "30", "currency": "USD"},
            follow_redirects=True,
        )
        page = response.get_data(as_text=True)
        ranked = page.split("Ranked by cost per GB", 1)[1]
        self.assertLess(ranked.index("Saver"), ranked.index("Pricey"))
        self.assertIn("Best value", page)
        self.assertIn("30 day validity", page)
        self.assertIn("1 per GB", page)

    def test_saved_bundle_uses_the_latest_reading(self):
        self.client.post(
            "/bundles",
            data={
                "name": "Campus",
                "initial_gb": "10",
                "started_on": "2026-12-01",
                "threshold_percent": "80",
                "validity_days": "30",
                "price": "",
                "currency": "USD",
                "remaining_gb": "2",
                "recorded_on": "2026-12-11",
            },
            follow_redirects=True,
        )
        page = self.client.get("/").get_data(as_text=True)
        self.assertIn("Campus", page)
        self.assertIn("80%", page)
        self.assertIn("Warning:", page)

    def test_about_page_lists_the_formulas(self):
        page = self.client.get("/about").get_data(as_text=True)
        self.assertIn("Cost per GB", page)
        self.assertIn("initial data", page)


if __name__ == "__main__":
    unittest.main()
