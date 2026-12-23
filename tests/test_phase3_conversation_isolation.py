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


if __name__ == "__main__":
    unittest.main()
