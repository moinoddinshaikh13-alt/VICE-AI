import unittest
from unittest.mock import Mock, patch

from vice.scheduler_worker import queue_due_workflows


class BackgroundWorkflowSchedulerTests(unittest.TestCase):
    def test_disabled_or_paused_worker_does_not_claim_due_workflows(self):
        configs = (
            {"workflow_scheduler_background_enabled": False, "workflow_scheduler_enabled": True},
            {"workflow_scheduler_background_enabled": True, "workflow_scheduler_enabled": False},
            {"workflow_scheduler_background_enabled": True, "workflow_scheduler_enabled": True, "workflow_scheduler_paused": True},
        )
        for config in configs:
            with self.subTest(config=config), \
                 patch("vice.scheduler_worker.claim_due_workflows") as claim, \
                 patch("vice.scheduler_worker.show_windows_toast") as toast:
                self.assertEqual(queue_due_workflows(config), [])
                claim.assert_not_called()
                toast.assert_not_called()

    def test_due_workflows_are_queued_and_notification_contains_no_targets(self):
        due = [
            {"id": 4, "name": "Private workflow", "description": "C:/Users/Test/secret.pdf",
             "steps": [{"operation": "read_file", "target": "C:/Users/Test/secret.pdf"}]}
        ]
        with patch("vice.scheduler_worker.claim_due_workflows", return_value=due) as claim, \
             patch("vice.scheduler_worker.show_windows_toast", return_value=True) as toast:
            result = queue_due_workflows({
                "workflow_scheduler_background_enabled": True,
                "workflow_scheduler_enabled": True,
                "workflow_scheduler_paused": False,
                "windows_notifications_enabled": True,
            })
        self.assertEqual(result, due)
        claim.assert_called_once()
        title, message = toast.call_args.args
        self.assertEqual(title, "VICE workflow approval needed")
        self.assertIn("1 saved workflow(s)", message)
        self.assertNotIn("Private workflow", message)
        self.assertNotIn("secret.pdf", message)

    def test_background_worker_respects_notifications_opt_in(self):
        due = [{"id": 2, "name": "Private", "steps": []}]
        with patch("vice.scheduler_worker.claim_due_workflows", return_value=due), \
             patch("vice.scheduler_worker.show_windows_toast") as toast:
            result = queue_due_workflows({
                "workflow_scheduler_background_enabled": True,
                "workflow_scheduler_enabled": True,
                "windows_notifications_enabled": False,
            })
        self.assertEqual(result, due)
        toast.assert_not_called()

    def test_no_due_workflows_does_not_show_notification(self):
        with patch("vice.scheduler_worker.claim_due_workflows", return_value=[]), \
             patch("vice.scheduler_worker.show_windows_toast") as toast:
            self.assertEqual(queue_due_workflows({
                "workflow_scheduler_background_enabled": True,
                "workflow_scheduler_enabled": True,
            }), [])
        toast.assert_not_called()

    def test_worker_polls_until_background_mode_is_disabled(self):
        from vice.scheduler_worker import run_forever
        lock = Mock()
        configs = [
            {"workflow_scheduler_background_enabled": True, "workflow_scheduler_enabled": True},
            {"workflow_scheduler_background_enabled": False},
        ]
        with patch("vice.scheduler_worker.sys.platform", "win32"), \
             patch("vice.scheduler_worker._acquire_single_instance_lock", return_value=lock), \
             patch("vice.scheduler_worker.load_config", side_effect=configs), \
             patch("vice.scheduler_worker.queue_due_workflows") as queue:
            run_forever(sleep=lambda _seconds: None)
        queue.assert_called_once_with(configs[0])
        lock.close.assert_called_once()

    @unittest.skipUnless(__import__("os").name == "nt", "Windows file locking only")
    def test_worker_lock_prevents_a_second_instance_and_releases_on_close(self):
        import tempfile
        from pathlib import Path
        from vice.scheduler_worker import _acquire_single_instance_lock
        with tempfile.TemporaryDirectory() as directory, \
             patch("vice.scheduler_worker.database_path", return_value=Path(directory) / "vice.db"), \
             patch("vice.scheduler_worker.sys.platform", "win32"):
            first = _acquire_single_instance_lock()
            self.assertIsNotNone(first)
            second = _acquire_single_instance_lock()
            self.assertIsNone(second)
            first.close()
            third = _acquire_single_instance_lock()
            self.assertIsNotNone(third)
            third.close()

    def test_run_forever_exits_when_user_disables_background_mode(self):
        from vice.scheduler_worker import run_forever
        lock = Mock()
        with patch("vice.scheduler_worker.sys.platform", "win32"), \
             patch("vice.scheduler_worker._acquire_single_instance_lock", return_value=lock), \
             patch("vice.scheduler_worker.load_config", return_value={"workflow_scheduler_background_enabled": False}), \
             patch("vice.scheduler_worker.queue_due_workflows") as queue, \
             patch("vice.scheduler_worker.time.sleep") as sleep:
            run_forever()
        queue.assert_not_called()
        sleep.assert_not_called()
        lock.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
