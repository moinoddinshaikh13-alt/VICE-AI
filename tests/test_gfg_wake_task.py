import unittest
from unittest.mock import patch

from vice.gfg_wake_task import run


class GFGWakeTaskEntrypointTests(unittest.TestCase):
    def test_due_schedule_queues_reminder_and_removes_one_shot_task(self):
        scheduled = {"id": 8, "enabled": True, "status": "scheduled"}
        due = {"id": 8, "enabled": True, "status": "due",
               "course_name": "Python", "class_title": "Queues"}
        with patch("vice.gfg_wake_task.get_gfg_schedule", side_effect=[scheduled, scheduled, due]), \
             patch("vice.gfg_wake_task.load_config", return_value={
                 "gfg_wake_to_run_enabled": True,
                 "windows_notifications_enabled": True,
             }), \
             patch("vice.gfg_wake_task.time.sleep"), \
             patch("vice.gfg_wake_task.claim_due_gfg_classes", return_value=[due]) as claim, \
             patch("vice.gfg_wake_task.show_windows_toast") as toast, \
             patch("vice.gfg_wake_task.remove_gfg_wake_task") as remove:
            self.assertTrue(run(8))
        claim.assert_called_once()
        self.assertIsNotNone(claim.call_args.kwargs["now"].tzinfo)
        toast.assert_called_once()
        remove.assert_called_once_with(8)

    def test_disabled_wake_setting_removes_stale_task_without_queueing(self):
        scheduled = {"id": 9, "enabled": True, "status": "scheduled"}
        with patch("vice.gfg_wake_task.get_gfg_schedule", return_value=scheduled), \
             patch("vice.gfg_wake_task.load_config", return_value={
                 "gfg_wake_to_run_enabled": False,
             }), \
             patch("vice.gfg_wake_task.claim_due_gfg_classes") as claim, \
             patch("vice.gfg_wake_task.remove_gfg_wake_task") as remove:
            self.assertFalse(run(9))
        claim.assert_not_called()
        remove.assert_called_once_with(9)

    def test_early_trigger_returns_retry_signal_when_schedule_is_still_scheduled(self):
        scheduled = {"id": 11, "enabled": True, "status": "scheduled"}
        with patch("vice.gfg_wake_task.get_gfg_schedule", side_effect=[scheduled, scheduled, scheduled]), \
             patch("vice.gfg_wake_task.load_config", return_value={
                 "gfg_wake_to_run_enabled": True,
                 "gfg_class_scheduler_enabled": True,
             }), \
             patch("vice.gfg_wake_task.time.sleep"), \
             patch("vice.gfg_wake_task.claim_due_gfg_classes", return_value=[]), \
             patch("vice.gfg_wake_task.remove_gfg_wake_task") as remove:
            self.assertIsNone(run(11))
        remove.assert_not_called()

    def test_cancelled_schedule_removes_its_task_without_loading_config(self):
        cancelled = {"id": 10, "enabled": False, "status": "cancelled"}
        with patch("vice.gfg_wake_task.get_gfg_schedule", return_value=cancelled), \
             patch("vice.gfg_wake_task.load_config") as load, \
             patch("vice.gfg_wake_task.remove_gfg_wake_task") as remove:
            self.assertFalse(run(10))
        load.assert_not_called()
        remove.assert_called_once_with(10)



    def test_opted_in_wake_task_runs_full_class_runner(self):
        scheduled = {"id": 12, "enabled": True, "status": "scheduled"}
        due = {"id": 12, "enabled": True, "status": "due"}
        completed = {"id": 12, "enabled": True, "status": "completed"}
        config = {
            "gfg_wake_to_run_enabled": True,
            "gfg_auto_join_enabled": True,
        }
        with patch("vice.gfg_wake_task.get_gfg_schedule",
                   side_effect=[scheduled, scheduled, due, completed]), \
             patch("vice.gfg_wake_task.load_config", return_value=config), \
             patch("vice.gfg_wake_task.time.sleep"), \
             patch("vice.gfg_wake_task.claim_due_gfg_classes", return_value=[due]), \
             patch("vice.gfg_runner.run_scheduled_class",
                   return_value={"state": "COMPLETED"}) as runner, \
             patch("vice.gfg_wake_task.remove_gfg_wake_task") as remove:
            self.assertTrue(run(12))
        runner.assert_called_once_with(12, config=config)
        remove.assert_called_once_with(12)

if __name__ == "__main__":
    unittest.main()
