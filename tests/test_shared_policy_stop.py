import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice.cancellation import EmergencyStopCoordinator
from vice.policy import PolicyBroker
from vice.database import initialize
from vice.agent import execute_approved


class SharedPolicyStopTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_patch = patch("vice.database.database_path", return_value=Path(self.temp.name) / "vice.db")
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)
        self.addCleanup(self.temp.cleanup)
        initialize()
        self.coordinator = EmergencyStopCoordinator()
        self.foreground = PolicyBroker(coordinator=self.coordinator)
        self.browser = PolicyBroker(coordinator=self.coordinator)

    def test_stop_from_one_service_invalidates_another_services_pending_approval(self):
        proposal = self.browser.propose_open("Notepad", ["notepad.exe"])
        self.foreground.stop()
        with self.assertRaisesRegex(PermissionError, "Emergency Stop"):
            self.browser.approve(proposal.action_id, proposal.fingerprint)

    def test_resume_does_not_revive_pre_stop_approval(self):
        proposal = self.browser.propose_open("Notepad", ["notepad.exe"])
        self.foreground.stop()
        self.foreground.resume()
        self.assertEqual(self.browser.pending_actions(), [])
        with self.assertRaisesRegex(PermissionError, "missing"):
            self.browser.approve(proposal.action_id, proposal.fingerprint)

    def test_active_approved_executor_checks_shared_stop_event_before_side_effect(self):
        proposal = self.browser.propose_open("Notepad", ["notepad.exe"])
        approved = self.browser.approve(proposal.action_id, proposal.fingerprint)
        cancel_event = self.coordinator.snapshot().event
        self.foreground.stop()
        with patch("vice.agent.launch_application") as launch:
            with self.assertRaisesRegex(InterruptedError, "Emergency Stop"):
                execute_approved(approved, cancel_event=cancel_event)
        launch.assert_not_called()

    def test_all_brokers_block_new_proposals_while_globally_stopped(self):
        self.foreground.stop()
        with self.assertRaises(PermissionError):
            self.browser.propose_open("Calculator", ["calc.exe"])
        self.foreground.resume()
        self.assertEqual(self.browser.propose_open("Calculator", ["calc.exe"]).target, "Calculator")


if __name__ == "__main__":
    unittest.main()
