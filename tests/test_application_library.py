import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice.supplied_ui.vice_backend import WindowsActionBroker

from vice.supplied_ui.application_library import (
    application_icon_source,
    application_launch_identity,
    filter_application_entries,
    merge_application_entries,
)


class ApplicationLibraryTests(unittest.TestCase):
    def test_deduplicates_start_menu_registry_aliases_by_executable_identity(self):
        entries = [
            {"id": "Google Chrome", "name": "Google Chrome", "cmd": [r"C:\Apps\Chrome\chrome.exe"]},
            {"id": "Chrome", "name": "Chrome", "cmd": [r"c:\apps\chrome\chrome.exe"]},
        ]
        merged = merge_application_entries(entries)
        self.assertEqual(len(merged), 1)
        self.assertEqual(
            application_launch_identity(merged[0]),
            application_launch_identity(entries[1]),
        )

    def test_prefers_normal_app_alias_over_help_alias_for_same_executable(self):
        entries = [
            {"id": "7-Zip Help", "name": "7-Zip Help", "cmd": [r"C:\Apps\7-Zip\7zFM.exe"]},
            {"id": "7-Zip File Manager", "name": "7-Zip File Manager", "cmd": [r"C:\Apps\7-Zip\7zFM.exe"]},
        ]
        merged = merge_application_entries(entries)
        self.assertEqual([item["name"] for item in merged], ["7-Zip File Manager"])

    def test_support_tools_remain_available_when_explicitly_included(self):
        entries = merge_application_entries([
            {"id": "7-Zip Help", "name": "7-Zip Help", "cmd": [r"C:\Apps\7-Zip\help.exe"]},
            {"id": "Device Manager", "name": "Device Manager", "cmd": ["mmc.exe", "devmgmt.msc"]},
            {"id": "Notepad", "name": "Notepad", "cmd": ["notepad.exe"]},
        ])
        self.assertEqual(
            [item["name"] for item in filter_application_entries(entries)],
            ["Notepad"],
        )
        self.assertEqual(
            {item["name"] for item in filter_application_entries(entries, include_support=True)},
            {"7-Zip Help", "Device Manager", "Notepad"},
        )

    def test_search_is_case_insensitive_and_filters_the_selected_catalog(self):
        entries = merge_application_entries([
            {"id": "Notepad", "name": "Notepad", "cmd": ["notepad.exe"]},
            {"id": "Paint", "name": "Paint", "cmd": ["mspaint.exe"]},
        ])
        self.assertEqual(
            [item["name"] for item in filter_application_entries(entries, "PAI")],
            ["Paint"],
        )

    def test_game_entries_stay_in_gaming_mode_even_when_support_tools_are_shown(self):
        entries = merge_application_entries([
            {"id": "Notepad", "name": "Notepad", "cmd": ["notepad.exe"]},
            {"id": "Game", "name": "Game", "cmd": ["C:/Games/Game.exe"], "is_game": True},
        ])
        self.assertEqual(
            [item["name"] for item in filter_application_entries(entries, include_support=True)],
            ["Notepad"],
        )

    def test_packaged_application_identity_uses_aumid(self):
        app = {"name": "Example", "cmd": ["explorer.exe", "shell:AppsFolder\\Publisher.App!Main"]}
        self.assertEqual(application_launch_identity(app), "aumid:publisher.app!main")

    def test_explorer_folder_targets_do_not_collapse_into_one_application(self):
        downloads = {"name": "Downloads", "cmd": ["explorer.exe", "C:/Users/Test/Downloads"]}
        documents = {"name": "Documents", "cmd": ["explorer.exe", "C:/Users/Test/Documents"]}
        self.assertNotEqual(
            application_launch_identity(downloads),
            application_launch_identity(documents),
        )

    def test_icon_source_returns_existing_executable_and_falls_back_when_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "Example.exe"
            executable.write_bytes(b"icon source placeholder")
            self.assertEqual(
                application_icon_source({"cmd": [str(executable)]}),
                str(executable),
            )
        self.assertEqual(
            application_icon_source({"cmd": [r"C:\Missing\Example.exe"]}),
            "",
        )
        self.assertEqual(
            application_icon_source({"cmd": ["explorer.exe", "shell:AppsFolder\\Publisher.App!Main"]}),
            "",
        )


    def test_backend_marks_discovered_games_for_the_separate_gaming_presentation(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        with patch(
            "vice.supplied_ui.vice_backend.discover_applications",
            return_value={
                "Notepad": ["notepad.exe"],
                "Example Game": ["steam://rungameid/12345"],
            },
        ), patch(
            "vice.supplied_ui.vice_backend.discover_installed_games",
            return_value={"example game": ["steam://rungameid/12345"]},
        ):
            entries = broker.discover_apps()
        by_name = {item["name"]: item for item in entries}
        self.assertFalse(by_name["Notepad"]["is_game"])
        self.assertEqual(by_name["Notepad"]["category"], "Installed application")
        self.assertTrue(by_name["Example Game"]["is_game"])
        self.assertEqual(by_name["Example Game"]["category"], "Installed game")


    def test_launcher_scan_failure_reenables_rescan_and_empty_grid_starts_hidden(self):
        source = (Path(__file__).resolve().parents[1] / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        failed = source.split("    def _on_background_failed(", 1)[1].split("    def ", 1)[0]
        self.assertIn('elif job_id == "apps":\\n            self.apps_rescan_btn.setEnabled(True)', failed)
        page = source.split("    def _build_applications_page(", 1)[1].split("    def ", 1)[0]
        self.assertIn("self.apps_list.setVisible(False)", page)

    def test_launcher_click_uses_stable_item_data_and_shared_verified_launch_path(self):
        source = (Path(__file__).resolve().parents[1] / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        launch = source.split("    def _launch_selected_app(", 1)[1].split("    def ", 1)[0]
        self.assertIn("item.data(Qt.ItemDataRole.UserRole + 2)", launch)
        self.assertIn("explicit_user_selection=True", launch)
        confirm = source.split("    def _confirm_app_launch(", 1)[1].split("    def ", 1)[0]
        self.assertIn("self.broker.launch_app(", confirm)
        self.assertIn("if not explicit_user_selection and requires_confirmation_for_request", confirm)


if __name__ == "__main__":
    unittest.main()
