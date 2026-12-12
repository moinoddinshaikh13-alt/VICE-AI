import unittest
from unittest.mock import Mock, patch

from vice.scheduler_worker import queue_due_workflows, queue_due_gfg_classes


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
        kernel32 = Mock()
        lock = (kernel32, 7)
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
        kernel32.CloseHandle.assert_called_once_with(7)

    def test_gfg_scheduler_disabled_does_not_claim_classes(self):
        with patch("vice.scheduler_worker.claim_due_gfg_classes") as claim, \
             patch("vice.scheduler_worker.show_windows_toast") as toast:
            self.assertEqual(queue_due_gfg_classes({
                "gfg_class_scheduler_enabled": False,
            }), [])
        claim.assert_not_called()
        toast.assert_not_called()

    def test_gfg_due_reminder_is_generic_and_never_exposes_course_details(self):
        due = [{
            "id": 5, "course_name": "Private Course", "class_title": "Secret Class",
            "scheduled_start_utc": "2026-12-15T12:30:00+00:00",
        }]
        with patch("vice.scheduler_worker.claim_due_gfg_classes", return_value=due) as claim, \
             patch("vice.scheduler_worker.show_windows_toast", return_value=True) as toast:
            result = queue_due_gfg_classes({
                "gfg_class_scheduler_enabled": True,
                "workflow_scheduler_paused": False,
                "windows_notifications_enabled": True,
            })
        self.assertEqual(result, due)
        claim.assert_called_once()
        title, message = toast.call_args.args
        self.assertEqual(title, "VICE GFG class reminder")
        self.assertIn("1 GeeksforGeeks class(es) are due", message)
        self.assertNotIn("Private Course", message)
        self.assertNotIn("Secret Class", message)

    def test_gfg_scheduler_respects_windows_notification_opt_in(self):
        due = [{"id": 5, "course_name": "Private Course"}]
        with patch("vice.scheduler_worker.claim_due_gfg_classes", return_value=due) as claim, \
             patch("vice.scheduler_worker.show_windows_toast") as toast:
            self.assertEqual(queue_due_gfg_classes({
                "gfg_class_scheduler_enabled": True,
                "workflow_scheduler_paused": False,
                "windows_notifications_enabled": False,
            }), [])
        claim.assert_not_called()
        toast.assert_not_called()

    def test_background_poll_failures_are_logged_without_exception_content(self):
        from vice.scheduler_worker import run_forever
        kernel32 = Mock()
        lock = (kernel32, 7)
        enabled = {
            "workflow_scheduler_background_enabled": True,
            "workflow_scheduler_enabled": True,
            "gfg_class_scheduler_enabled": True,
        }
        disabled = {
            "workflow_scheduler_background_enabled": False,
            "gfg_class_scheduler_enabled": False,
        }
        with patch("vice.scheduler_worker.sys.platform", "win32"), \
             patch("vice.scheduler_worker._acquire_single_instance_lock", return_value=lock), \
             patch("vice.scheduler_worker.load_config", side_effect=[enabled, disabled]), \
             patch("vice.scheduler_worker.queue_due_workflows", side_effect=RuntimeError("private path")), \
             patch("vice.scheduler_worker.queue_due_gfg_classes", side_effect=ValueError("secret title")), \
             self.assertLogs("vice.scheduler_worker", level="WARNING") as captured:
            run_forever(sleep=lambda _seconds: None)
        output = "\\n".join(captured.output)
        self.assertIn("workflow poll failed (RuntimeError)", output)
        self.assertIn("GFG reminder poll failed (ValueError)", output)
        self.assertNotIn("private path", output)
        self.assertNotIn("secret title", output)
        kernel32.CloseHandle.assert_called_once_with(7)

    def test_worker_stays_running_for_gfg_scheduler_without_generic_scheduler(self):
        from vice.scheduler_worker import run_forever
        kernel32 = Mock()
        lock = (kernel32, 7)
        configs = [
            {"workflow_scheduler_background_enabled": False, "gfg_class_scheduler_enabled": True},
            {"workflow_scheduler_background_enabled": False, "gfg_class_scheduler_enabled": False},
        ]
        with patch("vice.scheduler_worker.sys.platform", "win32"), \
             patch("vice.scheduler_worker._acquire_single_instance_lock", return_value=lock), \
             patch("vice.scheduler_worker.load_config", side_effect=configs), \
             patch("vice.scheduler_worker.queue_due_workflows") as queue_workflows, \
             patch("vice.scheduler_worker.queue_due_gfg_classes") as queue_gfg:
            run_forever(sleep=lambda _seconds: None)
        queue_workflows.assert_called_once_with(configs[0])
        queue_gfg.assert_called_once_with(configs[0])
        kernel32.CloseHandle.assert_called_once_with(7)

    def test_existing_windows_mutex_is_closed_and_second_worker_exits(self):
        from types import SimpleNamespace
        from vice.scheduler_worker import _acquire_single_instance_lock
        kernel32 = SimpleNamespace(
            CreateMutexW=Mock(return_value=1234),
            SetLastError=Mock(),
            GetLastError=Mock(return_value=183),
            CloseHandle=Mock(),
        )
        with patch("vice.scheduler_worker.sys.platform", "win32"), \
             patch("ctypes.WinDLL", return_value=kernel32, create=True):
            self.assertIsNone(_acquire_single_instance_lock())
        kernel32.CloseHandle.assert_called_once_with(1234)

    def test_acquired_windows_mutex_is_released_on_worker_shutdown(self):
        from types import SimpleNamespace
        from vice.scheduler_worker import _acquire_single_instance_lock, _release_single_instance_lock
        kernel32 = SimpleNamespace(
            CreateMutexW=Mock(return_value=4321),
            SetLastError=Mock(),
            GetLastError=Mock(return_value=0),
            CloseHandle=Mock(),
        )
        with patch("vice.scheduler_worker.sys.platform", "win32"), \
             patch("ctypes.WinDLL", return_value=kernel32, create=True):
            lock = _acquire_single_instance_lock()
        self.assertEqual(lock, (kernel32, 4321))
        _release_single_instance_lock(lock)
        kernel32.CloseHandle.assert_called_once_with(4321)

    def test_run_forever_exits_when_user_disables_background_mode(self):
        from vice.scheduler_worker import run_forever
        kernel32 = Mock()
        lock = (kernel32, 7)
        with patch("vice.scheduler_worker.sys.platform", "win32"), \
             patch("vice.scheduler_worker._acquire_single_instance_lock", return_value=lock), \
             patch("vice.scheduler_worker.load_config", return_value={"workflow_scheduler_background_enabled": False}), \
             patch("vice.scheduler_worker.queue_due_workflows") as queue, \
             patch("vice.scheduler_worker.time.sleep") as sleep:
            run_forever()
        queue.assert_not_called()
        sleep.assert_not_called()
        kernel32.CloseHandle.assert_called_once_with(7)


if __name__ == "__main__":
    unittest.main()
