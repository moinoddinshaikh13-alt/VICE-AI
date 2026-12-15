from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class SuppliedUiRecurringReminderContractTests(unittest.TestCase):
    def test_backend_exposes_existing_recurring_reminder_lifecycle(self):
        source = (ROOT / "vice/supplied_ui/vice_backend.py").read_text(encoding="utf-8")
        for name in (
            "create_recurring_reminder", "get_recurring_reminders",
            "pause_recurring_reminder_by_id", "resume_recurring_reminder_by_id",
            "update_recurring_reminder_by_id", "cancel_recurring_reminder_by_id",
        ):
            self.assertIn(f"def {name}(", source)

    def test_reminders_workspace_has_create_edit_pause_resume_cancel_and_list(self):
        source = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        for name in (
            "_add_recurring_reminder_from_input", "_render_recurring_reminders",
            "_edit_selected_recurring_reminder", "_toggle_selected_recurring_reminder",
            "_cancel_selected_recurring_reminder", "_refresh_reminder_lists",
        ):
            self.assertIn(f"def {name}(", source)
        self.assertIn('repeat_btn.clicked.connect(self._add_recurring_reminder_from_input)', source)
        self.assertIn('pause_btn.clicked.connect(self._toggle_selected_recurring_reminder)', source)
        self.assertIn('edit_btn.clicked.connect(self._edit_selected_recurring_reminder)', source)
        self.assertIn('cancel_btn.clicked.connect(self._cancel_selected_recurring_reminder)', source)
        self.assertIn("for item in due_recurring_reminders():", source)
        self.assertIn("self.reminder_timer.start(10000)", source)

    def test_recurring_controls_use_existing_sqlite_service_without_schema_changes(self):
        source = (ROOT / "vice/supplied_ui/vice_backend.py").read_text(encoding="utf-8")
        self.assertIn("return add_recurring_reminder(text, first_due_at, interval_minutes)", source)
        self.assertIn("return pause_recurring_reminder(reminder_id)", source)
        self.assertIn("return resume_recurring_reminder(reminder_id)", source)
        self.assertIn("return update_recurring_reminder(reminder_id, text, next_due_at, interval_minutes)", source)
        self.assertIn("return cancel_recurring_reminder(reminder_id)", source)


if __name__ == "__main__":
    unittest.main()
