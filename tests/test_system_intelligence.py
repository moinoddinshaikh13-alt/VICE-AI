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


if __name__ == "__main__":
    unittest.main()
