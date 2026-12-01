import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from vice import database


class RecurringReminderControlsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "vice.db"
        self.path_patch = patch.object(database, "database_path", return_value=self.db_path)
        self.encryption_patch = patch.object(database, "database_encryption_enabled", return_value=False)
        self.path_patch.start()
        self.encryption_patch.start()
        database.initialize()
        self.now = datetime.now(timezone.utc)
        self.due = (self.now + timedelta(minutes=10)).isoformat()
        self.reminder_id = database.add_recurring_reminder("Check build", self.due, 60)

    def tearDown(self):
        self.encryption_patch.stop()
        self.path_patch.stop()
        self.temp.cleanup()

    def test_pause_excludes_reminder_from_due_claims(self):
        self.assertTrue(database.pause_recurring_reminder(self.reminder_id))
        item = database.list_recurring_reminders()[0]
        self.assertTrue(item["paused"])
        claimed = database.claim_due_recurring_reminders(
            (self.now + timedelta(days=2)).isoformat()
        )
        self.assertEqual(claimed, [])

    def test_resume_overdue_reminder_skips_missed_occurrences(self):
        self.assertTrue(database.pause_recurring_reminder(self.reminder_id))
        resumed_at = self.now + timedelta(days=3)
        self.assertTrue(database.resume_recurring_reminder(self.reminder_id, now=resumed_at))
        item = database.list_recurring_reminders()[0]
        self.assertFalse(item["paused"])
        next_due = datetime.fromisoformat(item["next_due_at"])
        self.assertEqual(next_due, resumed_at + timedelta(minutes=60))
        self.assertEqual(database.claim_due_recurring_reminders(resumed_at.isoformat()), [])

    def test_resume_before_next_due_preserves_schedule(self):
        self.assertTrue(database.pause_recurring_reminder(self.reminder_id))
        resumed_at = self.now + timedelta(minutes=2)
        self.assertTrue(database.resume_recurring_reminder(self.reminder_id, now=resumed_at))
        item = database.list_recurring_reminders()[0]
        self.assertEqual(item["next_due_at"], self.due)

    def test_edit_updates_text_interval_and_next_due_even_when_paused(self):
        self.assertTrue(database.pause_recurring_reminder(self.reminder_id))
        new_due = (self.now + timedelta(days=2)).isoformat()
        self.assertTrue(database.update_recurring_reminder(
            self.reminder_id, "Submit weekly report", new_due, 120
        ))
        item = database.list_recurring_reminders()[0]
        self.assertEqual(item["content"], "Submit weekly report")
        self.assertEqual(item["interval_minutes"], 120)
        self.assertEqual(item["next_due_at"], new_due)
        self.assertTrue(item["paused"])

    def test_cancel_paused_reminder_and_unknown_ids(self):
        self.assertTrue(database.pause_recurring_reminder(self.reminder_id))
        self.assertTrue(database.cancel_recurring_reminder(self.reminder_id))
        item = database.list_recurring_reminders()[0]
        self.assertEqual(item["status"], "cancelled")
        self.assertFalse(item["paused"])
        self.assertFalse(database.resume_recurring_reminder(self.reminder_id))
        self.assertFalse(database.pause_recurring_reminder(9999))

    def test_edit_rejects_invalid_interval_and_past_or_naive_time(self):
        with self.assertRaises(ValueError):
            database.update_recurring_reminder(self.reminder_id, "x", self.due, 0)
        with self.assertRaises(ValueError):
            database.update_recurring_reminder(
                self.reminder_id, "x", "2030-01-01T10:00:00", 60
            )
        with self.assertRaises(ValueError):
            database.update_recurring_reminder(
                self.reminder_id, "x", (self.now - timedelta(days=1)).isoformat(), 60
            )

    def test_initialize_adds_paused_at_to_legacy_recurring_table(self):
        legacy_path = Path(self.temp.name) / "legacy.db"
        with closing(sqlite3.connect(legacy_path)) as db:
            db.execute("""
                CREATE TABLE recurring_reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    next_due_at TEXT NOT NULL,
                    interval_minutes INTEGER NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at TEXT NOT NULL,
                    last_delivered_at TEXT
                )
            """)
            db.commit()
        with patch.object(database, "database_path", return_value=legacy_path):
            database.initialize()
            with closing(sqlite3.connect(legacy_path)) as db:
                columns = {row[1] for row in db.execute("PRAGMA table_info(recurring_reminders)")}
        self.assertIn("paused_at", columns)


if __name__ == "__main__":
    unittest.main()
