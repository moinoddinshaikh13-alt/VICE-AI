import unittest
from types import SimpleNamespace
from unittest.mock import patch

from vice.supplied_ui.vice_backend import WindowsActionBroker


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

    def test_discover_games_merges_saved_entries_with_verified_installed_games(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        with patch("vice.supplied_ui.vice_backend.load_config", return_value={
            "vice_ui_games": [
                {"id": "custom", "name": "Custom Game", "command": "C:/Games/Custom.exe", "source": "Custom"}
            ]
        }), patch("vice.apps.discover_installed_games", return_value={
            "ea sports fc 26": ["C:/Games/FC26.exe"],
            "custom game": ["C:/Games/Other.exe"],
        }):
            games = broker.discover_games()
        self.assertEqual(len(games), 2)
        scanned = next(item for item in games if item["id"] == "ea sports fc 26")
        self.assertEqual(scanned["command"], "C:/Games/FC26.exe")
        self.assertEqual(scanned["source"], "Installed game scanner")
        self.assertEqual(games[0]["command"], "C:/Games/Custom.exe")


if __name__ == "__main__":
    unittest.main()
