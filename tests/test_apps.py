import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import vice.apps as apps
from vice.apps import (launch_application, launch_result_is_process_verified,
                       launch_result_is_shell_handoff, verify_process_launch)


class ShortcutMetadataResolutionTests(unittest.TestCase):
    def test_resolves_shortcut_target_arguments_and_working_directory(self):
        shortcut = r"C:\\Users\\Test\\Start Menu\\Example.lnk"
        payload = [{
            "path": shortcut,
            "target": r"C:\\Program Files\\Example\\Example.exe",
            "arguments": "--profile work",
            "working_directory": r"C:\\Program Files\\Example",
        }]
        result = type("Result", (), {
            "returncode": 0, "stdout": json.dumps(payload),
        })()
        with patch("vice.apps.sys.platform", "win32"), patch(
            "vice.apps.shutil.which", return_value="powershell.exe"
        ), patch("vice.apps.subprocess.run", return_value=result) as run:
            resolved = apps._resolve_shortcut_metadata([shortcut])
        run.assert_called_once()
        metadata = resolved[apps.ntpath.normcase(apps.ntpath.normpath(shortcut))]
        self.assertEqual(metadata["shortcut_target"], payload[0]["target"])
        self.assertEqual(metadata["shortcut_arguments"], "--profile work")
        self.assertEqual(metadata["shortcut_working_directory"], payload[0]["working_directory"])

    def test_rejects_shortcuts_pointing_to_support_files(self):
        shortcut = r"C:\\Users\\Test\\Start Menu\\Bad.lnk"
        payload = [{
            "path": shortcut, "target": r"C:\\Apps\\support.dll",
            "arguments": "", "working_directory": "",
        }]
        result = type("Result", (), {
            "returncode": 0, "stdout": json.dumps(payload),
        })()
        with patch("vice.apps.sys.platform", "win32"), patch(
            "vice.apps.shutil.which", return_value="powershell.exe"
        ), patch("vice.apps.subprocess.run", return_value=result):
            self.assertEqual(apps._resolve_shortcut_metadata([shortcut]), {})


class ApplicationMetadataDiscoveryTests(unittest.TestCase):
    def test_registry_discovery_exposes_publisher_version_and_executable(self):
        class FakeKey:
            def __enter__(self): return self
            def __exit__(self, *_args): return False
        class FakeWinreg:
            HKEY_CURRENT_USER = 1
            HKEY_LOCAL_MACHINE = 2
            KEY_READ = 0
            KEY_WOW64_64KEY = 0
            KEY_WOW64_32KEY = 0
            @staticmethod
            def OpenKey(parent, subkey, *_args): return FakeKey()
            @staticmethod
            def QueryInfoKey(_key): return (1, 0, 0)
            @staticmethod
            def EnumKey(_key, _index): return "ExampleApp"
            @staticmethod
            def QueryValueEx(_key, name):
                values = {
                    "DisplayName": "Example App",
                    "DisplayIcon": '"C:/Apps/Example.exe",0',
                    "Publisher": "Example Publisher",
                    "DisplayVersion": "4.2.1",
                    "InstallLocation": "C:/Apps/Example",
                    "UninstallString": '"C:/Apps/Uninstall.exe"',
                }
                if name not in values: raise OSError(name)
                return values[name], 1
            @staticmethod
            def CloseKey(_key): pass
        with patch("vice.apps.sys.platform", "win32"), patch.dict("sys.modules", {"winreg": FakeWinreg}), patch.object(
            apps, "_APP_METADATA_CACHE", {}, create=True
        ), patch("vice.apps._parse_display_icon", return_value="C:/Apps/Example.exe"), patch(
            "vice.apps._is_safe_registered_app", return_value=True
        ):
            found = apps._discover_registry_apps()
            metadata = apps.get_application_metadata("Example App")
        self.assertEqual(found["example app"], ["C:/Apps/Example.exe"])
        self.assertEqual(metadata["publisher"], "Example Publisher")
        self.assertEqual(metadata["version"], "4.2.1")
        self.assertEqual(metadata["executable"], "C:/Apps/Example.exe")


    def test_same_display_name_metadata_conflicts_are_not_cross_assigned(self):
        from vice import apps

        original_cache = apps._APP_METADATA_CACHE
        original_conflicts = apps._APP_METADATA_CONFLICTS
        try:
            apps._APP_METADATA_CACHE = {}
            apps._APP_METADATA_CONFLICTS = set()
            apps._record_application_metadata(
                "Shared Name", source="uninstall_registry",
                publisher="Vendor A", version="1.0",
                executable=r"C:\\VendorA\\Shared.exe",
            )
            apps._record_application_metadata(
                "Shared Name", source="uninstall_registry",
                publisher="Vendor B", version="2.0",
                executable=r"C:\\VendorB\\Shared.exe",
            )
            metadata = apps.get_application_metadata("Shared Name")
            self.assertNotIn("publisher", metadata)
            self.assertNotIn("version", metadata)
            self.assertNotIn("executable", metadata)
            self.assertEqual(metadata["source"], "uninstall_registry")
        finally:
            apps._APP_METADATA_CACHE = original_cache
            apps._APP_METADATA_CONFLICTS = original_conflicts


