import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from vice.agent import ActionExecutionResult
from vice.cancellation import EmergencyStopCoordinator
from vice.supplied_ui.vice_backend import WindowsActionBroker
from vice.supplied_ui.game_library import (
    game_icon_source, game_launch_identity, is_supported_game_label,
    merge_game_entries,
)


class SuppliedGameLibraryTests(unittest.TestCase):
    def test_unknown_game_returns_close_matches_instead_of_silent_empty_library(self):
        import threading
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = SimpleNamespace(emergency_stopped=False)
        broker._cancel_event = threading.Event()
        with patch.object(broker, "discover_games", return_value=[
            {"id": "ea sports fc 26", "name": "EA Sports FC 26", "command": "C:/Games/FC26.exe"}
        ]):
            ok, message = broker.launch_game("EA Sport FC 26", approved=False)
        self.assertFalse(ok)
        self.assertIn("EA Sports FC 26", message)

    def test_fc_alias_resolves_to_installed_ea_game_before_confirmation(self):
        import threading
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = SimpleNamespace(emergency_stopped=False)
        broker._cancel_event = threading.Event()
        with patch.object(broker, "discover_games", return_value=[
            {"id": "ea sports fc 26", "name": "EA Sports FC 26", "command": "C:/Games/FC26.exe"}
        ]):
            ok, message = broker.launch_game("fc", approved=False)
        self.assertFalse(ok)
        self.assertIn("explicit confirmation", message)

    def test_discover_games_preserves_multi_argument_packaged_launch_target(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        with patch("vice.supplied_ui.vice_backend.load_config", return_value={"vice_ui_games": []}), patch(
            "vice.supplied_ui.vice_backend.discover_canonical_apps",
            return_value=[{"name": "Example Game", "cmd": ["explorer.exe", "shell:AppsFolder" + chr(92) + "Publisher.Game!App"], "is_game": True}],
        ):
            games = broker.discover_games()
        self.assertEqual(
            games[0]["command"],
            ["explorer.exe", "shell:AppsFolder" + chr(92) + "Publisher.Game!App"],
        )

    def test_launch_game_passes_all_packaged_launch_arguments_through_policy(self):
        import threading
        from types import SimpleNamespace

        captured = {}
        def propose_open(name, command):
            captured["name"] = name
            captured["command"] = command
            return SimpleNamespace(action_id="approval-1", fingerprint="fingerprint-1")
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._coordinator = EmergencyStopCoordinator()
        broker._cancel_event = threading.Event()
        broker._policy = SimpleNamespace(
            emergency_stopped=False,
            propose_open=propose_open,
            approve=lambda action_id, fingerprint: SimpleNamespace(action_id=action_id, generation=0),
        )
        command = ["explorer.exe", "shell:AppsFolder" + chr(92) + "Publisher.Game!App"]
        with patch.object(broker, "discover_games", return_value=[
            {"id": "example game", "name": "Example Game", "command": command}
        ]), patch(
            "vice.supplied_ui.vice_backend.execute_approved",
            return_value=ActionExecutionResult(
                ActionExecutionResult.COMPLETED_VERIFIED, "launched"
            ),
        ):
            ok, message = broker.launch_game("example game", approved=True)
        self.assertTrue(ok)
        self.assertEqual(captured["name"], "Example Game")
        self.assertEqual(captured["command"], command)
        self.assertIn("launched", message)

    def test_discover_games_merges_saved_entries_with_verified_installed_games(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        with patch("vice.supplied_ui.vice_backend.load_config", return_value={
            "vice_ui_games": [
                {"id": "custom", "name": "Custom Game", "command": "C:/Games/Custom.exe", "source": "Custom"}
            ]
        }), patch("vice.supplied_ui.vice_backend.discover_canonical_apps", return_value=[
            {"name": "EA SPORTS FC 26", "cmd": ["C:/Games/FC26.exe"], "is_game": True},
            {"name": "Custom Game", "cmd": ["C:/Games/Other.exe"], "is_game": True},
        ]):
            games = broker.discover_games()
        self.assertEqual(len(games), 2)
        scanned = next(item for item in games if item["id"] == "ea sports fc 26")
        self.assertEqual(scanned["command"], "C:/Games/FC26.exe")
        self.assertEqual(scanned["source"], "Installed game scanner")
        self.assertEqual(games[0]["command"], "C:/Games/Custom.exe")




class GameLibraryNormalizationTests(unittest.TestCase):
    def test_merges_installed_games_and_preserves_custom_entries(self):
        saved = [{
            "id": "custom", "name": "Custom Game",
            "command": "C:/Games/Custom.exe", "source": "Custom",
        }]
        discovered = {
            "custom game alias": ["c:/games/custom.exe"],
            "ea sports fc 26": ["C:/Games/FC26.exe"],
        }
        merged = merge_game_entries(saved, discovered)
        self.assertEqual([item["name"] for item in merged], ["Custom Game", "Ea Sports Fc 26"])
        self.assertEqual(merged[0]["command"], "C:/Games/Custom.exe")
        self.assertEqual(merged[1]["source"], "Installed game scanner")

    def test_deduplicates_by_normalized_name_and_stable_executable_identity(self):
        entries = merge_game_entries([], {
            "Example Game": ["C:/Games/Example.exe"],
            "example game": ["D:/Different/Example.exe"],
            "Different Label": ["c:/games/example.exe"],
        })
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["name"], "Example Game")

    def test_deduplicates_packaged_apps_by_aumid(self):
        command = ["explorer.exe", "shell:AppsFolder" + chr(92) + "Publisher.Game!App"]
        entries = merge_game_entries(
            [{"id": "custom", "name": "Game", "command": command, "source": "Custom"}],
            {"game alias": command},
        )
        self.assertEqual(len(entries), 1)
        self.assertEqual(game_launch_identity(entries[0]), "aumid:publisher.game!app")

    def test_support_components_are_hidden_but_custom_entries_are_preserved(self):
        self.assertFalse(is_supported_game_label("Microsoft Visual C++ Redistributable"))
        self.assertFalse(is_supported_game_label("Example Game Setup"))
        self.assertTrue(is_supported_game_label("EA SPORTS FC 26"))
        entries = merge_game_entries(
            [{"id": "custom", "name": "Example Game Setup", "command": "C:/Games/Setup.exe", "source": "Custom"}],
            {"Example Game Setup": ["C:/Support/Setup.exe"]},
        )
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["source"], "Custom")

    def test_icon_source_returns_existing_executable_and_falls_back_for_steam_without_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "Game.exe"
            executable.write_bytes(b"placeholder")
            self.assertEqual(
                game_icon_source({"command": str(executable)}), str(executable)
            )
        with patch("vice.apps._steam_install_roots", return_value=[]):
            self.assertEqual(
                game_icon_source({"command": "steam://rungameid/123"}), ""
            )

    def test_identity_is_stable_for_steam_and_case_insensitive_paths(self):
        self.assertEqual(
            game_launch_identity({"command": "steam://rungameid/123"}),
            "steam:123",
        )
        self.assertEqual(
            game_launch_identity({"command": "C:/Games/Game.exe"}),
            game_launch_identity({"command": "c:/games/game.exe"}),
        )


if __name__ == "__main__":
    unittest.main()
