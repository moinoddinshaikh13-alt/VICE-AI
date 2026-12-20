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


    def test_work_mode_arranges_unique_chatgpt_and_vscode_windows(self):
        browser = FakeWindow("ChatGPT", width=900, height=700)
        vscode = FakeWindow("assignment - Visual Studio Code", width=1000, height=700)
        with patch.object(wl, "_monitor_work_areas", return_value=[self.monitor]), \
             patch.object(wl, "_windows_api", return_value=FakeAPI([browser, vscode])):
            result = wl.arrange_work_mode_windows()
        self.assertIn("arranged and verified", result)
        self.assertEqual(browser.left, 8)
        self.assertEqual(vscode.left, 968)
        self.assertEqual(browser.width, 944)
        self.assertEqual(vscode.width, 944)

    def test_work_mode_refuses_missing_or_ambiguous_targets_without_moving_windows(self):
        browser = FakeWindow("ChatGPT")
        with patch.object(wl, "_monitor_work_areas", return_value=[self.monitor]), \
             patch.object(wl, "_windows_api", return_value=FakeAPI([browser])):
            with self.assertRaisesRegex(LookupError, "Visual Studio Code window is not visible"):
                wl.arrange_work_mode_windows()
        self.assertEqual(browser.calls, [])
        vscode = FakeWindow("Visual Studio Code")
        with patch.object(wl, "_monitor_work_areas", return_value=[self.monitor]), \
             patch.object(wl, "_windows_api", return_value=FakeAPI([browser, vscode, FakeWindow("ChatGPT")])):
            with self.assertRaisesRegex(LookupError, "More than one ChatGPT"):
                wl.arrange_work_mode_windows()
        self.assertEqual(browser.calls, [])

    def test_work_mode_rolls_back_first_window_when_second_resize_fails(self):
        class FailingWindow(FakeWindow):
            def resizeTo(self, width, height):
                raise RuntimeError("simulated resize failure")
        browser = FakeWindow("ChatGPT", left=30, top=40, width=700, height=500)
        vscode = FailingWindow("Visual Studio Code", left=80, top=90, width=600, height=400)
        with patch.object(wl, "_monitor_work_areas", return_value=[self.monitor]), \
             patch.object(wl, "_windows_api", return_value=FakeAPI([browser, vscode])):
            with self.assertRaises(wl.WindowLayoutUnavailable):
                wl.arrange_work_mode_windows()
        self.assertEqual((browser.left, browser.top, browser.width, browser.height), (30, 40, 700, 500))

    def test_work_mode_snapshot_restores_exact_unique_windows(self):
        browser = FakeWindow("ChatGPT", left=30, top=40, width=700, height=500)
        vscode = FakeWindow("Visual Studio Code", left=80, top=90, width=600, height=400)
        api = FakeAPI([browser, vscode])
        with patch.object(wl, "_windows_api", return_value=api):
            snapshot = wl.capture_work_mode_layout()
            browser.moveTo(0, 0)
            browser.resizeTo(900, 800)
            vscode.moveTo(10, 10)
            vscode.resizeTo(900, 800)
            result = wl.restore_work_mode_layout(snapshot)
        self.assertIn("Restored the previous position of 2", result)
        self.assertEqual((browser.left, browser.top, browser.width, browser.height), (30, 40, 700, 500))
        self.assertEqual((vscode.left, vscode.top, vscode.width, vscode.height), (80, 90, 600, 400))

    def test_work_mode_restoration_prefers_original_hwnd_and_pid_after_title_changes(self):
        browser = FakeWindow("ChatGPT", left=30, top=40, width=700, height=500)
        vscode = FakeWindow("Visual Studio Code", left=80, top=90, width=600, height=400)
        browser._hWnd = 101
        vscode._hWnd = 202
        api = FakeAPI([browser, vscode])
        process_ids = {101: 1001, 202: 2002}
        with patch.object(wl, "_windows_api", return_value=api), patch.object(
            wl, "_window_process_id", side_effect=lambda window: process_ids.get(getattr(window, "_hWnd", None))
        ):
            snapshot = wl.capture_work_mode_layout()
            browser.title = "ChatGPT — new conversation"
            browser.moveTo(0, 0)
            browser.resizeTo(900, 800)
            result = wl.restore_work_mode_layout(snapshot)
        self.assertIn("Restored the previous position of 2", result)
        self.assertEqual((browser.left, browser.top, browser.width, browser.height), (30, 40, 700, 500))

    def test_empty_work_mode_snapshot_is_a_noop(self):
        with patch.object(wl, "_windows_api") as api:
            result = wl.restore_work_mode_layout({"windows": []})
        api.assert_not_called()
        self.assertIn("No previously open", result)

    def test_non_windows_monitor_listing_refused(self):
        with patch.object(wl.sys, "platform", "linux"):
            with self.assertRaises(wl.WindowLayoutUnavailable):
                wl.list_monitors()


if __name__ == "__main__":
    unittest.main()
