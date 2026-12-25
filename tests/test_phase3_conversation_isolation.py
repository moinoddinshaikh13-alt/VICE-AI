import unittest
from pathlib import Path

from vice.conversation_session import find_empty_startup_conversation


ROOT = Path(__file__).resolve().parents[1]


class StartupConversationIsolationTests(unittest.TestCase):
    def test_startup_never_selects_a_populated_recent_conversation(self):
        chats = [
            {"id": "recent", "title": "Recent work", "messages": [{"role": "user", "content": "old context"}]},
            {"id": "older", "title": "Older work", "messages": [{"role": "user", "content": "older context"}]},
        ]
        self.assertIsNone(find_empty_startup_conversation(chats))

    def test_startup_reuses_an_empty_draft_without_mutating_saved_chats(self):
        populated = {"id": "recent", "title": "Recent work", "messages": [{"role": "user", "content": "old context"}]}
        empty = {"id": "draft", "title": "New chat", "messages": []}
        chats = [populated, empty]
        self.assertIs(find_empty_startup_conversation(chats), empty)
        self.assertEqual(chats, [populated, empty])

    def test_startup_ignores_malformed_entries_and_missing_message_lists(self):
        empty = {"id": "empty", "title": "New chat", "messages": []}
        self.assertIs(find_empty_startup_conversation([None, "invalid", {"id": "unknown"}, empty]), empty)

    def test_desktop_startup_uses_empty_draft_or_creates_a_fresh_chat(self):
        source = (ROOT / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        init = source.split("        self.chats: List[Dict] = load_chats()", 1)[1].split(
            "\n\n        self.reminders:", 1
        )[0]
        self.assertIn("find_empty_startup_conversation(self.chats)", init)
        self.assertIn("if startup_chat is None:", init)
        self.assertIn("self.chats.insert(0, startup_chat)", init)
        self.assertIn('self.active_chat_id: str = str(startup_chat["id"])', init)
        self.assertNotIn('self.chats[0]["id"]', init)

    def test_explicit_recent_chat_selection_updates_the_shared_chat_and_voice_context(self):
        source = (ROOT / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        selected = source.split("    def _on_recent_clicked(", 1)[1].split("\n    def ", 1)[0]
        voice = source.split("    def _execute_voice_command(", 1)[1].split("\n    def ", 1)[0]
        self.assertIn("self.active_chat_id = item.data(Qt.ItemDataRole.UserRole)", selected)
        self.assertIn("self._load_active_chat()", selected)
        self.assertIn("self.active_chat_id", voice)
        self.assertIn('conversation_id=chat_obj["id"]', voice)

    def test_new_chat_is_empty_and_becomes_the_active_conversation(self):
        source = (ROOT / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        method = source.split("    def _create_new_chat(", 1)[1].split("\n    def ", 1)[0]
        self.assertIn('new_c = {"id": str(new_id), "title": "New chat", "messages": []}', method)
        self.assertIn('self.active_chat_id = new_c["id"]', method)
        self.assertIn("self._load_active_chat()", method)

    def test_voice_response_is_saved_to_the_original_chat_not_the_current_selection(self):
        source = (ROOT / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        voice = source.split("    def _on_voice_done(", 1)[1].split("\n    def ", 1)[0]
        dispatch = source.split("    def _execute_voice_command(", 1)[1].split("\n    def ", 1)[0]
        self.assertIn("self._finish_voice_request(text, reply, note, chat_obj", dispatch)
        self.assertIn('append_chat_message(chat_obj["id"], "assistant", reply)', voice)
        self.assertIn("self._chat_still_exists(chat_obj)", voice)
        self.assertIn("The original chat no longer exists; the voice response was not saved.", voice)

    def test_first_message_auto_title_does_not_replace_a_manual_empty_chat_title(self):
        source = (ROOT / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        self.assertEqual(
            source.count('if not chat["messages"] and str(chat.get("title") or "New chat") == "New chat":'),
            2,
        )
        self.assertEqual(
            source.count('if not c["messages"] and str(c.get("title") or "New chat") == "New chat":'),
            2,
        )

    def test_voice_first_message_preserves_a_manually_named_empty_chat(self):
        source = (ROOT / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        voice = source.split("    def _execute_voice_command(", 1)[1].split("\n    def ", 1)[0]
        self.assertIn(
            'if not chat_obj["messages"] and str(chat_obj.get("title") or "New chat") == "New chat":',
            voice,
        )

    def test_restart_keeps_populated_chats_available_for_explicit_selection(self):
        source = (ROOT / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        init = source.split("        self.chats: List[Dict] = load_chats()", 1)[1].split(
            "\n\n        self.reminders:", 1
        )[0]
        recent = source.split("    def _render_recent_chats(", 1)[1].split("\n    def ", 1)[0]
        self.assertIn("load_chats()", source)
        self.assertIn("for c in self.chats:", recent)
        self.assertIn("self.chats.insert(0, startup_chat)", init)
        self.assertIn("find_empty_startup_conversation(self.chats)", init)


if __name__ == "__main__":
    unittest.main()
