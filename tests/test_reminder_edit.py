"""Regression tests for validated one-shot reminder editing."""
import unittest
from unittest.mock import patch

from vice.automation import update_reminder, delete_reminder


class ReminderEditTests(unittest.TestCase):
    def test_update_preserves_id_and_normalizes_timezone_to_utc(self):
        with patch("vice.automation.database.update_reminder", return_value=True) as update:
            result = update_reminder(12, "Review lecture notes", "2026-12-16T10:00:00+05:30")
        self.assertTrue(result)
        update.assert_called_once_with(
            12, "Review lecture notes", "2026-12-16T04:30:00+00:00"
        )

    def test_update_rejects_timezone_naive_due_time(self):
        with patch("vice.automation.database.update_reminder") as update:
            with self.assertRaisesRegex(ValueError, "timezone offset"):
                update_reminder(12, "Review notes", "2026-12-16T10:00:00")
        update.assert_not_called()

    def test_delete_delegates_to_local_database_without_schema_changes(self):
        with patch("vice.automation.database.delete_reminder", return_value=True) as delete:
            self.assertTrue(delete_reminder(23))
        delete.assert_called_once_with(23)

    def test_update_rejects_empty_content(self):
        with patch("vice.automation.database.update_reminder") as update:
            with self.assertRaisesRegex(ValueError, "1–500"):
                update_reminder(12, " ", "2026-12-16T10:00:00+05:30")
        update.assert_not_called()


if __name__ == "__main__":
    unittest.main()
