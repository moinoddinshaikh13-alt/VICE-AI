import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice import database
from vice.notifications import notify


class NotificationStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "vice.db"
        self.connection_patch = patch(
            "vice.database.connect_database",
            side_effect=lambda path=None: sqlite3.connect(self.db_path),
        )
        self.connection_patch.start()
        self.addCleanup(self.connection_patch.stop)
        self.addCleanup(self.temp.cleanup)
        database.initialize()

    def test_notification_is_persisted_and_unread(self):
        item = notify("Saved", "Your work is ready.", severity="success", source="document", windows_toast=False)
        self.assertEqual(item["severity"], "success")
        self.assertEqual(database.unread_notification_count(), 1)
        self.assertEqual(database.list_notifications()[0]["id"], item["id"])

    def test_toast_dismissal_does_not_delete_history(self):
        item = notify("Reminder", "Take a break.", source="reminder", windows_toast=False)
        self.assertTrue(database.mark_notification_toast_dismissed(item["id"]))
        self.assertEqual(database.list_pending_notification_toasts(), [])
        self.assertEqual(len(database.list_notifications()), 1)
        self.assertEqual(database.unread_notification_count(), 1)

    def test_read_and_history_dismissal_are_separate(self):
        item = notify("Warning", "Check the task.", severity="warning", windows_toast=False)
        self.assertTrue(database.mark_notification_read(item["id"]))
        self.assertEqual(database.unread_notification_count(), 0)
        self.assertTrue(database.dismiss_notification(item["id"]))
        self.assertEqual(database.list_notifications(), [])

    def test_clear_removes_all_history(self):
        notify("One", "First.", windows_toast=False)
        notify("Two", "Second.", windows_toast=False)
        self.assertEqual(database.clear_notifications(), 2)
        self.assertEqual(database.list_notifications(), [])

    def test_mark_all_read_updates_unread_count(self):
        notify("One", "First.", windows_toast=False)
        notify("Two", "Second.", windows_toast=False)
        self.assertEqual(database.mark_all_notifications_read(), 2)
        self.assertEqual(database.unread_notification_count(), 0)

    def test_privacy_delete_category_clears_notification_records(self):
        notify("Private", "History entry.", windows_toast=False)
        self.assertEqual(database.data_inventory()["tables"]["notifications"], 1)
        deleted = database.delete_data("notifications")
        self.assertEqual(deleted["notifications"], 1)
        self.assertEqual(database.list_notifications(), [])

    def test_invalid_severity_is_rejected(self):
        with self.assertRaises(ValueError):
            notify("Bad", "Invalid severity.", severity="critical", windows_toast=False)

    def test_background_dispatch_applies_missing_notification_table_migration(self):
        with database._db() as db:
            db.execute("DROP TABLE notifications")
        item = notify("Upgrade", "Notification storage was migrated.", windows_toast=False)
        self.assertEqual(database.list_notifications()[0]["id"], item["id"])

    def test_os_toast_is_opt_in_but_history_is_always_saved(self):
        with patch("vice.notifications.show_windows_toast") as toast:
            item = notify("Info", "Local history only.", windows_toast=False)
        toast.assert_not_called()
        self.assertEqual(database.list_notifications()[0]["id"], item["id"])

    def test_enabled_os_toast_uses_central_dispatch(self):
        with patch("vice.notifications.show_windows_toast", return_value=True) as toast:
            notify("Info", "Shown externally.", windows_toast=True)
        toast.assert_called_once_with("Info", "Shown externally.")


if __name__ == "__main__":
    unittest.main()
