import unittest
from pathlib import Path


class SuppliedUiSelfInterfaceContractTests(unittest.TestCase):
    def setUp(self):
        self.source = (Path(__file__).resolve().parents[1] / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")

    def test_chat_and_voice_dispatch_typed_self_interface_actions(self):
        self.assertIn("def _decode_self_interface_action_note", self.source)
        self.assertIn("def _execute_self_interface_command", self.source)
        self.assertIn("command = self._decode_self_interface_action_note(action_note)", self.source)
        self.assertIn("suppress_tts=suppress_tts", self.source)
        self.assertIn("SELF_UI:", self.source)

    def test_internal_ui_actions_are_revalidated_and_run_only_on_qt_gui_thread(self):
        self.assertIn("validate_self_interface_command(payload)", self.source)
        self.assertIn("QThread.currentThread() != self.thread()", self.source)
        self.assertIn("self._navigate(workspace)", self.source)
        self.assertIn("self._open_notifications_panel()", self.source)

    def test_destructive_chat_delete_requires_native_confirmation(self):
        self.assertIn("QMessageBox.question(", self.source)
        self.assertIn("QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No", self.source)
        self.assertIn("This also removes its saved messages and conversation context.", self.source)

    def test_voice_control_actions_can_suppress_tts_confirmation(self):
        self.assertIn("def _on_voice_done(self, prompt: str, reply: str, action_note: str, chat_obj=None, *, suppress_tts=False):", self.source)
        self.assertIn("if not suppress_tts and self.personalization_cfg.get", self.source)

    def test_no_coordinate_click_engine_is_added_for_self_control(self):
        self.assertNotIn("pyautogui.click", self.source.casefold())
        self.assertNotIn("pyautogui.moveTo", self.source.casefold())


if __name__ == "__main__":
    unittest.main()
