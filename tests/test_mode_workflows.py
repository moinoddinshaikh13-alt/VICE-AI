import unittest

from vice.mode_workflows import MODE_IDS, MODE_STEPS, ModeWorkflowCoordinator


class ModeWorkflowCoordinatorTests(unittest.TestCase):
    def test_mode_registry_covers_all_six_environment_modes(self):
        self.assertEqual(
            MODE_IDS, {"standard", "gaming", "work", "study", "coding", "relax"}
        )
        self.assertEqual(set(MODE_STEPS), MODE_IDS)
        self.assertTrue(all(MODE_STEPS.values()))

    def test_first_nonstandard_mode_captures_one_original_environment_snapshot(self):
        coordinator = ModeWorkflowCoordinator()
        snapshot = {
            "response_mode": "quick",
            "think_mode": False,
            "study_seconds": 725,
            "study_running": False,
        }
        transition = coordinator.begin_transition("study", snapshot)
        self.assertTrue(transition.changed)
        self.assertEqual(coordinator.active_mode, "study")
        self.assertEqual(coordinator.session, snapshot)
        self.assertIsNone(transition.restore_snapshot)

    def test_switching_modes_retains_original_snapshot_not_intermediate_state(self):
        coordinator = ModeWorkflowCoordinator()
        original = {"response_mode": "quick", "power_scheme": "old-guid"}
        coordinator.begin_transition("work", original)
        coordinator.begin_transition("coding", {"response_mode": "think"})
        self.assertEqual(coordinator.session, original)

    def test_return_to_standard_returns_snapshot_and_clears_session(self):
        coordinator = ModeWorkflowCoordinator()
        original = {"response_mode": "quick", "study_seconds": 900}
        coordinator.begin_transition("study", original)
        transition = coordinator.begin_transition("standard")
        self.assertEqual(transition.restore_snapshot, original)
        self.assertEqual(coordinator.active_mode, "standard")
        self.assertIsNone(coordinator.session)

    def test_failed_transition_can_restore_previous_mode_and_snapshot(self):
        coordinator = ModeWorkflowCoordinator()
        original = {"response_mode": "quick"}
        coordinator.begin_transition("work", original)
        token = coordinator.begin_transition("relax")
        coordinator.rollback(token)
        self.assertEqual(coordinator.active_mode, "work")
        self.assertEqual(coordinator.session, original)

    def test_same_mode_is_idempotent(self):
        coordinator = ModeWorkflowCoordinator("study", {"study_seconds": 500})
        token = coordinator.begin_transition("study", {"study_seconds": 100})
        self.assertFalse(token.changed)
        self.assertEqual(coordinator.session, {"study_seconds": 500})

    def test_unknown_mode_is_rejected_without_mutation(self):
        coordinator = ModeWorkflowCoordinator()
        with self.assertRaises(ValueError):
            coordinator.begin_transition("unknown", {})
        self.assertEqual(coordinator.active_mode, "standard")
        self.assertIsNone(coordinator.session)

    def test_reset_to_standard_returns_and_clears_recovery_snapshot(self):
        coordinator = ModeWorkflowCoordinator("relax", {"power_scheme": "saved-guid"})
        snapshot = coordinator.reset_to_standard()
        self.assertEqual(snapshot, {"power_scheme": "saved-guid"})
        self.assertEqual(coordinator.active_mode, "standard")
        self.assertIsNone(coordinator.session)


if __name__ == "__main__":
    unittest.main()
