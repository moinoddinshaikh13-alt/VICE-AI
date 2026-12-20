import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class SuppliedUiPlaceholderTests(unittest.TestCase):
    def test_work_mode_arranges_windows_and_keeps_manual_fallback(self):
        source = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        self.assertIn("VICE arranges them side by side when both windows are visible", source)
        self.assertIn('QPushButton("Open ChatGPT")', source)
        self.assertIn('QPushButton("Open VS Code")', source)
        self.assertIn("def _open_work_chatgpt(self, *, schedule_layout=True)", source)
        self.assertIn("self._open_work_chatgpt(schedule_layout=False)", source)
        self.assertIn("def _open_work_vscode(self)", source)
        self.assertIn("def _schedule_work_mode_layout(self)", source)
        self.assertIn("arrange_work_mode_windows", source)
        self.assertIn("restore_work_mode_layout", source)
        self.assertIn("Arrange the windows manually.", source)


if __name__ == "__main__":
    unittest.main()
