import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice import database
from vice.user_data_transfer import EXPORT_FORMAT, export_user_data, import_user_data


class UserDataTransferSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db_path = self.root / "vice.db"
        self.db_patch = patch("vice.database.database_path", return_value=self.db_path)
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)
        self.addCleanup(self.temp.cleanup)
        database.initialize()

    def test_export_refuses_to_overwrite_existing_file(self):
        target = self.root / "backup.json"
        target.write_text("keep this file", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            export_user_data(target)
        self.assertEqual(target.read_text(encoding="utf-8"), "keep this file")

    def test_export_and_import_round_trip(self):
        database.add_memory("VICE project note", "project")
        database.add_reminder("Submit assignment", "2027-01-01T09:00:00+05:30")
        target = self.root / "export.json"
        export_user_data(target)
        imported = import_user_data(target)
        self.assertEqual(imported, {"memories": 1, "reminders": 1})
        self.assertEqual(len(database.list_memories()), 2)
        self.assertEqual(len(database.list_reminders()), 2)

    def test_import_is_all_or_nothing_when_a_reminder_insert_fails(self):
        with database._db() as db:
            db.execute(
                "CREATE TRIGGER reject_imported_reminder BEFORE INSERT ON reminders "
                "BEGIN SELECT RAISE(ABORT, 'forced import failure'); END"
            )
        source = self.root / "source.json"
        source.write_text(json.dumps({
            "format": EXPORT_FORMAT,
            "memories": [{"category": "note", "content": "must roll back"}],
            "reminders": [{"content": "will fail", "due_at": "2027-01-01T09:00:00+05:30"}],
        }), encoding="utf-8")
        with self.assertRaises(sqlite3.IntegrityError):
            import_user_data(source)
        self.assertEqual(database.list_memories(), [])
        self.assertEqual(database.list_reminders(), [])

    def test_import_rejects_oversized_file_before_json_parse(self):
        source = self.root / "oversized.json"
        source.write_bytes(b" " * 2_000_001)
        with self.assertRaisesRegex(ValueError, "2 MB"):
            import_user_data(source)

    def test_invalid_late_record_writes_nothing(self):
        source = self.root / "invalid.json"
        source.write_text(json.dumps({
            "format": EXPORT_FORMAT,
            "memories": [{"category": "note", "content": "valid first"}],
            "reminders": [{"content": "", "due_at": "not-a-date"}],
        }), encoding="utf-8")
        with self.assertRaises(ValueError):
            import_user_data(source)
        self.assertEqual(database.list_memories(), [])
        self.assertEqual(database.list_reminders(), [])


if __name__ == "__main__":
    unittest.main()
