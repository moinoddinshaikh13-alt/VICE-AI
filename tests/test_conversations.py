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
