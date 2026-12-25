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

    def test_first_message_does_not_overwrite_a_manually_named_empty_chat(self):
        conversation_id = database.create_conversation("My VICE architecture notes")
        database.add_message("user", "Please keep this conversation title.", conversation_id)
        conversation = next(
            item for item in database.list_conversations()
            if item["id"] == conversation_id
        )
        self.assertEqual(conversation["title"], "My VICE architecture notes")

    def test_default_new_chat_title_is_still_generated_from_first_message(self):
        conversation_id = database.create_conversation()
        database.add_message("user", "Discuss memory retrieval.", conversation_id)
        conversation = next(
            item for item in database.list_conversations()
            if item["id"] == conversation_id
        )
        self.assertEqual(conversation["title"], "Discuss memory retrieval.")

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


    def test_conversation_action_state_round_trips_and_is_bounded(self):
        conversation_id = database.create_conversation()
        state = {
            "last_app": {"name": "Notepad", "title": "Untitled - Notepad", "pid": 1234, "hwnd": 5678, "verified": True},
            "previous_app": {"name": "Calculator", "title": "Calculator", "pid": 987, "hwnd": 654, "verified": True},
            "last_file": {"path": "C:/Users/Test/Documents/notes.txt", "name": "notes.txt"},
            "last_search_results": [{"path": "C:/Users/Test/Documents/resume.pdf", "name": "resume.pdf"}],
            "last_plan": [{"operation": "search_files", "target": "resume", "status": "completed"}],
            "pending_question": None,
        }
        self.assertTrue(database.save_conversation_action_state(conversation_id, state))
        saved = database.get_conversation_action_state(conversation_id)
        self.assertEqual(saved["state"], state)
        self.assertTrue(saved["updated_at"])
        with self.assertRaisesRegex(ValueError, "unsupported fields"):
            database.save_conversation_action_state(conversation_id, {"untrusted_text": "open anything"})
        with self.assertRaisesRegex(ValueError, "16,000"):
            database.save_conversation_action_state(conversation_id, {"last_plan": "x" * 16000})

    def test_action_state_is_isolated_per_conversation_and_cascades_on_delete(self):
        first = database.create_conversation()
        second = database.create_conversation()
        database.save_conversation_action_state(first, {"last_app": {"name": "Notepad"}})
        database.save_conversation_action_state(second, {"last_app": {"name": "Calculator"}})
        self.assertEqual(database.get_conversation_action_state(first)["state"]["last_app"]["name"], "Notepad")
        self.assertEqual(database.get_conversation_action_state(second)["state"]["last_app"]["name"], "Calculator")
        self.assertTrue(database.delete_conversation(first))
        self.assertIsNone(database.get_conversation_action_state(first))
        self.assertEqual(database.get_conversation_action_state(second)["state"]["last_app"]["name"], "Calculator")

    def test_action_state_can_be_cleared_without_deleting_messages(self):
        conversation_id = database.create_conversation()
        database.add_message("user", "Keep this message", conversation_id)
        database.save_conversation_action_state(conversation_id, {"last_file": {"path": "C:/safe.txt"}})
        self.assertTrue(database.delete_conversation_action_state(conversation_id))
        self.assertFalse(database.delete_conversation_action_state(conversation_id))
        self.assertIsNone(database.get_conversation_action_state(conversation_id))
        self.assertEqual(database.recent_messages(10, conversation_id)[0]["content"], "Keep this message")

    def test_action_state_requires_existing_conversation_and_object(self):
        with self.assertRaisesRegex(ValueError, "unsupported fields"):
            database.save_conversation_action_state(1, [])
        with self.assertRaisesRegex(ValueError, "does not exist"):
            database.save_conversation_action_state(999999, {"last_app": {"name": "Notepad"}})


    def test_search_conversations_matches_message_content_and_escapes_like_wildcards(self):
        first = database.create_conversation("Project notes")
        second = database.create_conversation("Database notes")
        title_match = database.create_conversation("Python roadmap")
        database.add_message("user", "We discussed Python runtime compatibility here.", first)
        database.add_message("assistant", "The Python tests passed.", first)
        database.add_message("user", "We discussed SQLite backups.", second)

        results = database.search_conversations("Python", limit=10)
        result_ids = {item["id"] for item in results}
        self.assertEqual(result_ids, {first, title_match})
        message_match = next(item for item in results if item["id"] == first)
        self.assertIn("Python", message_match["snippet"])
        self.assertTrue(message_match["title"])

        self.assertEqual(database.search_conversations("%"), [])
        self.assertEqual(database.search_conversations(""), [])
        self.assertEqual(len(database.search_conversations("Python", limit=1)), 1)


if __name__ == "__main__":
    unittest.main()
