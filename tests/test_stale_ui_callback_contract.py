from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class StaleUiCallbackContractTests(unittest.TestCase):
    def test_single_shot_callbacks_are_bound_to_window_lifetime(self):
        source = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        timer_lines = [line for line in source.splitlines() if "QTimer.singleShot(" in line]
        self.assertTrue(timer_lines)
        self.assertTrue(all(", self," in line for line in timer_lines), timer_lines)
        self.assertIn("handoff_generation != self._microphone_handoff_generation", source)

    def test_chat_deletion_and_late_results_are_guarded(self):
        source = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        delete_block = source.split("    def _delete_active_chat(self):", 1)[1].split(
            "    def _load_active_chat(self):", 1
        )[0]
        self.assertIn("if self._inference_workers:", delete_block)
        self.assertIn("if not self._chat_still_exists(chat_obj):", source)
        self.assertIn("chat_available = chat_obj is None or self._chat_still_exists(chat_obj)", source)
        self.assertIn("if chat_available and str(action_note).startswith", source)


if __name__ == "__main__":
    unittest.main()
