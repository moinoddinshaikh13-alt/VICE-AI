import sys
import types
import unittest
from unittest.mock import patch

from vice.system_controls import window_action, set_brightness


class FakeWindow:
    def __init__(self, title="Test Window", handle=100):
        self.title = title
        self._hWnd = handle
        self.isMinimized = False
        self.isMaximized = False
        self.active = False

    def minimize(self):
        self.isMinimized = True

    def maximize(self):
        self.isMaximized = True

    def restore(self):
        self.isMinimized = False
        self.isMaximized = False

    def activate(self):
        self.active = True


class SystemControlPostconditionTests(unittest.TestCase):
    def setUp(self):
        self.window = FakeWindow()
        self.pygetwindow = types.SimpleNamespace(
            getAllWindows=lambda: [self.window],
            getActiveWindow=lambda: self.window if self.window.active else None,
        )
        # These fake pygetwindow tests exercise the non-Windows adapter.
        # Windows has a separate native Win32 implementation and routing test.
        self.platform = patch("vice.system_controls.sys.platform", "linux")
        self.platform.start()
        self.addCleanup(self.platform.stop)
        self.modules = patch.dict(sys.modules, {"pygetwindow": self.pygetwindow})
        self.modules.start()
        self.addCleanup(self.modules.stop)

    def test_minimize_is_reported_only_after_state_readback(self):
        result = window_action("minimize", "Test Window", verification_timeout=0)
        self.assertIn("verified", result)
        self.assertTrue(self.window.isMinimized)

    def test_maximize_without_state_change_is_not_reported_as_success(self):
        self.window.maximize = lambda: None
        with self.assertRaisesRegex(RuntimeError, "could not verify"):
            window_action("maximize", "Test Window", verification_timeout=0)

    def test_activate_is_verified_against_foreground_window_handle(self):
        result = window_action("activate", "Test Window", verification_timeout=0)
        self.assertIn("verified", result)

    def test_duplicate_exact_titles_are_rejected(self):
        duplicate = FakeWindow("Test Window", handle=101)
        self.pygetwindow.getAllWindows = lambda: [self.window, duplicate]
        with self.assertRaisesRegex(RuntimeError, "not uniquely available"):
            window_action("minimize", "Test Window", verification_timeout=0)
        self.assertFalse(self.window.isMinimized)

    def test_brightness_without_readback_is_not_reported_as_success(self):
        fake_sbc = types.SimpleNamespace(
            set_brightness=lambda value, display=0: None,
            get_brightness=lambda display=0: [],
        )
        with patch.dict(sys.modules, {"screen_brightness_control": fake_sbc}):
            with self.assertRaisesRegex(RuntimeError, "could not read back"):
                set_brightness(50)

    def test_windows_uses_native_window_api_without_pygetwindow(self):
        expected = "Window action 'restore' verified for: Windows Settings"
        with patch("vice.system_controls.sys.platform", "win32"), patch(
            "vice.system_controls._native_window_action", return_value=expected
        ) as native:
            result = window_action("restore", "Windows Settings", verification_timeout=1.5)
        self.assertEqual(result, expected)
        native.assert_called_once_with("restore", "Windows Settings", 1.5)

    def test_empty_window_title_is_rejected_before_platform_calls(self):
        with self.assertRaisesRegex(ValueError, "non-empty"):
            window_action("activate", "  ")


if __name__ == "__main__":
    unittest.main()
