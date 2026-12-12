import sqlite3
from contextlib import closing
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice import database


class ConversationTitleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "vice-test.db"
        self.db_patch = patch(
            "vice.database.database_path",
            return_value=self.db_path,
        )
        self.db_patch.start()
        database.initialize()

    def tearDown(self):
        self.db_patch.stop()
        self.temp.cleanup()

    def test_conversation_summary_round_trips_and_is_bounded(self):
        conversation_id = database.create_conversation()
        digest = "a" * 64
        self.assertTrue(database.save_conversation_summary(
            conversation_id,
            summary="Redacted summary",
            covered_count=12,
            prefix_digest=digest,
            user_edited=True,
        ))
        saved = database.get_conversation_summary(conversation_id)
        self.assertEqual(saved["summary"], "Redacted summary")
        self.assertEqual(saved["covered_count"], 12)
        self.assertEqual(saved["prefix_digest"], digest)
        self.assertTrue(saved["user_edited"])
        with self.assertRaises(ValueError):
            database.save_conversation_summary(
                conversation_id,
                summary="x" * 3501,
                covered_count=12,
                prefix_digest=digest,
            )
        with self.assertRaises(ValueError):
            database.save_conversation_summary(
                conversation_id,
                summary="Summary",
                covered_count=12,
                prefix_digest="not-a-sha256-digest",
            )

    def test_existing_summary_table_is_migrated_with_user_edit_flag(self):
        conversation_id = database.create_conversation()
        with closing(sqlite3.connect(self.db_path)) as connection:
            connection.execute("DROP TABLE conversation_summaries")
            connection.execute(
                "CREATE TABLE conversation_summaries ("
                "conversation_id INTEGER PRIMARY KEY REFERENCES conversations(id) ON DELETE CASCADE,"
                "summary TEXT NOT NULL, covered_count INTEGER NOT NULL,"
                "prefix_digest TEXT NOT NULL, updated_at TEXT NOT NULL)"
            )
            connection.execute(
                "INSERT INTO conversation_summaries "
                "(conversation_id,summary,covered_count,prefix_digest,updated_at) "
                "VALUES(?,?,?,?,?)",
                (conversation_id, "Legacy summary", 1, "d" * 64, "2026-12-10T00:00:00+00:00"),
            )
            connection.commit()
        database.initialize()
        saved = database.get_conversation_summary(conversation_id)
        self.assertEqual(saved["summary"], "Legacy summary")
        self.assertFalse(saved["user_edited"])

    def test_deleting_conversation_cascades_its_summary(self):
        conversation_id = database.create_conversation()
        database.save_conversation_summary(
            conversation_id,
            summary="Redacted summary",
            covered_count=1,
            prefix_digest="b" * 64,
        )
        self.assertTrue(database.delete_conversation(conversation_id))
        self.assertIsNone(database.get_conversation_summary(conversation_id))

    def test_clearing_summary_does_not_delete_chat_messages(self):
        conversation_id = database.create_conversation()
        database.add_message("user", "Keep this original message", conversation_id)
        database.save_conversation_summary(
            conversation_id,
            summary="Redacted summary",
            covered_count=1,
            prefix_digest="c" * 64,
        )
        self.assertTrue(database.delete_conversation_summary(conversation_id))
        self.assertFalse(database.delete_conversation_summary(conversation_id))
        messages = database.recent_messages(10, conversation_id)
        self.assertEqual([item["content"] for item in messages], ["Keep this original message"])
        self.assertIsNone(database.get_conversation_summary(conversation_id))

    def test_first_multiline_user_message_creates_single_line_chat_title(self):
        conversation_id = database.create_conversation()
        database.add_message(
            "user",
            "  Open Notepad\nthen create a file\r\nwith a title  ",
            conversation_id,
        )
        conversation = next(
            item for item in database.list_conversations()
            if item["id"] == conversation_id
        )
        self.assertEqual(conversation["title"], "Open Notepad then create a file with a title")
        self.assertNotIn("\n", conversation["display_title"])
        self.assertNotIn("\r", conversation["display_title"])


if __name__ == "__main__":
    unittest.main()