class VerifyProcessLaunchTests(unittest.TestCase):
    def test_reports_immediate_process_exit(self):
        class ExitedProcess:
            def poll(self):
                return 1

        self.assertFalse(verify_process_launch(ExitedProcess(), wait_seconds=0.8))

    def test_waits_for_startup_window_before_reporting_running(self):
        class RunningProcess:
            def poll(self):
                return None

        with patch("vice.app_manager.time.monotonic", side_effect=[0.0, 0.05, 0.1, 0.15, 0.2]), patch(
            "vice.app_manager.time.sleep"
        ) as sleep:
            self.assertTrue(verify_process_launch(RunningProcess(), wait_seconds=0.2))
        self.assertEqual(sleep.call_count, 3)

    def test_detects_process_that_exits_during_startup_window(self):
        class ShortLivedProcess:
            def __init__(self):
                self.calls = 0

            def poll(self):
                self.calls += 1
                return None if self.calls == 1 else 0

        with patch("vice.app_manager.time.monotonic", side_effect=[0.0, 0.05]), patch(
            "vice.app_manager.time.sleep"
        ):
            self.assertFalse(verify_process_launch(ShortLivedProcess(), wait_seconds=0.8))

    def test_shortcut_launch_without_process_is_unverified(self):
        self.assertIsNone(verify_process_launch(None))

    def test_zero_timeout_checks_process_without_waiting(self):
        class RunningProcess:
            def poll(self):
                return None

        self.assertTrue(verify_process_launch(RunningProcess(), wait_seconds=0))


class ApplicationDiscoveryTests(unittest.TestCase):
    def test_app_paths_entries_are_not_nested_when_merged(self):
        executable = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
        with patch("vice.apps.sys.platform", "win32"), patch.object(
            Path, "exists", return_value=False
        ), patch("vice.apps._discover_packaged_apps", return_value={}), patch(
            "vice.apps._discover_registry_apps", return_value={}
        ), patch("vice.apps._discover_app_paths", return_value={"chrome": [executable]}), patch(
            "vice.apps._discover_steam_apps", return_value={}
        ), patch("vice.apps.shutil.which", return_value=None):
            discovered = apps._discover_applications_uncached()

        self.assertEqual(discovered["chrome"], [executable])
        self.assertIsInstance(discovered["chrome"][0], str)


    def test_discovery_progress_callback_reports_non_windows_stage(self):
        messages = []
        with patch("vice.apps.sys.platform", "linux"), patch(
            "vice.apps.shutil.which", side_effect=lambda name: f"/usr/bin/{name}"
        ):
            found = apps._discover_applications_uncached(messages.append)
        self.assertEqual(set(found), {"notepad", "calc", "explorer", "taskmgr"})
        self.assertTrue(any("Checking available desktop applications" in item for item in messages))

    def test_merged_calculator_display_label_keeps_calc_alias_for_shared_executable(self):
        from vice.application_resolver import resolve_application

        executable = r"C:\Windows\System32\calc.exe"
        with patch.object(apps, "_APP_CANDIDATE_RECORDS", []), patch.object(
            apps, "_APP_CANDIDATE_BY_IDENTITY", {}
        ):
            apps._record_application_candidate("Calc Mathematics", executable)
            apps._record_application_candidate("Calculator", executable)
            records = [dict(item) for item in apps._APP_CANDIDATE_RECORDS]

        self.assertEqual(records[0]["name"], "Calc Mathematics")
        self.assertIn("Calculator", records[0]["aliases"])
        resolution = resolve_application("calc", records, aliases={})
        self.assertEqual(resolution.status, "matched")
        self.assertEqual(resolution.application["name"], "Calc Mathematics")
        self.assertEqual(resolution.matches[0].matched_on, "default_alias")


