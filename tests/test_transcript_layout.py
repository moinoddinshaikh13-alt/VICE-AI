from pathlib import Path
import unittest

from vice.jarvis_ui import _fit_text_widget_height


ROOT = Path(__file__).resolve().parents[1]


class FakeText:
    def __init__(self, display_lines):
        self.display_lines = display_lines
        self.height = None

    def count(self, start, end, option):
        if (start, end, option) != ("1.0", "end", "displaylines"):
            raise AssertionError("Unexpected Text.count request")
        return (self.display_lines,)

    def configure(self, **kwargs):
        self.height = kwargs.get("height")


class TranscriptLayoutTests(unittest.TestCase):
    def test_batched_transcript_expands_long_message_widgets(self):
        source = (ROOT / "vice" / "jarvis_ui.py").read_text(encoding="utf-8")
        end_batch = source.split("    def end_batch(self):", 1)[1].split(
            "\n    def ", 1
        )[0]
        self.assertIn("for row in self.body.winfo_children():", end_batch)
        self.assertIn("isinstance(widget, tk.Text)", end_batch)
        self.assertIn("_fit_text_widget_height(widget)", end_batch)
        self.assertIn("self.canvas.configure(scrollregion=self.canvas.bbox(\"all\"))", end_batch)

    def test_text_widget_height_uses_all_wrapped_display_lines(self):
        widget = FakeText(37)
        _fit_text_widget_height(widget)
        self.assertEqual(widget.height, 37)

    def test_text_widget_height_never_becomes_zero(self):
        widget = FakeText(0)
        _fit_text_widget_height(widget)
        self.assertEqual(widget.height, 1)


if __name__ == "__main__":
    unittest.main()
