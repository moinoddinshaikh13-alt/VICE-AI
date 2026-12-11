import unittest
from unittest.mock import patch

from vice.gfg_wake_task import run


class GFGWakeTaskEntrypointTests(unittest.TestCase):
    def test_due_schedule_queues_reminder_and_removes_one_shot_task(self):
        scheduled = {"id": 8, "enabled": True, "status": "scheduled"}
        due = {"id": 8, "enabled": True, "status": "due"}
        with patch("vice.gfg_wake_task.get_gfg_schedule", side_effect=[scheduled, due]), \
             patch("vice.gfg_wake_task.load_config", return_value={
                 "gfg_wake_to_run_enabled": True,
                 "gfg_class_scheduler_enabled": True,
             }), \
             patch("vice.gfg_wake_task.time.sleep"), \
             patch("vice.gfg_wake_task.queue_due_gfg_classes", return_value=[due]) as queue, \
             patch("vice.gfg_wake_task.remove_gfg_wake_task") as remove:
            self.assertTrue(run(8))
        queue.assert_called_once()
        self.assertIsNotNone(queue.call_args.kwargs["now"].tzinfo)
        remove.assert_called_once_with(8)

    def test_disabled_wake_setting_does_not_queue_or_remove_task(self):
        scheduled = {"id": 9, "enabled": True, "status": "scheduled"}
        with patch("vice.gfg_wake_task.get_gfg_schedule", return_value=scheduled), \
             patch("vice.gfg_wake_task.load_config", return_value={
                 "gfg_wake_to_run_enabled": False,
             }), \
             patch("vice.gfg_wake_task.queue_due_gfg_classes") as queue, \
             patch("vice.gfg_wake_task.remove_gfg_wake_task") as remove:
            self.assertFalse(run(9))
        queue.assert_not_called()
        remove.assert_not_called()

    def test_early_trigger_returns_retry_signal_when_schedule_is_still_scheduled(self):
        scheduled = {"id": 11, "enabled": True, "status": "scheduled"}
        with patch("vice.gfg_wake_task.get_gfg_schedule", side_effect=[scheduled, scheduled]), \\
             patch("vice.gfg_wake_task.load_config", return_value={
                 "gfg_wake_to_run_enabled": True,
                 "gfg_class_scheduler_enabled": True,
             }), \\
             patch("vice.gfg_wake_task.time.sleep"), \\
             patch("vice.gfg_wake_task.queue_due_gfg_classes", return_value=[]), \\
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


if __name__ == "__main__":
    unittest.main()
