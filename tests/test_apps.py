import unittest
from unittest.mock import patch

from vice.apps import verify_process_launch


class VerifyProcessLaunchTests(unittest.TestCase):
    def test_reports_immediate_process_exit(self):
        class ExitedProcess:
            def poll(self):
                return 1

        self.assertFalse(verify_process_launch(ExitedProcess(), wait_seconds=0.8))

    def test_waits_for_startup_window_before_reporting_running(self):
        class RunningProcess:
            def poll(self):
                return None

        with patch("vice.apps.time.monotonic", side_effect=[0.0, 0.05, 0.1, 0.15, 0.2]), patch(
            "vice.apps.time.sleep"
        ) as sleep:
            self.assertTrue(verify_process_launch(RunningProcess(), wait_seconds=0.2))
        self.assertEqual(sleep.call_count, 3)

    def test_detects_process_that_exits_during_startup_window(self):
        class ShortLivedProcess:
            def __init__(self):
                self.calls = 0

            def poll(self):
                self.calls += 1
                return None if self.calls == 1 else 0

        with patch("vice.apps.time.monotonic", side_effect=[0.0, 0.05]), patch(
            "vice.apps.time.sleep"
        ):
            self.assertFalse(verify_process_launch(ShortLivedProcess(), wait_seconds=0.8))

    def test_shortcut_launch_without_process_is_unverified(self):
        self.assertIsNone(verify_process_launch(None))

    def test_zero_timeout_checks_process_without_waiting(self):
        class RunningProcess:
            def poll(self):
                return None

        self.assertTrue(verify_process_launch(RunningProcess(), wait_seconds=0))


if __name__ == "__main__":
    unittest.main()
