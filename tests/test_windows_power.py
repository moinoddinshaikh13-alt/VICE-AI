import unittest
from unittest.mock import Mock, patch

from vice import windows_power


class WindowsPowerBroadcastTests(unittest.TestCase):
    def test_classifies_only_suspend_and_resume_power_broadcasts(self):
        self.assertEqual(
            windows_power.classify_power_broadcast(
                windows_power.WM_POWERBROADCAST,
                windows_power.PBT_APMSUSPEND,
            ),
            "suspend",
        )
        for event in windows_power._RESUME_EVENTS:
            with self.subTest(event=event):
                self.assertEqual(
                    windows_power.classify_power_broadcast(
                        windows_power.WM_POWERBROADCAST, event
                    ),
                    "resume",
                )

    def test_ignores_unrelated_messages_and_power_events(self):
        self.assertIsNone(windows_power.classify_power_broadcast(0x0010, 0x0004))
        self.assertIsNone(
            windows_power.classify_power_broadcast(
                windows_power.WM_POWERBROADCAST, 0x0042
            )
        )

    def test_monitor_is_not_installed_on_non_windows(self):
        application = Mock()
        with patch.object(windows_power.os, "name", "posix"):
            self.assertIsNone(windows_power.install_windows_power_monitor(application))
        application.installNativeEventFilter.assert_not_called()


if __name__ == "__main__":
    unittest.main()
