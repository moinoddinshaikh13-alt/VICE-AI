import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from vice.agent import ActionExecutionResult
from vice.cancellation import EmergencyStopCoordinator

from vice.supplied_ui.vice_backend import WindowsActionBroker, recover_gaming_mode_checkpoint


class SuppliedGamingModeTests(unittest.TestCase):
    def test_custom_game_add_persists_only_user_added_entries(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        config = {"vice_ui_games": []}
        with patch("vice.supplied_ui.vice_backend.load_config", side_effect=lambda: config), patch(
            "vice.supplied_ui.vice_backend.discover_canonical_apps",
            return_value=[{"name": "Installed Game", "cmd": ["C:/Games/Installed.exe"], "is_game": True}],
        ), patch("vice.supplied_ui.vice_backend.save_config_updates") as save:
            self.assertTrue(broker.add_custom_game("My Game", "C:/Games/MyGame.exe"))
        save.assert_called_once_with({
            "vice_ui_games": [{
                "id": "my game", "name": "My Game",
                "command": "C:/Games/MyGame.exe", "source": "Custom",
            }]
        })

    def test_custom_game_add_rejects_duplicate_launch_target(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        config = {"vice_ui_games": []}
        with patch("vice.supplied_ui.vice_backend.load_config", side_effect=lambda: config), patch(
            "vice.supplied_ui.vice_backend.discover_canonical_apps",
            return_value=[{"name": "Installed Game", "cmd": ["C:/Games/Game.exe"], "is_game": True}],
        ), patch("vice.supplied_ui.vice_backend.save_config_updates") as save:
            self.assertFalse(broker.add_custom_game("Alias Name", "c:/games/game.exe"))
        save.assert_not_called()

    def test_remove_custom_game_removes_only_the_library_entry_not_game_files(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        config = {"vice_ui_games": [
            {"id": "mine", "name": "My Game", "command": "C:/Games/MyGame.exe", "source": "Custom"},
            {"id": "installed", "name": "Installed Game", "command": "C:/Games/Installed.exe", "source": "Installed game scanner"},
        ]}
        with patch("vice.supplied_ui.vice_backend.load_config", side_effect=lambda: config), patch(
            "vice.supplied_ui.vice_backend.save_config_updates"
        ) as save:
            self.assertTrue(broker.remove_custom_game("mine"))
        save.assert_called_once_with({
            "vice_ui_games": [config["vice_ui_games"][1]]
        })

    def test_remove_cannot_delete_an_installed_game_inventory_entry(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        config = {"vice_ui_games": [
            {"id": "installed", "name": "Installed Game", "command": "C:/Games/Installed.exe", "source": "Installed game scanner"}
        ]}
        with patch("vice.supplied_ui.vice_backend.load_config", return_value=config), patch(
            "vice.supplied_ui.vice_backend.save_config_updates"
        ) as save:
            self.assertFalse(broker.remove_custom_game("installed"))
        save.assert_not_called()


class GamingModeUiContractTests(unittest.TestCase):
    def test_unverified_game_launch_is_not_reported_as_success(self):
        import threading

        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._coordinator = EmergencyStopCoordinator()
        broker._cancel_event = threading.Event()
        broker._policy = SimpleNamespace(
            emergency_stopped=False,
            propose_open=lambda name, command: SimpleNamespace(
                action_id="test-action", fingerprint="test-fingerprint"
            ),
            approve=lambda action_id, fingerprint: SimpleNamespace(action_id=action_id, generation=0),
            pending_actions=lambda: [],
        )
        game = {
            "id": "test-game",
            "name": "Test Game",
            "command": ["C:/Games/TestGame.exe"],
        }
        resolution = SimpleNamespace(status="matched", application=game)
        execution = ActionExecutionResult(
            ActionExecutionResult.ACCEPTED_UNVERIFIED,
            "Windows accepted the launch request for Test Game, but no matching window was detected.",
        )
        with patch.object(broker, "discover_games", return_value=[game]), patch(
            "vice.supplied_ui.vice_backend.resolve_application", return_value=resolution
        ), patch("vice.supplied_ui.vice_backend.execute_approved", return_value=execution):
            ok, message = broker.launch_game("test-game", approved=True)

        self.assertFalse(ok)
        self.assertIn("couldn't verify", message.casefold())
        self.assertEqual(broker._policy.pending_actions(), [])

    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        cls.ui = (cls.root / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        cls.bootstrap = (cls.root / "vice" / "supplied_ui" / "main.py").read_text(encoding="utf-8")

    def test_game_library_is_a_searchable_responsive_icon_grid(self):
        self.assertIn("QListView.ViewMode.IconMode", self.ui)
        self.assertIn("QListView.ResizeMode.Adjust", self.ui)
        self.assertIn("QFileIconProvider()", self.ui)
        self.assertIn("self.games_search.textChanged.connect(self._filter_games)", self.ui)
        self.assertIn("self.games_list.itemClicked.connect(", self.ui)
        self.assertIn("self.games_empty_lbl", self.ui)

    def test_tile_launch_requires_clear_gaming_transition_confirmation_and_uses_policy_broker(self):
        launch = self.ui.split("    def _launch_game_by_id", 1)[1].split("    def _run_media_control", 1)[0]
        self.assertIn("self._gaming_mode_blocker()", launch)
        self.assertIn("QMessageBox.question", launch)
        self.assertIn("unload all resident Ollama models", launch)
        self.assertIn("close after the game starts", launch)
        prepare = self.ui.split("    def _prepare_and_launch_game", 1)[1].split("    def _launch_game_by_id", 1)[0]
        self.assertIn("self.broker.launch_game(game_id, approved=True)", prepare)
        self.assertIn("self.ollama.unload_all_models()", prepare)

    def test_launch_selected_game_button_has_a_real_handler_and_delegates_to_safe_flow(self):
        handler = self.ui.split("    def _launch_selected_game", 1)[1].split(
            "    def _launch_game_by_id", 1
        )[0]
        self.assertIn("self.games_list.currentItem()", handler)
        self.assertIn("Qt.ItemDataRole.UserRole", handler)
        self.assertIn("self._launch_game_by_id(game_id)", handler)
        self.assertIn("self.open_game_btn.clicked.connect(self._launch_selected_game)", self.ui)

    def test_clicking_game_tile_launches_and_context_menu_can_remove_custom_entries(self):
        self.assertIn("self.games_list.itemClicked.connect(", self.ui)
        self.assertIn("self.games_list.customContextMenuRequested.connect(self._show_game_context_menu)", self.ui)
        self.assertIn('menu.addAction("Remove from VICE Library")', self.ui)
        self.assertIn("self.games_list.itemSelectionChanged.connect(self._update_game_action_buttons)", self.ui)

    def test_gaming_transition_pauses_scheduler_checkpoints_and_closes_gracefully(self):
        self.assertIn('"workflow_scheduler_paused": True', self.ui)
        self.assertIn('"vice_gaming_transition": checkpoint', self.ui)
        self.assertIn("if self.close():", self.ui)
        self.assertIn("self._rollback_gaming_transition_checkpoint()", self.ui)
        self.assertIn("self._stop_and_wait_for_worker", self.ui)
        self.assertIn("self.broker.shutdown()", self.ui)
        self.assertIn("self._gaming_transition_pending and not self._gaming_shutdown_requested", self.ui)
        self.assertIn("Gaming Mode is preparing the selected game", self.ui)

    def test_unsent_composer_and_document_data_block_gaming_transition(self):
        blocker = self.ui.split("    def _gaming_mode_blocker", 1)[1].split("    def _rollback_gaming_transition_checkpoint", 1)[0]
        self.assertIn("self._inference_workers", blocker)
        self.assertIn("self.browser_worker", blocker)
        self.assertIn("self.document_worker", blocker)
        self.assertIn("chat_input", blocker)
        self.assertIn("voice_input", blocker)
        self.assertIn("document_output", blocker)

    def test_document_workspace_can_be_cleared_only_after_export_confirmation(self):
        self.assertIn('QPushButton("Clear Workspace")', self.ui)
        clear = self.ui.split("    def _clear_document_workspace", 1)[1].split("    def _open_document_export", 1)[0]
        self.assertIn("Export anything you need first", clear)
        self.assertIn("self.document_output.clear()", clear)
        self.assertIn("No source files or exports will be deleted", clear)

    def test_bootstrap_recovers_scheduler_checkpoint_before_showing_vice(self):
        self.assertIn("recover_gaming_mode_checkpoint()", self.bootstrap)
        self.assertLess(
            self.bootstrap.index("recover_gaming_mode_checkpoint()"),
            self.bootstrap.index("window = ViceMainWindow()"),
        )

class GamingCheckpointRecoveryTests(unittest.TestCase):
    def test_restores_previous_scheduler_preference_after_gaming_exit(self):
        config = {
            "workflow_scheduler_paused": True,
            "vice_gaming_transition": {
                "previous_workflow_scheduler_paused": False,
                "model": "qwen3:4b",
            },
        }
        with patch("vice.supplied_ui.vice_backend.load_config", return_value=config), patch(
            "vice.supplied_ui.vice_backend.save_config_updates"
        ) as save:
            self.assertTrue(recover_gaming_mode_checkpoint())
        save.assert_called_once_with({
            "vice_gaming_transition": None,
            "workflow_scheduler_paused": False,
        })

    def test_preserves_a_scheduler_pause_that_preceded_gaming_mode(self):
        config = {
            "workflow_scheduler_paused": True,
            "vice_gaming_transition": {
                "previous_workflow_scheduler_paused": True,
            },
        }
        with patch("vice.supplied_ui.vice_backend.load_config", return_value=config), patch(
            "vice.supplied_ui.vice_backend.save_config_updates"
        ) as save:
            self.assertTrue(recover_gaming_mode_checkpoint())
        save.assert_called_once_with({
            "vice_gaming_transition": None,
            "workflow_scheduler_paused": True,
        })

    def test_does_not_mutate_config_without_a_gaming_checkpoint(self):
        with patch("vice.supplied_ui.vice_backend.load_config", return_value={}), patch(
            "vice.supplied_ui.vice_backend.save_config_updates"
        ) as save:
            self.assertFalse(recover_gaming_mode_checkpoint())
        save.assert_not_called()


if __name__ == "__main__":
    unittest.main()
