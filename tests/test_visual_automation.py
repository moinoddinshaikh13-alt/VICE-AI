import unittest
from unittest.mock import Mock, patch

from vice import visual_automation


class FakeImage:
    def __init__(self, size=(800, 600)):
        self.size = size
        self.close = Mock()


class VisualAutomationTests(unittest.TestCase):
    RECT = (100, 200, 800, 600)
    IDENTITY = {"title": "Notepad", "hwnd": 100, "pid": 200}

    def _data(self, words, *, confidence=None, positions=None, lines=None):
        count = len(words)
        confidence = confidence or [95] * count
        positions = positions or [(20 + index * 50, 30, 40, 20) for index in range(count)]
        lines = lines or [1] * count
        return {
            "text": list(words),
            "conf": [str(value) for value in confidence],
            "left": [value[0] for value in positions],
            "top": [value[1] for value in positions],
            "width": [value[2] for value in positions],
            "height": [value[3] for value in positions],
            "block_num": [1] * count,
            "par_num": [1] * count,
            "line_num": list(lines),
        }

    def _providers(self, data, *, identities=None, rects=None, image=None):
        image = image or FakeImage()
        stack = [
            patch("vice.visual_automation.sys.platform", "win32"),
            patch("vice.windows_control.active_window_identity",
                  side_effect=identities or [self.IDENTITY, self.IDENTITY]),
            patch("vice.visual_automation.active_window_client_rect",
                  side_effect=rects or [self.RECT, self.RECT]),
            patch("vice.visual_automation._capture_client_image", return_value=image),
            patch("vice.visual_automation._ocr_words", return_value=data),
        ]
        return stack, image

    def test_requires_explicit_approval(self):
        with self.assertRaisesRegex(PermissionError, "explicit approval"):
            visual_automation.click_exact_text_in_foreground_window("Notepad", 100, 200, "Save")

    def test_fails_closed_off_windows(self):
        with patch("vice.visual_automation.sys.platform", "linux"):
            with self.assertRaisesRegex(visual_automation.VisualAutomationUnavailable, "only on Windows"):
                visual_automation.click_exact_text_in_foreground_window(
                    "Notepad", 100, 200, "Save", approved=True,
                )

    def test_clicks_center_of_unique_exact_local_ocr_match(self):
        stack, image = self._providers(self._data(["Save"]))
        event = Mock()
        event.is_set.return_value = False
        with patch("vice.visual_automation._click_point") as click:
            with stack[0], stack[1], stack[2], stack[3] as capture, stack[4]:
                result = visual_automation.click_exact_text_in_foreground_window(
                    "Notepad", 100, 200, "Save", approved=True, cancel_event=event,
                )
        capture.assert_called_once_with(self.RECT)
        click.assert_called_once_with(140, 240)
        image.close.assert_called_once()
        event.mark_side_effect_started.assert_called_once()
        self.assertEqual(result["status"], "accepted_unverified")
        self.assertIn("outcome remains unverified", result["message"])

    def test_verifies_new_expected_text_after_unique_visual_click(self):
        before = self._data(["Save"])
        after = self._data(["Saved"])
        images = [FakeImage(), FakeImage()]
        identities = [self.IDENTITY] * 4
        rects = [self.RECT] * 4
        stack, _ = self._providers(before, identities=identities, rects=rects)
        event = Mock()
        event.is_set.return_value = False
        with patch("vice.visual_automation._capture_client_image", side_effect=images) as capture, patch(
            "vice.visual_automation._ocr_words", side_effect=[before, after]
        ), patch("vice.visual_automation._click_point") as click:
            with stack[0], stack[1], stack[2]:
                result = visual_automation.click_exact_text_in_foreground_window(
                    "Notepad", 100, 200, "Save", expected_text="Saved",
                    approved=True, cancel_event=event,
                )
        self.assertEqual(result["status"], "completed_verified")
        self.assertIn("visual postcondition was verified", result["message"])
        self.assertEqual(capture.call_count, 2)
        click.assert_called_once_with(140, 240)
        for image in images:
            image.close.assert_called_once()
        event.mark_side_effect_started.assert_called_once()

    def test_visual_postcondition_already_visible_before_click_is_not_claimed_verified(self):
        before = self._data(["Save", "Saved"], positions=[(20, 30, 40, 20), (80, 30, 45, 20)])
        stack, _ = self._providers(before)
        with patch("vice.visual_automation._click_point"):
            with stack[0], stack[1], stack[2], stack[3] as capture, stack[4]:
                result = visual_automation.click_exact_text_in_foreground_window(
                    "Notepad", 100, 200, "Save", expected_text="Saved", approved=True,
                )
        self.assertEqual(result["status"], "accepted_unverified")
        capture.assert_called_once_with(self.RECT)

    def test_rejects_ambiguous_text_without_clicking(self):
        data = self._data(
            ["Save", "Save"],
            positions=[(10, 20, 30, 15), (50, 60, 30, 15)],
            lines=[1, 2],
        )
        stack, _ = self._providers(data)
        with patch("vice.visual_automation._click_point") as click:
            with stack[0], stack[1], stack[2], stack[3], stack[4]:
                with self.assertRaisesRegex(PermissionError, "more than once"):
                    visual_automation.click_exact_text_in_foreground_window(
                        "Notepad", 100, 200, "Save", approved=True,
                    )
        click.assert_not_called()

    def test_rejects_low_confidence_or_non_exact_text(self):
        for data in (self._data(["Save"], confidence=[20]), self._data(["SaveAs"])):
            stack, _ = self._providers(data)
            with patch("vice.visual_automation._click_point") as click:
                with stack[0], stack[1], stack[2], stack[3], stack[4]:
                    with self.assertRaisesRegex(PermissionError, "not found"):
                        visual_automation.click_exact_text_in_foreground_window(
                            "Notepad", 100, 200, "Save", approved=True,
                        )
            click.assert_not_called()

    def test_rejects_foreground_identity_change_after_ocr(self):
        other = {"title": "Notepad", "hwnd": 101, "pid": 201}
        stack, _ = self._providers(self._data(["Save"]), identities=[self.IDENTITY, other])
        with patch("vice.visual_automation._click_point") as click:
            with stack[0], stack[1], stack[2], stack[3], stack[4]:
                with self.assertRaisesRegex(PermissionError, "changed during visual inspection"):
                    visual_automation.click_exact_text_in_foreground_window(
                        "Notepad", 100, 200, "Save", approved=True,
                    )
        click.assert_not_called()

    def test_cancellation_after_ocr_prevents_mouse_input(self):
        stack, _ = self._providers(self._data(["Save"]))
        event = Mock()
        event.is_set.side_effect = [False, True]
        with patch("vice.visual_automation._click_point") as click:
            with stack[0], stack[1], stack[2], stack[3], stack[4]:
                with self.assertRaisesRegex(InterruptedError, "cancelled before mouse input"):
                    visual_automation.click_exact_text_in_foreground_window(
                        "Notepad", 100, 200, "Save", approved=True, cancel_event=event,
                    )
        click.assert_not_called()
        event.mark_side_effect_started.assert_not_called()

    def test_missing_tesseract_engine_fails_closed_before_ocr(self):
        with patch(
            "vice.visual_automation._tesseract_binary_available", return_value=False
        ):
            with self.assertRaisesRegex(visual_automation.VisualAutomationUnavailable, "Tesseract OCR engine"):
                visual_automation._ocr_words(FakeImage())

    def test_native_click_sends_exactly_one_left_button_pair(self):
        import ctypes
        user32 = Mock()
        def get_cursor(pointer):
            pointer._obj.x = 100
            pointer._obj.y = 100
            return 1
        user32.GetCursorPos.side_effect = get_cursor
        user32.GetSystemMetrics.side_effect = lambda metric: {
            76: 0, 77: 0, 78: 1920, 79: 1080,
        }[metric]
        user32.SetCursorPos.return_value = 1
        user32.SendInput.side_effect = lambda count, _inputs, _size: count
        with patch("vice.visual_automation.sys.platform", "win32"), patch(
            "ctypes.WinDLL", return_value=user32, create=True
        ):
            visual_automation._click_point(450, 320)
        user32.SetCursorPos.assert_called_once_with(450, 320)
        sent = user32.SendInput.call_args.args[1]
        self.assertEqual(user32.SendInput.call_args.args[0], 2)
        self.assertEqual(sent[0].mi.dwFlags, 0x0002)
        self.assertEqual(sent[1].mi.dwFlags, 0x0004)

    def test_native_click_corner_failsafe_blocks_input(self):
        import ctypes
        user32 = Mock()
        def get_cursor(pointer):
            pointer._obj.x = 0
            pointer._obj.y = 0
            return 1
        user32.GetCursorPos.side_effect = get_cursor
        user32.GetSystemMetrics.side_effect = lambda metric: {
            76: 0, 77: 0, 78: 1920, 79: 1080,
        }[metric]
        with patch("vice.visual_automation.sys.platform", "win32"), patch(
            "ctypes.WinDLL", return_value=user32, create=True
        ):
            with self.assertRaisesRegex(visual_automation.VisualAutomationUnavailable, "fail-safe"):
                visual_automation._click_point(450, 320)
        user32.SetCursorPos.assert_not_called()
        user32.SendInput.assert_not_called()

    def test_rejects_capture_dimensions_that_do_not_match_window(self):
        image = FakeImage(size=(10, 10))
        stack, _ = self._providers(self._data(["Save"]), image=image)
        with patch("vice.visual_automation._click_point") as click:
            with stack[0], stack[1], stack[2], stack[3], stack[4]:
                with self.assertRaisesRegex(visual_automation.VisualAutomationUnavailable, "dimensions"):
                    visual_automation.click_exact_text_in_foreground_window(
                        "Notepad", 100, 200, "Save", approved=True,
                    )
        click.assert_not_called()
        image.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
