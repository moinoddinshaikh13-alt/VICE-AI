import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from vice import database


class BatteryHistoryPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "vice.db"
        self.path_patch = patch.object(database, "database_path", return_value=self.db_path)
        self.encryption_patch = patch.object(database, "database_encryption_enabled", return_value=False)
        self.path_patch.start()
        self.encryption_patch.start()
        database.initialize()
        self.now = datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)

    def tearDown(self):
        self.encryption_patch.stop()
        self.path_patch.stop()
        self.temp.cleanup()

    def test_samples_are_throttled_for_same_power_state(self):
        self.assertTrue(database.record_battery_sample(80, False, self.now))
        self.assertFalse(database.record_battery_sample(79, False, self.now + timedelta(minutes=1)))
        self.assertTrue(database.record_battery_sample(79, False, self.now + timedelta(minutes=5)))
        samples = database.battery_samples()
        self.assertEqual(len(samples), 2)
        self.assertEqual(samples[0]["percent"], 79.0)

    def test_power_state_transition_is_recorded_immediately(self):
        self.assertTrue(database.record_battery_sample(80, False, self.now))
        self.assertTrue(database.record_battery_sample(80, True, self.now + timedelta(seconds=30)))
        self.assertEqual(len(database.battery_samples()), 2)

    def test_invalid_battery_samples_are_rejected(self):
        for value in (-1, 101, float("nan"), float("inf"), "not-a-number"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    database.record_battery_sample(value, False, self.now)
        with self.assertRaises(ValueError):
            database.record_battery_sample(50, "plugged", self.now)

    def test_history_is_visible_in_inventory_and_user_deletable(self):
        database.record_battery_sample(65, False, self.now)
        inventory = database.data_inventory()
        self.assertEqual(inventory["tables"]["battery_samples"], 1)
        deleted = database.delete_data("device-history")
        self.assertEqual(deleted["battery_samples"], 1)
        self.assertEqual(database.battery_samples(), [])


if __name__ == "__main__":
    unittest.main()
