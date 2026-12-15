import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class SuppliedUiPlaceholderTests(unittest.TestCase):
    def test_unconnected_window_tiling_control_is_visibly_disabled(self):
        source = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        self.assertIn('QPushButton("Window tiling · Not available yet")', source)
        self.assertIn("retile_btn.setEnabled(False)", source)
        self.assertNotIn("retile_btn.clicked.connect(self.broker.activate_work_split_screen)", source)


if __name__ == "__main__":
    unittest.main()
