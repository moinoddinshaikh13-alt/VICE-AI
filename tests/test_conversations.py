import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice import database


class ConversationStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "vice.db"
        self.path_patch = patch("vice.database.database_path", return_value=self.db_path)
        self.path_patch.start()
        patcher = patch("vice.database.database_encryption_enabled", return_value=False)
        self.addCleanup(patcher.stop)
        patcher.start()
        database.initialize()

    def tearDown(self):
        self.path_patch.stop()
        self.temp.cleanup()

    def test_conversations_are_isolated_and_can_be_renamed_and_deleted(self):
        first = database.get_or_create_conversation()
        database.add_message("user", "First chat question", first)
        second = database.create_conversation("New chat")
        database.add_message("user", "Second chat question", second)
        self.assertEqual([m["content"] for m in database.recent_messages(20, first)],
                         ["First chat question"])
        self.assertEqual([m["content"] for m in database.recent_messages(20, second)],
                         ["Second chat question"])
        self.assertTrue(database.rename_conversation(second, "Renamed chat"))
        self.assertEqual(next(x for x in database.list_conversations() if x["id"] == second)["title"],
                         "Renamed chat")
        self.assertTrue(database.delete_conversation(second))
        self.assertEqual(database.recent_messages(20, second), [])

    def test_multiple_empty_chats_have_distinct_display_titles(self):
        conversation_ids = [database.create_conversation() for _ in range(4)]
        chats = database.list_conversations()
        empty_chats = [chat for chat in chats if chat["id"] in conversation_ids]

        self.assertEqual(len(empty_chats), 4)
        self.assertEqual(len({chat["display_title"] for chat in empty_chats}), 4)
        self.assertTrue(all(chat["title"] == "New chat" for chat in empty_chats))
        self.assertTrue(all(chat["display_title"].startswith("New chat #") for chat in empty_chats))

        # Preserve the existing automatic title-on-first-user-message behavior.
        first_id = conversation_ids[0]
        database.add_message("user", "A useful conversation title", first_id)
        first = next(chat for chat in database.list_conversations() if chat["id"] == first_id)
        self.assertEqual(first["title"], "A useful conversation title")
        self.assertEqual(first["display_title"], "A useful conversation title")

    def test_repeated_deletion_of_multiple_chats_is_truthful_and_persistent(self):
        conversation_ids = [database.create_conversation() for _ in range(4)]
        for conversation_id in conversation_ids:
            database.add_message("user", f"Message for {conversation_id}", conversation_id)

        for conversation_id in conversation_ids:
            self.assertTrue(database.delete_conversation(conversation_id))
            self.assertFalse(database.delete_conversation(conversation_id))
            self.assertNotIn(
                conversation_id,
                [chat["id"] for chat in database.list_conversations()],
            )
            self.assertEqual(database.recent_messages(20, conversation_id), [])

        # Reopening the database must not resurrect deleted conversations.
        database.initialize()
        remaining_ids = [chat["id"] for chat in database.list_conversations()]
        self.assertTrue(set(conversation_ids).isdisjoint(remaining_ids))

    def test_legacy_flat_history_is_preserved_in_one_conversation(self):
        with tempfile.TemporaryDirectory() as root:
            legacy_path = Path(root) / "legacy.db"
            conn = sqlite3.connect(legacy_path)
            conn.execute("CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL)")
            conn.execute("INSERT INTO messages(role,content,created_at) VALUES('user','Keep my old message','2026-01-01T00:00:00+00:00')")
            conn.commit()
            conn.close()
            with patch("vice.database.database_path", return_value=legacy_path):
                database.initialize()
                chats = database.list_conversations()
                self.assertEqual(len(chats), 1)
                history = database.recent_messages(10, chats[0]["id"])
                self.assertEqual(history[0]["content"], "Keep my old message")


if __name__ == "__main__":
    unittest.main()
