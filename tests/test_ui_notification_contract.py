import unittest
from pathlib import Path


class SuppliedUiNotificationContractTests(unittest.TestCase):
    def test_canonical_ui_has_one_toast_and_one_history_panel(self):
        source = Path("vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        self.assertEqual(source.count("class NotificationToast("), 1)
        self.assertEqual(source.count("def _open_notifications_panel("), 1)
        self.assertNotIn("bottom_notification", source.casefold())

    def test_routine_success_state_transitions_do_not_enter_history(self):
        source = Path("vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        for event in (
            '"Application launch accepted"',
            '"Gaming Mode ready"',
            '"Wake-word listener listening"',
            '"Wake-word listener starting"',
            '"VICE actions resumed"',
            'notify("VICE", message)',
        ):
            with self.subTest(event=event):
                self.assertNotIn(event, source)


if __name__ == "__main__":
    unittest.main()
