import unittest
from pathlib import Path
from unittest.mock import patch

from vice.supplied_ui.vice_backend import WindowsActionBroker

from vice.supplied_ui.application_library import (
    application_launch_identity,
    filter_application_entries,
    merge_application_entries,
)


class ApplicationLibraryTests(unittest.TestCase):
    def test_same_aumid_collapses_different_windows_launch_commands(self):
        entries = [
            {"name": "Calculator", "cmd": ["explorer.exe", r"shell:AppsFolder\\Microsoft.WindowsCalculator_8wekyb3d8bbwe!App"], "package_id": "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App"},
            {"name": "Calculator", "cmd": ["C:/WindowsApps/Calculator/calc.exe"], "package_id": "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App"},
        ]
        merged = merge_application_entries(entries)
        self.assertEqual(len(merged), 1)
        self.assertEqual(application_launch_identity(merged[0]), "aumid:microsoft.windowscalculator_8wekyb3d8bbwe!app")

    def test_distinct_aumids_in_one_package_remain_distinct(self):
        entries = [
            {"name": "Example App", "cmd": ["explorer.exe", r"shell:AppsFolder\\Vendor.Example!Main"], "package_id": "Vendor.Example!Main"},
            {"name": "Example App", "cmd": ["explorer.exe", r"shell:AppsFolder\\Vendor.Example!Settings"], "package_id": "Vendor.Example!Settings"},
        ]
        self.assertEqual(len(merge_application_entries(entries)), 2)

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

    def test_same_launch_target_preserves_secondary_display_labels_as_aliases(self):
        merged = merge_application_entries([
            {"id": "Google Chrome", "name": "Google Chrome", "cmd": [r"C:\\Apps\\Chrome\\chrome.exe"]},
            {"id": "Chrome", "name": "Chrome", "cmd": [r"C:\\Apps\\Chrome\\chrome.exe"]},
        ])
        self.assertEqual(len(merged), 1)
        self.assertIn("Chrome", merged[0]["aliases"])
        from vice.application_resolver import resolve_application
        resolution = resolve_application("Chrome", merged, aliases={})
        self.assertEqual(resolution.status, "matched")
        self.assertEqual(resolution.application["name"], "Google Chrome")

    def test_conflicting_metadata_for_same_launch_target_is_not_guessed(self):
        merged = merge_application_entries([
            {"id": "Example", "name": "Example", "cmd": [r"C:\\Apps\\Example.exe"], "publisher": "Vendor A"},
            {"id": "Example Alias", "name": "Example Alias", "cmd": [r"C:\\Apps\\Example.exe"], "publisher": "Vendor B"},
        ])
        self.assertEqual(len(merged), 1)
        self.assertNotIn("publisher", merged[0])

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

    def test_shortcut_and_executable_reconcile_by_resolved_target(self):
        shortcut = {
            "id": "Example Shortcut", "name": "Example Shortcut",
            "cmd": [r"C:\Start Menu\Example.lnk"],
            "shortcut_target": r"C:\Apps\Example.exe",
        }
        executable = {
            "id": "Example", "name": "Example",
            "cmd": [r"c:\apps\example.exe"],
        }
        self.assertEqual(
            application_launch_identity(shortcut),
            application_launch_identity(executable),
        )
        merged = merge_application_entries([shortcut, executable])
        self.assertEqual(len(merged), 1)
        self.assertIn("Example", merged[0].get("aliases", []))

    def test_same_executable_with_distinct_arguments_keeps_distinct_launch_identities(self):
        standard = {"name": "MySQL Client", "cmd": ["C:/MySQL/mysql.exe", "--defaults-file=standard.ini"]}
        unicode = {"name": "MySQL Client Unicode", "cmd": ["c:/mysql/mysql.exe", "--defaults-file=unicode.ini"]}
        self.assertNotEqual(
            application_launch_identity(standard),
            application_launch_identity(unicode),
        )
        self.assertEqual(len(merge_application_entries([standard, unicode])), 2)

    def test_launch_argument_values_are_not_case_folded(self):
        upper = {"name": "Browser Shortcut", "cmd": ["C:/Apps/browser.exe", "https://example.test/Case"]}
        lower = {"name": "Browser Shortcut", "cmd": ["c:/apps/browser.exe", "https://example.test/case"]}
        self.assertNotEqual(
            application_launch_identity(upper),
            application_launch_identity(lower),
        )
        self.assertEqual(len(merge_application_entries([upper, lower])), 2)

    def test_shortcut_and_executable_merge_only_when_arguments_match(self):
        shortcut = {
            "name": "Google Chrome",
            "cmd": ["C:/Start Menu/Chrome.lnk"],
            "shortcut_target": "C:/Apps/Chrome/chrome.exe",
            "shortcut_arguments": "--profile-directory=Default",
        }
        executable = {
            "name": "Chrome",
            "cmd": ["c:/apps/chrome/chrome.exe", "--profile-directory=Default"],
        }
        different_profile = {
            "name": "Chrome Work",
            "cmd": ["C:/Apps/Chrome/chrome.exe", "--profile-directory=Work"],
        }
        self.assertEqual(application_launch_identity(shortcut), application_launch_identity(executable))
        self.assertEqual(len(merge_application_entries([shortcut, executable, different_profile])), 2)

    def test_chrome_and_calculator_spoken_names_resolve_after_duplicate_route_merge(self):
        from vice.application_resolver import resolve_application
        entries = merge_application_entries([
            {
                "name": "Google Chrome", "cmd": ["C:/Apps/Chrome/chrome.exe"],
                "aliases": ["Chrome Browser"],
            },
            {"name": "Chrome", "cmd": ["c:/apps/chrome/chrome.exe"]},
            {"name": "Calculator", "cmd": ["C:/Windows/System32/calc.exe"]},
            {"name": "Calc", "cmd": ["c:/windows/system32/calc.exe"]},
        ])
        self.assertEqual(len(entries), 2)
        for query, expected in (("chrome", "Google Chrome"), ("Google Chrome", "Google Chrome"),
                                ("calc", "Calculator"), ("Calculator", "Calculator")):
            result = resolve_application(query, entries, aliases={})
            self.assertEqual(result.status, "matched", query)
            self.assertEqual(result.application["name"], expected)

    def test_same_executable_without_arguments_still_deduplicates(self):
        first = {"name": "Google Chrome", "cmd": ["C:/Apps/Chrome/chrome.exe"]}
        second = {"name": "Chrome", "cmd": ["c:/apps/chrome/chrome.exe"]}
        self.assertEqual(application_launch_identity(first), application_launch_identity(second))
        self.assertEqual(len(merge_application_entries([first, second])), 1)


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

    def test_removed_application_catalog_has_no_icon_loader_but_gaming_icons_remain(self):
        source = (Path(__file__).resolve().parents[1] / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        library = (Path(__file__).resolve().parents[1] / "vice" / "supplied_ui" / "application_library.py").read_text(encoding="utf-8")
        self.assertNotIn("def _application_icon(", source)
        self.assertNotIn("_apps_icon_provider", source)
        self.assertNotIn("_apps_icon_cache", source)
        self.assertNotIn("application_icon_source", source)
        self.assertNotIn("application_icon_source", library)
        self.assertIn("self._game_icon_provider = QFileIconProvider()", source)
        self.assertIn("def _game_icon(self, game):", source)


    def test_backend_marks_discovered_games_for_the_separate_gaming_presentation(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        with patch(
            "vice.supplied_ui.vice_backend.discover_application_records",
            return_value=[
                {"id": "Notepad", "name": "Notepad", "cmd": ["notepad.exe"]},
                {"id": "Example Game", "name": "Example Game", "cmd": ["steam://rungameid/12345"], "is_game": True},
            ],
        ), patch(
            "vice.supplied_ui.vice_backend.get_discovered_game_names",
            return_value={"example game"},
        ):
            entries = broker.discover_apps()
        by_name = {item["name"]: item for item in entries}
        self.assertFalse(by_name["Notepad"]["is_game"])
        self.assertEqual(by_name["Notepad"]["category"], "Installed application")
        self.assertTrue(by_name["Example Game"]["is_game"])
        self.assertEqual(by_name["Example Game"]["category"], "Installed game")


    def test_launcher_scan_failure_reenables_rescan_and_empty_grid_starts_hidden(self):
        source = (Path(__file__).resolve().parents[1] / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        failed = source.split("    def _on_background_failed(", 1)[1].split("\n    def ", 1)[0]
        self.assertIn('elif job_id == "apps":', failed)
        self.assertIn("self.apps_rescan_btn.setEnabled(True)", failed)
        page = source.split("    def _build_applications_page(", 1)[1].split("\n    def ", 1)[0]
        self.assertIn("self.apps_list.setVisible(False)", page)

    def test_launcher_click_uses_stable_item_data_and_shared_verified_launch_path(self):
        source = (Path(__file__).resolve().parents[1] / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        launch = source.split("    def _launch_selected_app(", 1)[1].split("\n    def ", 1)[0]
        self.assertIn("item.data(Qt.ItemDataRole.UserRole + 2)", launch)
        self.assertIn("explicit_user_selection=True", launch)
        confirm = source.split("    def _confirm_app_launch(", 1)[1].split("\n    def ", 1)[0]
        self.assertIn("self.broker.launch_app(", confirm)
        self.assertIn("if not explicit_user_selection and requires_confirmation_for_request", confirm)


    def test_search_uses_shared_resolver_for_non_substring_queries(self):
        entries = merge_application_entries([
            {"id": "hp omen gaming hub", "name": "HP OMEN Gaming Hub", "cmd": ["C:/Program Files/HP/OMEN/OmenHub.exe"], "publisher": "HP Inc."},
            {"id": "notepad", "name": "Notepad", "cmd": ["C:/Windows/notepad.exe"]},
        ])
        results = filter_application_entries(entries, "omen hub")
        self.assertEqual([item["name"] for item in results], ["HP OMEN Gaming Hub"])

    def test_launcher_context_menu_exposes_alias_management(self):
        source = (Path(__file__).resolve().parents[1] / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        self.assertIn("customContextMenuRequested.connect(self._show_app_context_menu)", source)
        self.assertIn("Add spoken alias", source)
        self.assertIn("self.broker.add_application_alias", source)
        self.assertIn("self.broker.remove_application_alias", source)

    def test_verified_minimize_updates_last_app_and_recent_window_state(self):
        from types import SimpleNamespace
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        app = {
            "name": "Google Chrome", "title": "Google Chrome",
            "hwnd": 101, "pid": 202, "verified": True,
        }
        state = {"last_app": app, "previous_app": None, "recent_windows": [app]}
        saved = {}
        broker._load_action_state = lambda _conversation_id: state
        broker._save_action_state = lambda _conversation_id, updates: saved.update(updates) or True
        proposal = SimpleNamespace(
            target="Google Chrome",
            parameters=("minimize", "Google Chrome", "101", "202", "", ""),
        )
        self.assertTrue(broker._persist_verified_action_result(
            7, "window_action", proposal, "Window action 'minimize' verified for: Google Chrome",
        ))
        self.assertEqual(saved["last_app"]["last_window_action"], "minimize")
        self.assertEqual(saved["recent_windows"][-1]["hwnd"], 101)

    def test_verified_close_removes_closed_window_and_restores_recent_fallback(self):
        from types import SimpleNamespace
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        chrome = {
            "name": "Google Chrome", "title": "Google Chrome",
            "hwnd": 101, "pid": 202, "verified": True,
        }
        edge = {
            "name": "Microsoft Edge", "title": "Microsoft Edge",
            "hwnd": 303, "pid": 404, "verified": True,
        }
        state = {"last_app": chrome, "previous_app": None, "recent_windows": [edge, chrome]}
        saved = {}
        broker._load_action_state = lambda _conversation_id: state
        broker._save_action_state = lambda _conversation_id, updates: saved.update(updates) or True
        proposal = SimpleNamespace(
            target="Google Chrome",
            parameters=("close", "Google Chrome", "101", "202", "", ""),
        )
        self.assertTrue(broker._persist_verified_action_result(
            7, "window_action", proposal, "Window close verified for: Google Chrome",
        ))
        self.assertEqual(saved["last_app"]["name"], "Microsoft Edge")
        self.assertEqual(
            [(item["hwnd"], item["pid"]) for item in saved["recent_windows"]],
            [(303, 404)],
        )

    def test_verified_activate_updates_last_app_even_for_an_untracked_window(self):
        from types import SimpleNamespace
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        chrome = {
            "name": "Google Chrome", "title": "Google Chrome",
            "hwnd": 101, "pid": 202, "verified": True,
        }
        edge = {
            "name": "Microsoft Edge", "title": "Microsoft Edge",
            "hwnd": 303, "pid": 404, "verified": True,
        }
        state = {"last_app": chrome, "previous_app": edge, "recent_windows": [edge, chrome]}
        saved = {}
        broker._load_action_state = lambda _conversation_id: state
        broker._save_action_state = lambda _conversation_id, updates: saved.update(updates) or True
        proposal = SimpleNamespace(
            target="Untitled - Notepad",
            parameters=("activate", "Untitled - Notepad", "505", "606", "C:/Windows/notepad.exe", ""),
        )
        self.assertTrue(broker._persist_verified_action_result(
            7, "window_action", proposal,
            "Window action 'activate' verified for: Untitled - Notepad",
        ))
        self.assertEqual(saved["last_app"]["title"], "Untitled - Notepad")
        self.assertEqual(saved["last_app"]["hwnd"], 505)
        self.assertEqual(saved["last_app"]["pid"], 606)
        self.assertEqual(saved["previous_app"]["name"], "Google Chrome")
        self.assertEqual(saved["recent_windows"][-1]["title"], "Untitled - Notepad")

    def test_verified_close_removes_exact_recent_window_even_if_not_current(self):
        from types import SimpleNamespace
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        chrome = {
            "name": "Google Chrome", "title": "Google Chrome",
            "hwnd": 101, "pid": 202, "verified": True,
        }
        notepad = {
            "name": "Notepad", "title": "Untitled - Notepad",
            "hwnd": 505, "pid": 606, "verified": True,
        }
        state = {"last_app": chrome, "previous_app": None, "recent_windows": [chrome, notepad]}
        saved = {}
        broker._load_action_state = lambda _conversation_id: state
        broker._save_action_state = lambda _conversation_id, updates: saved.update(updates) or True
        proposal = SimpleNamespace(
            target="Untitled - Notepad",
            parameters=("close", "Untitled - Notepad", "505", "606", "", ""),
        )
        self.assertTrue(broker._persist_verified_action_result(
            7, "window_action", proposal, "Window close verified for: Untitled - Notepad",
        ))
        self.assertNotIn("last_app", saved)
        self.assertEqual(
            [(item["hwnd"], item["pid"]) for item in saved["recent_windows"]],
            [(101, 202)],
        )

    def test_rescan_forces_a_fresh_application_inventory(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        with patch("vice.supplied_ui.vice_backend.discover_application_records", return_value=[{"id": "Example App", "name": "Example App", "cmd": ["C:/Apps/Example.exe"]}]) as scan:
            broker.discover_apps(refresh=True)
        scan.assert_called_once_with(refresh=True)

    def test_broker_resolves_fuzzy_app_but_keeps_policy_confirmation(self):
        import threading
        from types import SimpleNamespace
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        captured = {}
        broker._policy = SimpleNamespace(
            emergency_stopped=False,
            propose_open=lambda name, command: (
                captured.update(name=name, command=command)
                or SimpleNamespace(action_id="proposal-1", fingerprint="fingerprint-1")
            ),
            reject=lambda _action_id: None,
        )
        broker._cancel_event = threading.Event()
        with patch("vice.supplied_ui.vice_backend.discover_application_records", return_value=[
            {"id": "hp omen gaming hub", "name": "HP OMEN Gaming Hub", "cmd": ["C:/Program Files/HP/OMEN/OmenHub.exe"]}
        ]):
            ok, message = broker.launch_app("omen hub", approved=False)
        self.assertFalse(ok)
        self.assertEqual(captured["name"], "HP OMEN Gaming Hub")
        self.assertIn("confirmation", message.casefold())

    def test_broker_refuses_ambiguous_fc_without_policy_proposal(self):
        import threading
        from types import SimpleNamespace
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = SimpleNamespace(
            emergency_stopped=False,
            propose_open=lambda *_args: self.fail("Ambiguous target must not create a proposal"),
        )
        broker._cancel_event = threading.Event()
        with patch("vice.supplied_ui.vice_backend.discover_application_records", return_value=[
            {"id": "ea sports fc 26", "name": "EA SPORTS FC 26", "cmd": ["C:/Games/FC26.exe"], "is_game": True},
            {"id": "ea sports fc 25", "name": "EA SPORTS FC 25", "cmd": ["C:/Games/FC25.exe"], "is_game": True},
        ]):
            ok, message = broker.launch_app("fc", approved=True)
        self.assertFalse(ok)
        self.assertIn("Multiple installed applications match", message)

    def test_gaming_mode_refuses_ambiguous_fc_without_launch(self):
        import threading
        from types import SimpleNamespace
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = SimpleNamespace(emergency_stopped=False)
        broker._cancel_event = threading.Event()
        with patch.object(broker, "discover_games", return_value=[
            {"id": "ea sports fc 26", "name": "EA Sports FC 26", "command": "C:/Games/FC26.exe"},
            {"id": "ea sports fc 25", "name": "EA Sports FC 25", "command": "C:/Games/FC25.exe"},
        ]):
            ok, message = broker.launch_game("fc", approved=True)
        self.assertFalse(ok)
        self.assertIn("Multiple games match", message)



    def test_same_display_name_with_distinct_launch_targets_is_not_deduplicated(self):
        entries = [
            {"id": "Example App", "name": "Example App", "cmd": [r"C:\VendorA\Example.exe"], "publisher": "Vendor A"},
            {"id": "Example App", "name": "Example App", "cmd": [r"C:\VendorB\Example.exe"], "publisher": "Vendor B"},
        ]
        merged = merge_application_entries(entries)
        self.assertEqual(len(merged), 2)
        self.assertEqual({item["publisher"] for item in merged}, {"Vendor A", "Vendor B"})

    def test_duplicate_shortcuts_to_same_target_still_collapse(self):
        entries = [
            {"id": "Example App", "name": "Example App", "cmd": [r"C:\Vendor\Example.exe"]},
            {"id": "Example App (Shortcut)", "name": "Example App (Shortcut)", "cmd": [r"c:\vendor\example.exe"]},
        ]
        self.assertEqual(len(merge_application_entries(entries)), 1)


    def test_updater_and_crash_reporter_binaries_are_hidden_from_normal_launcher(self):
        entries = merge_application_entries([
            {"id": "Example App", "name": "Example App", "cmd": ["C:/Apps/Example.exe"]},
            {"id": "Example Updater", "name": "Example Updater", "cmd": ["C:/Apps/ExampleUpdater.exe"]},
            {"id": "Google Update", "name": "Google Update", "cmd": ["C:/Apps/GoogleUpdate.exe"]},
            {"id": "Crash Reporter", "name": "Crash Reporter", "cmd": ["C:/Apps/crashpad_handler.exe"]},
        ])
        self.assertEqual(
            [item["name"] for item in filter_application_entries(entries)],
            ["Example App"],
        )
        self.assertEqual(
            {item["name"] for item in filter_application_entries(entries, include_support=True)},
            {"Example App"},
        )



    def test_uninstaller_setup_repair_and_runtime_installers_are_never_launchable(self):
        base = {"id": "Example App", "name": "Example App", "cmd": ["C:/Apps/Example.exe"]}
        support_names = (
            "uninstall.exe", "unins000.exe", "ExampleUninstaller.exe",
            "setup.exe", "ExampleInstaller.exe", "repair.exe",
            "maintenance.exe", "vcredist_x64.exe", "dxsetup.exe",
        )
        for executable in support_names:
            with self.subTest(executable=executable):
                entries = merge_application_entries([
                    base,
                    {"id": "Ordinary label", "name": "Ordinary label",
                     "cmd": ["C:/Apps/" + executable]},
                ])
                self.assertEqual(
                    [item["name"] for item in filter_application_entries(
                        entries, include_support=True
                    )],
                    ["Example App"],
                )

    def test_library_driver_and_installer_files_are_never_launcher_entries(self):
        base = {"id": "Example App", "name": "Example App", "cmd": ["C:/Apps/Example.exe"]}
        for suffix in (".dll", ".sys", ".ocx", ".mui", ".cpl", ".msi", ".msp", ".manifest"):
            with self.subTest(suffix=suffix):
                entries = merge_application_entries([
                    base,
                    {"id": "Support File", "name": "Support File", "cmd": ["C:/Apps/Support" + suffix]},
                ])
                self.assertEqual(
                    [item["name"] for item in filter_application_entries(entries, include_support=True)],
                    ["Example App"],
                )


    def test_launcher_search_prefers_canonical_reserved_alias_resolution(self):
        entries = merge_application_entries([
            {"id": "Control Panel", "name": "Control Panel", "cmd": ["control.exe"]},
            {"id": "NVIDIA Control Panel", "name": "NVIDIA Control Panel", "cmd": ["nvcplui.exe"]},
            {"id": "XAMPP Control Panel", "name": "XAMPP Control Panel", "cmd": ["xampp-control.exe"]},
        ])
        results = filter_application_entries(entries, "control panel")
        self.assertEqual([item["name"] for item in results], ["Control Panel"])

    def test_launcher_search_uses_canonical_prefix_fuzzy_match_without_legacy_fallback(self):
        entries = merge_application_entries([
            {"id": "Paint", "name": "Paint", "cmd": ["mspaint.exe"]},
            {"id": "Notepad", "name": "Notepad", "cmd": ["notepad.exe"]},
        ])
        with patch("vice.application_resolver.rank_application_entries", side_effect=AssertionError("legacy resolver must not run")):
            results = filter_application_entries(entries, "PAI")
        self.assertEqual([item["name"] for item in results], ["Paint"])


    def test_legacy_application_resolver_is_not_imported_by_runtime_modules(self):
        import ast
        from pathlib import Path
        root = Path(__file__).resolve().parents[1] / "vice"
        imports = []
        for path in root.rglob("*.py"):
            if path.name == "application_resolver.py":
                continue
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"))
            except (OSError, SyntaxError):
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and str(node.module or "").endswith("application_resolver"):
                    imports.append(f"{path.relative_to(root)}:{node.lineno}")
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.endswith("application_resolver"):
                            imports.append(f"{path.relative_to(root)}:{node.lineno}")
        self.assertEqual(imports, [], "Runtime modules must use the canonical app_catalog resolver")

if __name__ == "__main__":
    unittest.main()
