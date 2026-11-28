import unittest
from unittest.mock import patch

from vice import window_layouts as wl


class FakeWindow:
    def __init__(self, title, left=0, top=0, width=800, height=600, minimized=False, maximized=False):
        self.title = title
        self.left = left
        self.top = top
        self.width = width
        self.height = height
        self.isMinimized = minimized
        self.isMaximized = maximized
        self.calls = []

    def restore(self):
        self.calls.append(("restore",))

    def moveTo(self, x, y):
        self.calls.append(("move", x, y))
        self.left, self.top = x, y

    def resizeTo(self, width, height):
        self.calls.append(("resize", width, height))
        self.width, self.height = width, height


class FakeAPI:
    def __init__(self, windows):
        self.windows = windows

    def getAllWindows(self):
        return self.windows


class WindowLayoutTests(unittest.TestCase):
    def setUp(self):
        self.monitor = {"left": 0, "top": 0, "width": 1920, "height": 1080, "primary": True}

    def test_layout_rects_are_inside_work_area(self):
        for layout in ("left", "right", "top-left", "top-right", "bottom-left", "bottom-right", "center"):
            x, y, width, height = wl._layout_rect(layout, self.monitor)
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(y, 0)
            self.assertGreater(width, 0)
            self.assertGreater(height, 0)
            self.assertLessEqual(x + width, 1920)
            self.assertLessEqual(y + height, 1080)

    def test_unknown_layout_rejected(self):
        with self.assertRaises(ValueError):
            wl._layout_rect("full-screen-shell", self.monitor)

    def test_exactly_one_matching_window_is_required(self):
        window = FakeWindow("Browser")
        with patch.object(wl, "_monitor_work_areas", return_value=[self.monitor]), \
             patch.object(wl, "_windows_api", return_value=FakeAPI([window, FakeWindow("Browser")])):
            with self.assertRaisesRegex(LookupError, "More than one"):
                wl.apply_window_layout("Browser", "left", 1)

    def test_no_matching_window_is_rejected(self):
        with patch.object(wl, "_monitor_work_areas", return_value=[self.monitor]), \
             patch.object(wl, "_windows_api", return_value=FakeAPI([])):
            with self.assertRaisesRegex(LookupError, "No visible"):
                wl.apply_window_layout("Browser", "left", 1)

    def test_valid_layout_moves_and_resizes_exact_window(self):
        window = FakeWindow("Browser", minimized=True)
        with patch.object(wl, "_monitor_work_areas", return_value=[self.monitor]), \
             patch.object(wl, "_windows_api", return_value=FakeAPI([window])):
            result = wl.apply_window_layout("Browser", "right", 1)
        self.assertIn("Window layout requested: right", result)
        self.assertEqual(window.calls[0], ("restore",))
        self.assertEqual(window.calls[1][0], "move")
        self.assertEqual(window.calls[2][0], "resize")

    def test_monitor_index_is_validated(self):
        with patch.object(wl, "_monitor_work_areas", return_value=[self.monitor]), \
             patch.object(wl, "_windows_api", return_value=FakeAPI([FakeWindow("Browser")])):
            with self.assertRaisesRegex(ValueError, "Monitor number"):
                wl.apply_window_layout("Browser", "left", 2)

    def test_control_characters_in_title_rejected(self):
        with self.assertRaises(ValueError):
            wl.apply_window_layout("Browser\nInjected", "left", 1)

    def test_non_windows_monitor_listing_refused(self):
        with patch.object(wl.sys, "platform", "linux"):
            with self.assertRaises(wl.WindowLayoutUnavailable):
                wl.list_monitors()


if __name__ == "__main__":
    unittest.main()
