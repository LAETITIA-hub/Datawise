"""Tests for saving bundles and packages on disk."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from datawise.models import InternetBundle, InternetPackage, UsageReading
from datawise.store import DataStore


class DataStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.store = DataStore(Path(self.temporary.name) / "store.json")

    def tearDown(self):
        self.temporary.cleanup()

    def test_bundle_round_trip_keeps_readings(self):
        bundle = InternetBundle(
            id="abc12345",
            name="Evening",
            initial_gb=8,
            started_on="2026-12-02",
            threshold_percent=75,
            validity_days=14,
            price=12,
            currency="USD",
            readings=[UsageReading("read1234", "2026-12-04", 5)],
        )
        self.store.save_bundle(bundle)
        loaded = self.store.get_bundle("abc12345")
        self.assertEqual(loaded.name, "Evening")
        self.assertEqual(loaded.readings[0].remaining_gb, 5)
        self.assertTrue(self.store.delete_bundle("abc12345"))
        self.assertIsNone(self.store.get_bundle("abc12345"))

    def test_packages_can_be_cleared(self):
        self.store.save_package(InternetPackage("pkg12345", "Week", 5, 4, 7, "USD"))
        self.assertEqual(len(self.store.list_packages()), 1)
        self.store.clear_packages()
        self.assertEqual(self.store.list_packages(), [])


if __name__ == "__main__":
    unittest.main()
