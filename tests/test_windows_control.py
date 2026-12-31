import unittest
from unittest.mock import Mock, patch

from vice.windows_control import (
    ALLOWED_HOTKEYS, _require_active_window, active_window_identity,
)


class WindowsControlPolicyTests(unittest.TestCase):
    def test_media_virtual_keys_are_allowlisted(self):
        from vice.windows_control import _media_virtual_key, parse_media_command
        self.assertEqual(_media_virtual_key("play_pause"), 0xB3)
        self.assertEqual(_media_virtual_key("volume_up"), 0xAF)
        with self.assertRaises(ValueError):
            _media_virtual_key("launch_calculator")
        self.assertEqual(parse_media_command("pause music"), "play_pause")
        self.assertEqual(parse_media_command("pause"), "play_pause")
        self.assertEqual(parse_media_command("VICE, pause music"), "play_pause")
        self.assertEqual(parse_media_command("next track"), "next_track")
        self.assertEqual(parse_media_command("previous song"), "previous_track")
        self.assertEqual(parse_media_command("volume down"), "volume_down")
        self.assertEqual(parse_media_command("turn up volume"), "volume_up")
        self.assertEqual(parse_media_command("turn volume down"), "volume_down")
        self.assertIsNone(parse_media_command("next"))
        self.assertIsNone(parse_media_command("toggle the window"))
        self.assertIsNone(parse_media_command("explain how media keys work"))

    def test_send_media_key_fails_closed_off_windows(self):
        from vice.windows_control import send_media_key
        with patch("vice.windows_control.sys.platform", "linux"):
            with self.assertRaisesRegex(Exception, "only on Windows"):
                send_media_key("play_pause")

    def test_enter_is_the_only_new_single_key_shortcut(self):
        from vice.windows_control import ALLOWED_HOTKEYS
        self.assertIn(("enter",), ALLOWED_HOTKEYS)
        self.assertNotIn(("delete",), ALLOWED_HOTKEYS)

    def test_shortcut_allowlist_is_bounded(self):
        self.assertIn(("ctrl", "c"), ALLOWED_HOTKEYS)
        self.assertIn(("alt", "tab"), ALLOWED_HOTKEYS)
        self.assertNotIn(("ctrl", "alt", "delete"), ALLOWED_HOTKEYS)

    def test_identity_unavailable_off_windows(self):
        with patch("vice.windows_control.sys.platform", "linux"):
            self.assertIsNone(active_window_identity())

    def test_exact_title_handle_and_pid_must_match(self):
        identity = {"title": "Untitled - Notepad", "hwnd": 100, "pid": 200}
        with patch("vice.windows_control.active_window_identity", return_value=identity):
            self.assertEqual(
                _require_active_window("Untitled - Notepad", timeout_seconds=0, expected_hwnd=100, expected_pid=200),
                "Untitled - Notepad",
            )

    def test_same_title_but_different_window_handle_is_rejected(self):
        identity = {"title": "Untitled - Notepad", "hwnd": 101, "pid": 200}
        with patch("vice.windows_control.active_window_identity", return_value=identity):
            with patch("vice.windows_control.time.monotonic", side_effect=[0, 1]):
                with self.assertRaisesRegex(PermissionError, "exact approved"):
                    _require_active_window(
                        "Untitled - Notepad", timeout_seconds=0,
                        expected_hwnd=100, expected_pid=200
                    )

    def test_same_title_but_different_process_is_rejected(self):
        identity = {"title": "Untitled - Notepad", "hwnd": 100, "pid": 201}
        with patch("vice.windows_control.active_window_identity", return_value=identity):
            with patch("vice.windows_control.time.monotonic", side_effect=[0, 1]):
                with self.assertRaises(PermissionError):
                    _require_active_window(
                        "Untitled - Notepad", timeout_seconds=0,
                        expected_hwnd=100, expected_pid=200
                    )

    def test_partial_window_identity_is_rejected(self):
        with self.assertRaises(ValueError):
            _require_active_window("Notepad", expected_hwnd=100)

    def _native_user32(self, cursor=(100, 100)):
        user32 = Mock()
        def get_cursor(pointer):
            pointer._obj.x, pointer._obj.y = cursor
            return 1
        user32.GetCursorPos.side_effect = get_cursor
        user32.GetSystemMetrics.side_effect = lambda metric: {
            76: 0, 77: 0, 78: 1920, 79: 1080,
        }[metric]
        user32.SendInput.side_effect = lambda count, _events, _size: count
        return user32

    def test_type_text_uses_native_unicode_input_without_pyautogui(self):
        import ctypes
        user32 = self._native_user32()
        with patch("vice.windows_control.sys.platform", "win32"), patch(
            "vice.windows_control._require_active_window", return_value="Notepad"
        ), patch("ctypes.WinDLL", return_value=user32, create=True):
            from vice.windows_control import type_text
            result = type_text("Hi🙂", "Notepad")
        self.assertIn("3 characters", result)
        self.assertEqual(user32.SendInput.call_args.args[0], 8)
        events = user32.SendInput.call_args.args[1]
        self.assertEqual([events[i].union.ki.dwFlags for i in range(8)], [4, 6, 4, 6, 4, 6, 4, 6])
        self.assertEqual(events[4].union.ki.wScan, 0xD83D)
        self.assertEqual(events[6].union.ki.wScan, 0xDE42)

    def test_press_hotkey_uses_only_native_allowlisted_virtual_keys(self):
        import ctypes
        user32 = self._native_user32()
        with patch("vice.windows_control.sys.platform", "win32"), patch(
            "vice.windows_control._require_active_window", return_value="Notepad"
        ), patch("ctypes.WinDLL", return_value=user32, create=True):
            from vice.windows_control import press_hotkey
            result = press_hotkey(("ctrl", "s"), "Notepad")
        self.assertIn("ctrl+s", result)
        events = user32.SendInput.call_args.args[1]
        self.assertEqual(user32.SendInput.call_args.args[0], 4)
        self.assertEqual([events[i].union.ki.wVk for i in range(4)], [0x11, 0x53, 0x53, 0x11])
        self.assertEqual([events[i].union.ki.dwFlags for i in range(4)], [0, 0, 2, 2])

    def test_native_keyboard_failsafe_blocks_input_at_screen_corner(self):
        import ctypes
        user32 = self._native_user32(cursor=(0, 0))
        with patch("vice.windows_control.sys.platform", "win32"), patch(
            "vice.windows_control._require_active_window", return_value="Notepad"
        ), patch("ctypes.WinDLL", return_value=user32, create=True):
            from vice.windows_control import type_text
            with self.assertRaisesRegex(Exception, "fail-safe"):
                type_text("stop", "Notepad")
        user32.SendInput.assert_not_called()


if __name__ == "__main__":
    unittest.main()
