import unittest
from types import SimpleNamespace

from vice.system_intelligence import _battery_remaining_text


class BatteryEstimateTests(unittest.TestCase):
    def setUp(self):
        self.psutil = SimpleNamespace(POWER_TIME_UNKNOWN=-1, POWER_TIME_UNLIMITED=-2)

    def test_valid_remaining_seconds_are_formatted(self):
        self.assertEqual(_battery_remaining_text(3661, self.psutil), "0d 1h 1m")

    def test_unknown_and_unlimited_values_are_not_formatted_as_days(self):
        for value in (-1, -2, None):
            with self.subTest(value=value):
                self.assertIn("unknown", _battery_remaining_text(value, self.psutil))

    def test_implausibly_large_windows_value_is_reported_as_unknown(self):
        self.assertIn("unknown", _battery_remaining_text(4_294_967_000, self.psutil))
        self.assertIn("unknown", _battery_remaining_text(8 * 24 * 60 * 60, self.psutil))

    def test_zero_and_negative_values_are_reported_as_unknown(self):
        self.assertIn("unknown", _battery_remaining_text(0, self.psutil))
        self.assertIn("unknown", _battery_remaining_text(-20, self.psutil))


    def test_historical_discharge_rate(self):
        from datetime import datetime, timedelta, timezone
        from vice.system_intelligence import calculate_battery_rate
        start = datetime(2026, 12, 2, tzinfo=timezone.utc)
        samples = [
            {"sampled_at": (start + timedelta(hours=2)).isoformat(), "percent": 76, "power_plugged": False},
            {"sampled_at": start.isoformat(), "percent": 80, "power_plugged": False},
        ]
        self.assertAlmostEqual(calculate_battery_rate(samples, False), 2.0)

    def test_historical_charge_rate(self):
        from datetime import datetime, timedelta, timezone
        from vice.system_intelligence import calculate_battery_rate
        start = datetime(2026, 12, 2, tzinfo=timezone.utc)
        samples = [
            {"sampled_at": (start + timedelta(hours=1)).isoformat(), "percent": 55, "power_plugged": True},
            {"sampled_at": start.isoformat(), "percent": 50, "power_plugged": True},
        ]
        self.assertAlmostEqual(calculate_battery_rate(samples, True), 5.0)

    def test_battery_rate_requires_same_power_state_and_sufficient_interval(self):
        from datetime import datetime, timedelta, timezone
        from vice.system_intelligence import calculate_battery_rate
        start = datetime(2026, 12, 2, tzinfo=timezone.utc)
        recent = [
            {"sampled_at": (start + timedelta(minutes=2)).isoformat(), "percent": 79, "power_plugged": False},
            {"sampled_at": start.isoformat(), "percent": 80, "power_plugged": False},
        ]
        self.assertIsNone(calculate_battery_rate(recent, False))
        switched = [
            {"sampled_at": (start + timedelta(hours=1)).isoformat(), "percent": 80, "power_plugged": True},
            {"sampled_at": start.isoformat(), "percent": 90, "power_plugged": False},
        ]
        self.assertIsNone(calculate_battery_rate(switched, True))

if __name__ == "__main__":
    unittest.main()
