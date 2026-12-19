import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class SuppliedUiPlaceholderTests(unittest.TestCase):
    def test_work_mode_explains_manual_layout_fallback_and_opens_apps(self):
        source = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        self.assertIn("Automatic 50/50 tiling is unavailable; arrange windows manually", source)
        self.assertIn('QPushButton("Open ChatGPT")', source)
        self.assertIn('QPushButton("Open VS Code")', source)
        self.assertIn("def _open_work_chatgpt(self)", source)
        self.assertIn("def _open_work_vscode(self)", source)


if __name__ == "__main__":
    unittest.main()
