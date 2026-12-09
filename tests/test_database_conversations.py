import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice import database


class ConversationTitleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_patch = patch(
            "vice.database.database_path",
            return_value=Path(self.temp.name) / "vice-test.db",
        )
        self.db_patch.start()
        database.initialize()

    def tearDown(self):
        self.db_patch.stop()
        self.temp.cleanup()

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