class PackagedApplicationDiscoveryTests(unittest.TestCase):
    def test_same_display_name_preserves_distinct_valid_aumids_and_rejects_invalid_sibling(self):
        payload = [
            {"Name": "Example App", "AppID": "Vendor.Example!Main"},
            {"Name": "Example App", "AppID": "Vendor.Example!Secondary"},
            {"Name": "Example App", "AppID": "Vendor.Example!Bad\\\\Unsafe"},
        ]
        output = json.dumps(payload)
        with patch("vice.apps.sys.platform", "win32"), patch(
            "vice.apps.shutil.which", return_value="powershell.exe"
        ), patch("vice.apps.subprocess.run", return_value=type(
            "Result", (), {"returncode": 0, "stdout": output}
        )()), patch.object(apps, "_APP_CANDIDATE_RECORDS", []), patch.object(
            apps, "_APP_CANDIDATE_BY_IDENTITY", {}
        ), patch.object(apps, "_APP_CANDIDATE_METADATA_CONFLICTS", set()), patch.object(
            apps, "_APP_METADATA_CACHE", {}
        ), patch.object(apps, "_APP_METADATA_CONFLICTS", set()):
            found = apps._discover_packaged_apps()
            candidates = [dict(item) for item in apps._APP_CANDIDATE_RECORDS]

        self.assertEqual(found["example app"], [
            "explorer.exe", "shell:AppsFolder\\Vendor.Example!Main"
        ])
        self.assertEqual(len(candidates), 2)
        self.assertEqual(
            {item["package_id"] for item in candidates},
            {"Vendor.Example!Main", "Vendor.Example!Secondary"},
        )
        self.assertTrue(all("Bad" not in item["package_id"] for item in candidates))

    def test_start_app_identity_rejects_malformed_id_even_when_name_is_valid(self):
        self.assertFalse(apps._is_safe_start_app_identity(
            "Example App", r"Vendor.Example!Bad\\Unsafe"
        ))
        self.assertTrue(apps._is_safe_start_app_identity(
            "Example App", "Vendor.Example!Main"
        ))


