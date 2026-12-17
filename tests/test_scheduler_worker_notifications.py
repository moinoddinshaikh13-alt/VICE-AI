import unittest
from unittest.mock import patch

from vice.scheduler_worker import queue_due_workflows


class SchedulerNotificationTests(unittest.TestCase):
    @patch("vice.scheduler_worker.claim_due_workflows", return_value=[{"id": 7}, {"id": 8}])
    @patch("vice.scheduler_worker.notify")
    def test_due_workflows_use_central_notification_dispatch(self, notify_mock, _claim):
        due = queue_due_workflows({
            "workflow_scheduler_background_enabled": True,
            "workflow_scheduler_enabled": True,
            "workflow_scheduler_paused": False,
            "windows_notifications_enabled": False,
        })
        self.assertEqual(len(due), 2)
        notify_mock.assert_called_once()
        args, kwargs = notify_mock.call_args
        self.assertEqual(args[0], "VICE workflow approval needed")
        self.assertEqual(kwargs["severity"], "warning")
        self.assertEqual(kwargs["source"], "workflow")
        self.assertFalse(kwargs["windows_toast"])

    @patch("vice.scheduler_worker.claim_due_workflows", return_value=[])
    @patch("vice.scheduler_worker.notify")
    def test_no_due_workflows_do_not_notify(self, notify_mock, _claim):
        queue_due_workflows({
            "workflow_scheduler_background_enabled": True,
            "workflow_scheduler_enabled": True,
            "workflow_scheduler_paused": False,
        })
        notify_mock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
