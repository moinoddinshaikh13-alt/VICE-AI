import unittest

from scripts.wakeword_live_acceptance import activation_latency_ms


class WakeWordLiveAcceptanceTests(unittest.TestCase):
    def test_activation_latency_uses_monotonic_timestamps(self):
        self.assertAlmostEqual(activation_latency_ms(10.0, 10.275), 275.0, places=5)

    def test_latency_is_unavailable_without_both_timestamps(self):
        self.assertIsNone(activation_latency_ms(None, 10.0))
        self.assertIsNone(activation_latency_ms(10.0, None))

    def test_negative_clock_delta_is_clamped(self):
        self.assertEqual(activation_latency_ms(10.0, 9.0), 0.0)


if __name__ == "__main__":
    unittest.main()
