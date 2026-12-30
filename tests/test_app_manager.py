import unittest
from unittest.mock import patch

from vice.app_manager import ApplicationManager, launch_verification_timeout
from vice.app_catalog import get_orphaned_application_aliases
from vice.task_planner import application_launch_mode
from vice.cancellation import EmergencyStopCoordinator
from vice.policy import PolicyBroker


class ApplicationManagerTests(unittest.TestCase):
    def setUp(self):
        self.coordinator = EmergencyStopCoordinator()
        self.policy = PolicyBroker(coordinator=self.coordinator)
        self.manager = ApplicationManager(self.policy, coordinator=self.coordinator)

    def test_propose_launch_uses_exact_canonical_target(self):
        records = [{
            "id": "stable-app-id",
            "name": "Example Editor",
            "cmd": [r"C:\\Program Files\\Example\\editor.exe"],
            "is_game": False,
        }]
        with patch("vice.database.log_event"):
            resolution, proposal = self.manager.propose_launch("example editor", records)
        self.assertEqual(resolution.status, "matched")
        self.assertIsNotNone(proposal)
        self.assertEqual(proposal.operation, "open_application")
        self.assertEqual(proposal.target, "Example Editor")
        self.assertEqual(proposal.parameters, (r"C:\\Program Files\\Example\\editor.exe",))
        self.assertEqual(proposal.identity, f"{resolution.application['id']}|executable")


    def test_application_identity_changes_the_approval_fingerprint(self):
        with patch("vice.database.log_event"):
            first = self.policy.propose_open(
                "Example Editor", ["editor.exe"], application_id="app-one", launch_kind="executable"
            )
            second = self.policy.propose_open(
                "Example Editor", ["editor.exe"], application_id="app-two", launch_kind="executable"
            )
        self.assertNotEqual(first.fingerprint, second.fingerprint)
        self.assertEqual(first.identity, "app-one|executable")
        self.assertEqual(second.identity, "app-two|executable")

    def test_launch_proposal_can_bind_a_validated_extra_argument(self):
        record = {
            "id": "web-editor",
            "name": "Example Editor",
            "cmd": [r"C:\\Program Files\\Example\\editor.exe"],
            "launch_targets": [{"cmd": [r"C:\\Program Files\\Example\\editor.exe"], "kind": "executable"}],
        }
        with patch("vice.database.log_event"):
            proposal = self.manager.propose_launch_record(
                record, "Example Editor",
                command_override=[r"C:\\Program Files\\Example\\editor.exe", "https://example.test"],
            )
        self.assertEqual(proposal.parameters[-1], "https://example.test")
        self.assertEqual(proposal.identity, "web-editor|executable")


    def test_shortcut_working_directory_is_bound_to_approval_and_execution(self):
        record = {
            "id": "shortcut-app",
            "name": "Shortcut App",
            "cmd": [r"C:\\Program Files\\Shortcut App\\app.exe"],
            "launch_targets": [{
                "cmd": [r"C:\\Program Files\\Shortcut App\\app.exe"],
                "kind": "executable",
                "working_directory": r"C:\\Users\\Test\\Shortcut App",
            }],
        }
        with patch("vice.database.log_event"):
            proposal = self.manager.propose_launch_record(record, "Shortcut App")
        self.assertEqual(proposal.working_directory, r"C:\\Users\\Test\\Shortcut App")
        with patch("vice.database.log_event"):
            changed = self.policy.propose_open(
                "Shortcut App", proposal.parameters,
                application_id="shortcut-app", launch_kind="executable",
                working_directory=r"C:\\Different",
            )
        self.assertNotEqual(proposal.fingerprint, changed.fingerprint)

    def test_orphaned_aliases_remain_visible_but_uninstalled(self):
        records = [{"id": "installed-id", "name": "Installed App", "aliases": []}]
        saved = {
            "installed-id": ["current alias"],
            "removed-app-id": ["old spoken name"],
        }
        orphaned = get_orphaned_application_aliases(records, saved)
        self.assertEqual(len(orphaned), 1)
        self.assertEqual(orphaned[0]["id"], "removed-app-id")
        self.assertEqual(orphaned[0]["aliases"], ["old spoken name"])
        self.assertFalse(orphaned[0]["installed"])

    def test_ambiguous_launch_does_not_create_proposal(self):
        records = [
            {"id": "one", "name": "Example Editor", "cmd": ["C:/One/editor.exe"]},
            {"id": "two", "name": "Example Editor", "cmd": ["D:/Two/editor.exe"]},
        ]
        with patch("vice.database.log_event") as log_event:
            resolution, proposal = self.manager.propose_launch("Example Editor", records)
        self.assertEqual(resolution.status, "ambiguous")
        self.assertIsNone(proposal)
        log_event.assert_not_called()

    def test_game_record_command_is_supported_for_approved_launch(self):
        with patch("vice.database.log_event"):
            proposal = self.manager.propose_launch_record({
                "id": "game-one",
                "name": "Example Game",
                "command": ["steam://rungameid/12345"],
            })
        self.assertEqual(proposal.parameters, ("steam://rungameid/12345",))

    def test_explicit_new_window_phrase_selects_new_window_mode(self):
        self.assertEqual(application_launch_mode("open Chrome in a new window"), "new_window")
        self.assertEqual(application_launch_mode("open Chrome"), "default")

    def test_explicit_new_window_mode_is_fingerprinted(self):
        with patch("vice.database.log_event"):
            default = self.policy.propose_open("Example Editor", ["editor.exe"], application_id="app-id")
            separate = self.policy.propose_open(
                "Example Editor", ["editor.exe"], application_id="app-id", launch_mode="new_window"
            )
        self.assertEqual(default.launch_mode, "default")
        self.assertEqual(separate.launch_mode, "new_window")
        self.assertNotEqual(default.fingerprint, separate.fingerprint)

    def test_launch_verification_timeout_is_kind_aware_and_bounded(self):
        self.assertEqual(launch_verification_timeout(type("P", (), {
            "parameters": ("steam://rungameid/12345",), "identity": "game-id|game_steam_uri",
        })()), 40.0)
        self.assertEqual(launch_verification_timeout(type("P", (), {
            "parameters": ("explorer.exe", r"shell:AppsFolder\\Vendor.App!App"),
            "identity": "app-id|aumid",
        })()), 20.0)
        self.assertEqual(launch_verification_timeout(type("P", (), {
            "parameters": ("editor.exe",), "identity": "app-id|executable",
        })()), 12.0)

    def test_stale_generation_is_rejected_before_executor(self):
        with patch("vice.database.log_event"):
            proposal = self.policy.propose_open("Example Editor", ["editor.exe"])
        self.coordinator.stop()
        self.coordinator.resume()
        with patch("vice.agent.execute_approved") as executor:
            with self.assertRaisesRegex(InterruptedError, "Emergency Stop"):
                self.manager.execute_approved(proposal)
        executor.assert_not_called()

    def test_manager_rejects_non_application_operations(self):
        class Proposal:
            operation = "copy_file"
            generation = 0
        with self.assertRaisesRegex(PermissionError, "only executes"):
            self.manager.execute_approved(Proposal())


    def test_emergency_stop_racing_after_manager_check_cancels_executor_before_side_effect(self):
        with patch("vice.database.log_event"):
            proposal = self.policy.propose_open("Example Editor", ["editor.exe"])

        side_effects = []

        def racing_executor(approved, *, cancel_event):
            # Model Emergency Stop arriving after ApplicationManager's initial
            # generation check but before the executor performs the OS action.
            self.coordinator.stop()
            if cancel_event.is_set():
                raise InterruptedError("Emergency Stop cancelled the pending execution.")
            side_effects.append(approved.target)

        with self.assertRaisesRegex(InterruptedError, "Emergency Stop"):
            self.manager.execute_approved(proposal, executor=racing_executor)
        self.assertEqual(side_effects, [])


if __name__ == "__main__":
    unittest.main()
