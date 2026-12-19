from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class SuppliedUiNotificationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        cls.database = (ROOT / "vice/database.py").read_text(encoding="utf-8")
        cls.scheduler = (ROOT / "vice/scheduler_worker.py").read_text(encoding="utf-8")

    def test_notifications_button_is_immediately_after_resume_actions(self):
        resume = self.source.index("right_lay.addWidget(self.resume_btn)")
        button = self.source.index('self.notifications_btn = QPushButton("Notifications")')
        stretch = self.source.index("right_lay.addStretch()", button)
        self.assertLess(resume, button)
        self.assertLess(button, stretch)
        self.assertIn("self.notifications_btn.clicked.connect(self._open_notifications_panel)", self.source)

    def test_toasts_have_five_second_timeout_close_and_severity_styles(self):
        toast = self.source.split("class NotificationToast", 1)[1].split("class FloatingViceOrb", 1)[0]
        self.assertIn("self._remaining_timeout_ms = 5000", toast)
        self.assertIn("self._timer.start(self._remaining_timeout_ms)", toast)
        self.assertIn('QPushButton("×")', toast)
        for severity in ("success", "warning", "error", "info"):
            self.assertIn(f'"{severity}":', toast)

    def test_toasts_are_queued_and_stacked_without_overlap(self):
        self.assertIn("self._notification_toast_queue", self.source)
        self.assertIn("len(self._notification_toasts) < 3", self.source)
        self.assertIn("self._relayout_notification_toasts()", self.source)

    def test_active_toast_timeout_pauses_while_main_window_is_minimized(self):
        toast = self.source.split("class NotificationToast", 1)[1].split(
            "class FloatingViceOrb", 1
        )[0]
        change_event = self.source.split("    def changeEvent", 1)[1].split(
            "    def _on_screen_topology_changed", 1
        )[0]
        self.assertIn("self._timer.remainingTime()", toast)
        self.assertIn("self._timer.stop()", toast)
        self.assertIn("def pause_timeout(self)", toast)
        self.assertIn("def resume_timeout(self)", toast)
        self.assertIn("self._timer.start(max(1, int(self._remaining_timeout_ms)))", toast)
        self.assertIn("toast.pause_timeout()", change_event)
        self.assertIn("toast.resume_timeout()", change_event)

    def test_history_and_toast_dismissal_are_separate(self):
        self.assertIn("database.mark_notification_toast_dismissed(notification_id)", self.source)
        self.assertIn("database.dismiss_notification(notification_id)", self.source)
        self.assertIn("database.clear_notifications()", self.source)
        self.assertIn("notification remains in history", self.source)

    def test_unread_count_and_persistent_history_are_wired(self):
        self.assertIn("database.unread_notification_count()", self.source)
        self.assertIn("database.list_notifications(limit=200)", self.source)
        self.assertIn("database.list_pending_notification_toasts(limit=100)", self.source)
        self.assertIn("database.mark_all_notifications_read()", self.source)

    def test_notification_timer_uses_background_worker_and_cached_button_count(self):
        poll = self.source.split("    def _poll_notifications(self):", 1)[1].split(
            "    def _read_due_reminder_notifications", 1
        )[0]
        button = self.source.split("    def _update_notifications_button", 1)[1].split(
            "    def _read_notification_poll_state", 1
        )[0]
        self.assertIn('_start_background_job("notification_poll"', poll)
        self.assertNotIn("database.", poll)
        self.assertNotIn("database.", button)

    def test_reminder_timer_uses_background_worker(self):
        poll = self.source.split("    def _poll_due_reminders(self):", 1)[1].split(
            "    def _delete_selected_reminder", 1
        )[0]
        self.assertIn('_start_background_job("reminder_poll"', poll)
        self.assertNotIn("due_reminders(", poll)
        self.assertNotIn("database.", poll)

    def test_periodic_poll_failures_do_not_write_notifications_from_gui_thread(self):
        failure = self.source.split("    def _on_background_failed", 1)[1].split(
            "    def _run_local_diagnostics", 1
        )[0]
        self.assertIn('if job_id == "notification_poll":', failure)
        self.assertIn('if job_id == "reminder_poll":', failure)
        self.assertIn('if job_id.startswith("notification_toast_dismiss:"):', failure)

    def test_reminders_voice_apps_and_system_errors_use_shared_dispatch(self):
        for source in ('"reminder"', '"voice"', '"application"', '"system"', '"workflow"'):
            self.assertIn(source, self.source + self.scheduler)
        self.assertIn('notify("Reminder", content, severity="info", source="reminder", windows_toast=False)', self.source)
        self.assertIn('notify("Recurring reminder", content, severity="info", source="reminder", windows_toast=False)', self.source)
        self.assertIn('self._notify_event("Voice request failed"', self.source)
        self.assertIn('"Application launch needs attention"', self.source)
        self.assertNotIn('"Application launch accepted"', self.source)

    def test_background_scheduler_uses_the_same_notification_service(self):
        self.assertIn("from .notifications import notify", self.scheduler)
        self.assertIn('source="workflow"', self.scheduler)
        self.assertNotIn("show_windows_toast", self.scheduler)

    def test_notification_history_is_an_additive_sqlite_table(self):
        self.assertIn("CREATE TABLE IF NOT EXISTS notifications", self.database)
        self.assertIn("toast_dismissed_at TEXT", self.database)
        self.assertIn("dismissed_at TEXT", self.database)
        self.assertIn('"notifications": ("notifications",)', self.database)


if __name__ == "__main__":
    unittest.main()