class InstalledGameDiscoveryTests(unittest.TestCase):
    def test_epic_manifest_resolves_only_a_contained_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            executable = root / "Binaries" / "Win64" / "Example.exe"
            executable.parent.mkdir(parents=True)
            executable.write_text("test", encoding="utf-8")
            parsed = apps._parse_epic_manifest("example.item", {
                "DisplayName": "Example Game",
                "InstallLocation": str(root),
                "LaunchExecutable": r"Binaries\Win64\Example.exe",
            })
            self.assertEqual(parsed, ("Example Game", [str(executable.resolve())]))

    def test_epic_manifest_rejects_path_traversal_and_non_executable_targets(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertIsNone(apps._parse_epic_manifest("bad.item", {
                "DisplayName": "Example Game",
                "InstallLocation": str(root),
                "LaunchExecutable": "../outside.exe",
            }))
            self.assertIsNone(apps._parse_epic_manifest("bad.item", {
                "DisplayName": "Example Game",
                "InstallLocation": str(root),
                "LaunchExecutable": "readme.txt",
            }))

    def test_installed_game_discovery_merges_supported_launchers(self):
        canonical = [
            {"name": "Steam Game", "cmd": ["steam://rungameid/123"], "is_game": True},
            {"name": "EA SPORTS FC 26", "cmd": ["C:/Games/FC26.exe"], "is_game": True},
            {"name": "Epic Game", "cmd": ["C:/Epic/Game.exe"], "is_game": True},
            {"name": "Xbox Game", "cmd": ["C:/XboxGames/Xbox Game/Game.exe"], "is_game": True},
            {"name": "Steam", "cmd": ["C:/Steam/Steam.exe"], "is_game": False},
        ]
        with patch("vice.app_catalog.discover_applications", return_value=canonical):
            games = apps.discover_installed_games()
        self.assertIn("steam game", games)
        self.assertIn("ea sports fc 26", games)
        self.assertIn("epic game", games)
        self.assertIn("xbox game", games)
        self.assertNotIn("xbox", games, "The launcher itself is not an installed game title")


class XboxGameDiscoveryTests(unittest.TestCase):
    MANIFEST = """<Game configVersion="1">
      <Identity Name="Publisher.ExampleGame" Publisher="CN=Publisher" Version="1.0.0.0" />
      <ExecutableList><Executable Name="ExampleGame.exe" Id="Game" /></ExecutableList>
      <ShellVisuals DefaultDisplayName="Example Game" />
    </Game>"""

    def _create_game(self, root, manifest=None, executable=True):
        game_dir = Path(root) / "Example Game"
        game_dir.mkdir(parents=True)
        (game_dir / "MicrosoftGame.config").write_text(
            manifest or self.MANIFEST, encoding="utf-8"
        )
        executable_path = game_dir / "ExampleGame.exe"
        if executable:
            executable_path.write_text("test executable placeholder", encoding="utf-8")
        return game_dir, executable_path

    def test_parses_title_and_executable_from_microsoft_game_config(self):
        self.assertEqual(
            apps._parse_microsoft_game_config(self.MANIFEST),
            ("Example Game", ("ExampleGame.exe",)),
        )

    def test_discovers_xbox_game_from_contained_manifest_and_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "XboxGames"
            root.mkdir()
            game_dir, executable = self._create_game(root)
            found = apps._discover_xbox_games_from_roots([root], {})
        self.assertEqual(found, {"example game": [str(executable.resolve())]})

    def test_uses_exact_registered_start_app_when_executable_is_protected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "XboxGames"
            root.mkdir()
            self._create_game(root, executable=False)
            registered = ["explorer.exe", "shell:AppsFolder" + chr(92) + "Publisher.Example!Game"]
            found = apps._discover_xbox_games_from_roots(
                [root], {"example game": registered}
            )
        self.assertEqual(found, {"example game": registered})

    def test_does_not_infer_a_launch_target_for_protected_unregistered_title(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "XboxGames"
            root.mkdir()
            self._create_game(root, executable=False)
            self.assertEqual(apps._discover_xbox_games_from_roots([root], {}), {})

    def test_rejects_traversal_and_malformed_manifests(self):
        traversal = self.MANIFEST.replace(
            'Name="ExampleGame.exe"', 'Name="../outside.exe"'
        )
        malformed = "<Game><ExecutableList>"
        self.assertIsNone(apps._parse_microsoft_game_config(traversal))
        self.assertIsNone(apps._parse_microsoft_game_config(malformed))
        without_identity = self.MANIFEST.replace(
            '<Identity Name="Publisher.ExampleGame" Publisher="CN=Publisher" Version="1.0.0.0" />',
            '',
        )
        self.assertIsNone(apps._parse_microsoft_game_config(without_identity))


class ExplorerLaunchTests(unittest.TestCase):
    def test_absolute_explorer_executable_uses_shell_execute_without_false_failure(self):
        executable = r"C:\Windows\explorer.exe"
        with patch("vice.app_manager.sys.platform", "win32"), patch(
            "vice.app_manager.os.startfile", create=True
        ) as startfile, patch("vice.app_manager.subprocess.Popen") as popen:
            result = launch_application([executable])

        self.assertIsNone(result)
        startfile.assert_called_once_with(executable)
        popen.assert_not_called()
        self.assertIsNone(verify_process_launch(result))

    def test_explorer_folder_target_still_uses_shell_execute(self):
        executable = r"C:\Windows\explorer.exe"
        folder = r"C:\Users\Test\Downloads"
        with patch("vice.app_manager.sys.platform", "win32"), patch(
            "vice.app_manager.os.startfile", create=True
        ) as startfile, patch("vice.app_manager.subprocess.Popen") as popen:
            result = launch_application([executable, folder])

        self.assertIsNone(result)
        startfile.assert_called_once_with(folder)
        popen.assert_not_called()


class LaunchResultEvidenceTests(unittest.TestCase):
    def test_process_survival_is_accepted_as_process_level_evidence(self):
        self.assertTrue(
            launch_result_is_process_verified(
                "Application launch verified at process level: Notepad"
            )
        )

    def test_shell_execute_acceptance_is_not_completed_verification(self):
        self.assertFalse(
            launch_result_is_process_verified(
                "Windows accepted the launch request for WhatsApp; "
                "VICE cannot independently confirm that its window appeared."
            )
        )

    def test_shell_execute_handoff_is_distinguished_from_process_verification(self):
        result = (
            "Windows accepted the launch request for Recycle Bin; "
            "VICE cannot independently confirm that its window appeared."
        )
        self.assertFalse(launch_result_is_process_verified(result))
        self.assertTrue(launch_result_is_shell_handoff(result))
        self.assertFalse(launch_result_is_shell_handoff("Application launch verified at process level: Notepad"))

    def test_empty_or_unexpected_result_is_not_verification(self):
        self.assertFalse(launch_result_is_process_verified(""))
        self.assertFalse(launch_result_is_process_verified(None))
        self.assertFalse(launch_result_is_process_verified("Opened successfully"))


class ApplicationRecordReconciliationTests(unittest.TestCase):
    def _discover(self, candidate_records, legacy_inventory, metadata=None):
        with (
            patch("vice.app_catalog.discover_applications", return_value=legacy_inventory),
            patch.object(apps, "_APP_CANDIDATE_RECORDS", candidate_records),
            patch.object(apps, "_APP_METADATA_CACHE", metadata or {}),
            patch.object(apps, "_APP_DISCOVERED_GAME_NAMES", set()),
        ):
            return apps.discover_application_records(refresh=False)

    def test_duplicate_candidate_and_legacy_record_preserve_both_labels(self):
        executable = r"C:\\Apps\\Chrome\\chrome.exe"
        records = self._discover(
            [{"id": "candidate:chrome", "candidate_id": "candidate:chrome",
              "name": "Google Chrome", "cmd": [executable], "source": "start_menu"}],
            {"chrome": [executable]},
        )
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["name"], "Google Chrome")
        self.assertIn("chrome", [value.casefold() for value in records[0]["aliases"]])

    def test_shortcut_and_registry_route_reconcile_by_target_and_exact_arguments(self):
        shortcut = "C:/Start Menu/Google Chrome.lnk"
        executable = "C:/Apps/Chrome/chrome.exe"
        records = self._discover(
            [{
                "id": "candidate:google-chrome",
                "candidate_id": "candidate:google-chrome",
                "name": "Google Chrome",
                "cmd": [shortcut],
                "shortcut_target": executable,
                "shortcut_arguments": "--profile-directory=Default",
                "source": "start_menu",
            }],
            {"chrome": [executable, "--profile-directory=Default"]},
        )
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["name"], "Google Chrome")
        self.assertIn("chrome", [value.casefold() for value in records[0]["aliases"]])

    def test_shortcut_and_registry_routes_with_different_arguments_stay_distinct(self):
        shortcut = "C:/Start Menu/Chrome Work.lnk"
        executable = "C:/Apps/Chrome/chrome.exe"
        records = self._discover(
            [{
                "id": "candidate:chrome-default",
                "candidate_id": "candidate:chrome-default",
                "name": "Chrome",
                "cmd": [shortcut],
                "shortcut_target": executable,
                "shortcut_arguments": "--profile-directory=Default",
            }],
            {"Google Chrome": [executable, "--profile-directory=Work"]},
        )
        self.assertEqual(len(records), 2)

    def test_duplicate_candidate_metadata_conflicts_are_removed_not_guessed(self):
        executable = r"C:\\Apps\\Example\\example.exe"
        records = self._discover(
            [{"id": "candidate:example", "candidate_id": "candidate:example",
              "name": "Example", "cmd": [executable], "publisher": "Vendor A"}],
            {"Example": [executable]},
            {"example": {"publisher": "Vendor B", "version": "2.0"}},
        )
        self.assertEqual(len(records), 1)
        self.assertNotIn("publisher", records[0])
        self.assertEqual(records[0]["version"], "2.0")

    def test_duplicate_candidate_records_merge_nonconflicting_metadata(self):
        executable = r"C:\\Apps\\Example\\example.exe"
        records = self._discover(
            [{"id": "candidate:example", "candidate_id": "candidate:example",
              "name": "Example", "cmd": [executable], "publisher": "Vendor A"}],
            {"Example": [executable]},
            {"example": {"publisher": "Vendor A", "version": "2.0"}},
        )
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["publisher"], "Vendor A")
        self.assertEqual(records[0]["version"], "2.0")


