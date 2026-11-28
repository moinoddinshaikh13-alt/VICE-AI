import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from vice.windows_notifications import show_windows_toast


class WindowsNotificationTests(unittest.TestCase):
    def test_non_windows_returns_false(self):
        with patch("vice.windows_notifications.sys.platform", "linux"):
            self.assertFalse(show_windows_toast("Title", "Message"))

    def test_empty_content_returns_false(self):
        with patch("vice.windows_notifications.sys.platform", "win32"):
            self.assertFalse(show_windows_toast("", "Message"))

    def test_missing_optional_package_returns_false(self):
        with patch("vice.windows_notifications.sys.platform", "win32"), \
             patch.dict(sys.modules, {"winotify": None}):
            self.assertFalse(show_windows_toast("Title", "Message"))

    def test_windows_toast_uses_bounded_title_and_message(self):
        notification = Mock()
        fake = SimpleNamespace(Notification=Mock(return_value=notification))
        with patch("vice.windows_notifications.sys.platform", "win32"), \
             patch.dict(sys.modules, {"winotify": fake}):
            result = show_windows_toast("T" * 200, "M" * 800)
        self.assertTrue(result)
        kwargs = fake.Notification.call_args.kwargs
        self.assertEqual(kwargs["app_id"], "VICE AI")
        self.assertEqual(len(kwargs["title"]), 120)
        self.assertEqual(len(kwargs["msg"]), 500)
        notification.show.assert_called_once()


if __name__ == "__main__":
    unittest.main()
