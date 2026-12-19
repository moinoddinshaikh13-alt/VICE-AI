import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice import database
from vice.notifications import (
    format_notification_history,
    get_notification_history,
    notify,
    parse_notification_request,
    should_persist_notification,
)


class NotificationHistoryPolicyTests(unittest.TestCase):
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

    def test_natural_language_parser_separates_history_from_toast_settings(self):
        self.assertEqual(parse_notification_request("show my notifications"), {"kind": "history", "severity": None, "limit": 10})
        self.assertEqual(parse_notification_request("what are my latest error notifications"), {"kind": "history", "severity": "error", "limit": 1})
        self.assertEqual(parse_notification_request("show recent warning notifications"), {"kind": "history", "severity": "warning", "limit": 5})
        self.assertEqual(parse_notification_request("Are Windows toast notifications enabled?"), {"kind": "settings"})
        self.assertIsNone(parse_notification_request("Can VICE send notifications?"))

    def test_history_query_filters_by_severity_and_formats_unread_state(self):
        notify("Error", "The browser worker failed.", severity="error", source="browser", windows_toast=False)
        notify("Warning", "The headset is reconnecting.", severity="warning", source="voice", windows_toast=False)
        notify("Saved", "The document export completed.", severity="success", source="document", windows_toast=False)
        warnings = get_notification_history(limit=5, severity="warning")
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0]["title"], "Warning")
        formatted = format_notification_history(warnings)
        self.assertIn("[WARNING, unread] Warning", formatted)
        self.assertIn("headset is reconnecting", formatted)

    def test_repeated_unread_warning_is_deduplicated_and_not_toasted_twice(self):
        with patch("vice.notifications.show_windows_toast", return_value=True) as toast:
            first = notify("Wake-word reconnecting", "Default microphone changed.", severity="warning", source="voice", windows_toast=True)
            second = notify("Wake-word reconnecting", "Default microphone changed.", severity="warning", source="voice", windows_toast=True)
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(len(database.list_notifications()), 1)
        self.assertEqual(database.unread_notification_count(), 1)
        toast.assert_called_once()

    def test_error_deduplication_is_separate_by_source_and_message(self):
        first = notify("Worker failed", "Device unavailable.", severity="error", source="voice", windows_toast=False)
        duplicate = notify("Worker failed", "Device unavailable.", severity="error", source="voice", windows_toast=False)
        different_source = notify("Worker failed", "Device unavailable.", severity="error", source="browser", windows_toast=False)
        different_message = notify("Worker failed", "Permission denied.", severity="error", source="voice", windows_toast=False)
        self.assertEqual(first["id"], duplicate["id"])
        self.assertNotEqual(first["id"], different_source["id"])
        self.assertNotEqual(first["id"], different_message["id"])
        self.assertEqual(len(database.list_notifications()), 3)

    def test_read_warning_can_be_recorded_as_a_new_event(self):
        first = notify("Warning", "Repeated issue.", severity="warning", source="system", windows_toast=False)
        self.assertTrue(database.mark_notification_read(first["id"]))
        second = notify("Warning", "Repeated issue.", severity="warning", source="system", windows_toast=False)
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(len(database.list_notifications()), 2)
        self.assertEqual(database.unread_notification_count(), 1)

    def test_toast_dismissal_is_preserved_when_a_warning_is_deduplicated(self):
        first = notify("Warning", "Microphone reconnecting.", severity="warning", source="voice", windows_toast=False)
        self.assertTrue(database.mark_notification_toast_dismissed(first["id"]))
        second = notify("Warning", "Microphone reconnecting.", severity="warning", source="voice", windows_toast=False)
        self.assertEqual(first["id"], second["id"])
        self.assertIsNotNone(second["toast_dismissed_at"])
        self.assertEqual(len(database.list_notifications()), 1)

    def test_routine_success_status_events_are_not_persisted(self):
        events = [
            ("Application launch accepted", "Chrome opened.", "success", "application"),
            ("Gaming Mode ready", "Game opened.", "success", "application"),
            ("Wake-word listener listening", "Listening.", "success", "voice"),
            ("Wake-word listener starting", "Starting.", "info", "voice"),
            ("VICE actions resumed", "Execution is available.", "success", "system"),
        ]
        for title, message, severity, source in events:
            with self.subTest(title=title):
                self.assertFalse(should_persist_notification(title, severity, source))
                self.assertIsNone(notify(title, message, severity=severity, source=source, windows_toast=False))
        self.assertEqual(database.list_notifications(), [])

    def test_actionable_warnings_and_background_successes_remain_persisted(self):
        warning = notify("Application launch needs attention", "Chrome could not be verified.", severity="warning", source="application", windows_toast=False)
        voice_error = notify("Voice capture failed", "The input device disappeared.", severity="error", source="voice", windows_toast=False)
        export = notify("Document export completed", "Created report.pdf.", severity="success", source="document", windows_toast=False)
        self.assertTrue(all((warning, voice_error, export)))
        self.assertEqual(len(database.list_notifications()), 3)

    def test_os_toast_failure_does_not_undo_local_history(self):
        with patch("vice.notifications.show_windows_toast", side_effect=RuntimeError("toast provider failed")):
            item = notify("Backup complete", "Encrypted backup saved.", severity="success", source="system", windows_toast=True)
        self.assertEqual(database.list_notifications()[0]["id"], item["id"])


if __name__ == "__main__":
    unittest.main()