class CandidateLaunchArgumentIdentityTests(unittest.TestCase):
    def setUp(self):
        self.originals = {
            name: getattr(apps, name) for name in (
                "_APP_CANDIDATE_RECORDS", "_APP_CANDIDATE_BY_IDENTITY",
                "_APP_CANDIDATE_METADATA_CONFLICTS",
            )
        }
        apps._APP_CANDIDATE_RECORDS = []
        apps._APP_CANDIDATE_BY_IDENTITY = {}
        apps._APP_CANDIDATE_METADATA_CONFLICTS = set()

    def tearDown(self):
        for name, value in self.originals.items():
            setattr(apps, name, value)

    def test_same_executable_with_distinct_arguments_remains_two_candidates(self):
        executable = "C:/Program Files/Vendor/client.exe"
        apps._record_application_candidate("Client Standard", [executable, "--standard"])
        apps._record_application_candidate("Client Unicode", [executable, "--unicode"])
        self.assertEqual(len(apps._APP_CANDIDATE_RECORDS), 2)

    def test_shortcut_and_executable_candidates_merge_only_for_matching_arguments(self):
        shortcut = "C:/Start Menu/Chrome.lnk"
        target = "C:/Apps/Chrome/chrome.exe"
        apps._record_application_candidate(
            "Google Chrome", [shortcut], shortcut_target=target,
            shortcut_arguments="--profile-directory=Default",
        )
        apps._record_application_candidate(
            "Chrome", [target, "--profile-directory=Default"],
        )
        apps._record_application_candidate(
            "Chrome Work", [target, "--profile-directory=Work"],
        )
        self.assertEqual(len(apps._APP_CANDIDATE_RECORDS), 2)
        self.assertIn("Chrome", apps._APP_CANDIDATE_RECORDS[0].get("aliases", []))

    def test_same_executable_without_arguments_merges_as_one_identity(self):
        executable = "C:/Program Files/Vendor/client.exe"
        apps._record_application_candidate("Client", [executable])
        apps._record_application_candidate("Client Alias", [executable.lower()])
        self.assertEqual(len(apps._APP_CANDIDATE_RECORDS), 1)
        self.assertIn("Client Alias", apps._APP_CANDIDATE_RECORDS[0].get("aliases", []))


