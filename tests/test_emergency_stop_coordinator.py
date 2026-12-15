import unittest

from vice.cancellation import EmergencyStopCoordinator
from vice.browser_automation import BrowserAutomation, BrowserAutomationError


class EmergencyStopCoordinatorTests(unittest.TestCase):
    def test_stop_cancels_every_snapshot_and_resume_does_not_revive_old_work(self):
        coordinator = EmergencyStopCoordinator()
        browser_job = coordinator.snapshot()
        document_job = coordinator.snapshot()

        coordinator.stop()
        self.assertTrue(coordinator.is_cancelled(browser_job))
        self.assertTrue(coordinator.is_cancelled(document_job))

        coordinator.resume()
        self.assertFalse(coordinator.stopped)
        self.assertTrue(coordinator.is_cancelled(browser_job))
        self.assertTrue(coordinator.is_cancelled(document_job))
        self.assertFalse(coordinator.is_cancelled(coordinator.snapshot()))

    def test_stop_and_resume_are_idempotent_within_each_state(self):
        coordinator = EmergencyStopCoordinator()
        initial = coordinator.generation
        self.assertEqual(coordinator.stop(), initial + 1)
        self.assertEqual(coordinator.stop(), initial + 1)
        self.assertEqual(coordinator.resume(), initial + 2)
        self.assertEqual(coordinator.resume(), initial + 2)

    def test_require_running_rejects_stopped_or_stale_operations(self):
        coordinator = EmergencyStopCoordinator()
        snapshot = coordinator.snapshot()
        coordinator.stop()
        with self.assertRaises(PermissionError):
            coordinator.require_running(snapshot)
        coordinator.resume()
        with self.assertRaises(PermissionError):
            coordinator.require_running(snapshot)
        coordinator.require_running(coordinator.snapshot())

    def test_browser_automation_observes_shared_stop_event(self):
        coordinator = EmergencyStopCoordinator()
        browser = BrowserAutomation(cancellation_event=coordinator.snapshot().event)
        coordinator.stop()
        with self.assertRaises(BrowserAutomationError):
            browser._check_cancelled()

