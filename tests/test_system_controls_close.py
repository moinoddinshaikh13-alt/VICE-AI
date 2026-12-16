import unittest
from types import SimpleNamespace
from unittest.mock import patch

from vice import system_controls


class _FakeBuffer:
    def __init__(self, size):
        self.value = ""
        self.size = size

    def __len__(self):
        return self.size


class _FakeUser32:
    def __init__(self, titles, *, alive_after_close=False):
        self.titles = list(titles)
        self.alive_after_close = alive_after_close
        self.posted = []
        self._alive_checks = 0

    def EnumWindows(self, callback, _lparam):
        for hwnd, _title in enumerate(self.titles, start=100):
            callback(hwnd, 0)
        return 1

    def IsWindowVisible(self, _hwnd):
        return 1

    def GetWindowTextLengthW(self, hwnd):
        return len(self.titles[hwnd - 100])

    def GetWindowTextW(self, hwnd, buffer, _length):
        buffer.value = self.titles[hwnd - 100]
        return len(buffer.value)

    def PostMessageW(self, hwnd, message, wparam, lparam):
        self.posted.append((hwnd, message, wparam, lparam))
        return 1

    def IsWindow(self, _hwnd):
        self._alive_checks += 1
        return bool(self.alive_after_close and self._alive_checks > 0)


class NativeCloseWindowTests(unittest.TestCase):
    def _native_api(self, user32):
        fake_ctypes = SimpleNamespace(
            WINFUNCTYPE=lambda *_args: (lambda callback: callback),
            create_unicode_buffer=lambda size: _FakeBuffer(size),
            get_last_error=lambda: 5,
        )
        fake_wintypes = SimpleNamespace(
            BOOL=int, HWND=int, LPARAM=int, UINT=int, WPARAM=int, LPWSTR=object
        )
        return fake_ctypes, fake_wintypes, user32

    def test_sends_wm_close_to_one_exact_visible_title(self):
        user32 = _FakeUser32(["Untitled - Notepad"])
        user32.IsWindow = lambda _hwnd: False
        with patch("vice.system_controls.sys.platform", "win32"), patch(
            "vice.system_controls._native_window_api",
            return_value=self._native_api(user32),
        ):
            result = system_controls._native_close_window("Untitled - Notepad")

        self.assertEqual(user32.posted, [(100, 0x0010, 0, 0)])
        self.assertIn("closed and verified", result)

    def test_duplicate_exact_titles_are_rejected_without_sending_close(self):
        user32 = _FakeUser32(["Untitled - Notepad", "Untitled - Notepad"])
        with patch("vice.system_controls.sys.platform", "win32"), patch(
            "vice.system_controls._native_window_api",
            return_value=self._native_api(user32),
        ):
            with self.assertRaisesRegex(RuntimeError, "not uniquely available"):
                system_controls._native_close_window("Untitled - Notepad")

        self.assertEqual(user32.posted, [])

    def test_window_that_remains_open_is_reported_unverified_without_force_kill(self):
        user32 = _FakeUser32(["Unsaved Document"])
        user32.IsWindow = lambda _hwnd: True
        with patch("vice.system_controls.sys.platform", "win32"), patch(
            "vice.system_controls._native_window_api",
            return_value=self._native_api(user32),
        ), patch("vice.system_controls.time.monotonic", side_effect=[0.0, 2.0]), patch(
            "vice.system_controls.time.sleep"
        ):
            with self.assertRaisesRegex(RuntimeError, "did not force-close it"):
                system_controls._native_close_window(
                    "Unsaved Document", verification_timeout=1.0
                )

        self.assertEqual(user32.posted, [(100, 0x0010, 0, 0)])


if __name__ == "__main__":
    unittest.main()