class CandidateMetadataCollisionTests(unittest.TestCase):
    def test_same_target_candidate_metadata_conflicts_are_not_guessed(self):
        names = (
            "_APP_CANDIDATE_RECORDS", "_APP_CANDIDATE_BY_IDENTITY",
            "_APP_CANDIDATE_METADATA_CONFLICTS",
        )
        originals = {name: getattr(apps, name) for name in names}
        try:
            apps._APP_CANDIDATE_RECORDS = []
            apps._APP_CANDIDATE_BY_IDENTITY = {}
            apps._APP_CANDIDATE_METADATA_CONFLICTS = set()
            executable = r"C:\\Apps\\Shared\\shared.exe"
            apps._record_application_candidate("Shared App", [executable], publisher="Vendor A")
            apps._record_application_candidate("Shared Alias", [executable], publisher="Vendor B")
            apps._record_application_candidate("Shared Third Alias", [executable], publisher="Vendor C")
            record = apps._APP_CANDIDATE_RECORDS[0]
            self.assertNotIn("publisher", record)
            self.assertIn("Shared Alias", record["aliases"])
            self.assertIn("Shared Third Alias", record["aliases"])
        finally:
            for name, value in originals.items():
                setattr(apps, name, value)


class RegisteredHelperFilteringTests(unittest.TestCase):
    def test_known_registered_helper_executables_are_not_discovered_as_apps(self):
        helpers = (
            "claude-ssh-askpass.exe", "WindowsPackageManagerServer.exe", "winget.exe",
            "msoadfsb.exe", "msoasb.exe", "msoxmled.exe", "SDXHelper.exe",
            "skypeserver.exe", "XboxPcAppAdminServer.exe",
        )
        for executable in helpers:
            with self.subTest(executable=executable):
                self.assertFalse(apps._is_safe_registered_app(
                    "Ordinary Display Label", "C:/Program Files/Support/" + executable
                ))

    def test_redistributable_entries_are_not_safe_user_app_labels(self):
        for label in ("Steamworks Common Redistributables", "Microsoft Visual C++ Redistributable"):
            with self.subTest(label=label):
                self.assertFalse(apps._is_safe_app_label(label))


if __name__ == "__main__":
    unittest.main()
