import unittest
from unittest.mock import patch

from vice.supplied_ui.vice_backend import WindowsActionBroker


class SuppliedGameLibraryTests(unittest.TestCase):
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
