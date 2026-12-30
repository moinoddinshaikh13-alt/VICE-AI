import json
import tempfile
import unittest
from unittest.mock import patch

import vice.apps as apps
from vice.apps import _parse_start_apps, discover_application_records, launch_application, verify_explorer_folder_open


class PackagedApplicationDiscoveryTests(unittest.TestCase):
    def test_parses_registered_packaged_apps(self):
        result = _parse_start_apps(json.dumps([
            {"Name": "WhatsApp", "AppID": "5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App"},
            {"Name": "Invalid", "AppID": "C:\\Windows\\something.exe"},
            {"Name": "", "AppID": "Package!App"},
        ]))
        self.assertIn("whatsapp", result)
        self.assertEqual(
            result["whatsapp"][1],
            "shell:AppsFolder\\5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App",
        )
        self.assertNotIn("invalid", result)

    def test_malformed_start_app_json_returns_empty_inventory(self):
        self.assertEqual(_parse_start_apps("not-json"), {})

    def test_shortcut_metadata_batch_resolves_executable_and_arguments(self):
        payload = json.dumps([{
            "path": r"C:\Start Menu\Example.lnk",
            "target": r"C:\Program Files\Example\Example.exe",
            "arguments": "--profile work",
            "working_directory": r"C:\Program Files\Example",
        }])
        completed = type("Completed", (), {"returncode": 0, "stdout": payload})()
        with patch("vice.apps.sys.platform", "win32"), patch(
            "vice.apps.shutil.which", return_value="powershell.exe"
        ), patch("vice.apps.subprocess.run", return_value=completed) as run:
            resolved = apps._resolve_shortcut_metadata([r"C:\Start Menu\Example.lnk"])
        self.assertEqual(
            resolved[apps.ntpath.normcase(apps.ntpath.normpath(r"C:\Start Menu\Example.lnk"))][
                "shortcut_target"
            ],
            r"C:\Program Files\Example\Example.exe",
        )
        self.assertEqual(
            resolved[apps.ntpath.normcase(apps.ntpath.normpath(r"C:\Start Menu\Example.lnk"))][
                "shortcut_arguments"
            ],
            "--profile work",
        )
        self.assertFalse(run.call_args.kwargs.get("shell", False))

    def test_same_display_name_keeps_distinct_packaged_app_aumids(self):
        original_records = apps._APP_CANDIDATE_RECORDS
        original_index = apps._APP_CANDIDATE_BY_IDENTITY
        original_conflicts = apps._APP_CANDIDATE_METADATA_CONFLICTS
        original_metadata = apps._APP_METADATA_CACHE
        original_metadata_conflicts = apps._APP_METADATA_CONFLICTS
        original_games = apps._APP_DISCOVERED_GAME_NAMES
        try:
            apps._APP_CANDIDATE_RECORDS = []
            apps._APP_CANDIDATE_BY_IDENTITY = {}
            apps._APP_CANDIDATE_METADATA_CONFLICTS = set()
            apps._APP_METADATA_CACHE = {}
            apps._APP_METADATA_CONFLICTS = set()
            apps._APP_DISCOVERED_GAME_NAMES = set()
            with patch("vice.app_catalog.discover_applications", return_value=[]):
                apps._record_application_candidate(
                    "Shared App", ["explorer.exe", r"shell:AppsFolder\VendorA.App!App"],
                    source="packaged_app", package_id="VendorA.App!App",
                )
                apps._record_application_candidate(
                    "Shared App", ["explorer.exe", r"shell:AppsFolder\VendorB.App!App"],
                    source="packaged_app", package_id="VendorB.App!App",
                )
                records = discover_application_records()
            self.assertEqual(len(records), 2)
            self.assertEqual(
                {item["package_id"] for item in records},
                {"VendorA.App!App", "VendorB.App!App"},
            )
        finally:
            apps._APP_CANDIDATE_RECORDS = original_records
            apps._APP_CANDIDATE_BY_IDENTITY = original_index
            apps._APP_CANDIDATE_METADATA_CONFLICTS = original_conflicts
            apps._APP_METADATA_CACHE = original_metadata
            apps._APP_METADATA_CONFLICTS = original_metadata_conflicts
            apps._APP_DISCOVERED_GAME_NAMES = original_games

    def test_windows_shell_targets_use_shell_execute_not_popen(self):
        with patch("vice.apps.sys.platform", "win32"), patch(
            "vice.apps.os.startfile", create=True
        ) as startfile, patch("vice.apps.subprocess.Popen") as popen:
            result = launch_application(["shell:RecycleBinFolder"])
        self.assertIsNone(result)
        startfile.assert_called_once_with("shell:RecycleBinFolder")
        popen.assert_not_called()

    def test_windows_settings_uri_uses_shell_execute(self):
        with patch("vice.apps.sys.platform", "win32"), patch(
            "vice.apps.os.startfile", create=True
        ) as startfile, patch("vice.apps.subprocess.Popen") as popen:
            result = launch_application(["ms-settings:"])
        self.assertIsNone(result)
        startfile.assert_called_once_with("ms-settings:")
        popen.assert_not_called()


    def test_discovery_records_preserve_duplicate_names_with_distinct_launch_targets(self):
        with patch.object(apps, "_APP_CANDIDATE_RECORDS", []), patch.object(
            apps, "_APP_CANDIDATE_BY_IDENTITY", {}
        ), patch.object(apps, "_APP_METADATA_CACHE", {}), patch.object(
            apps, "_APP_DISCOVERED_GAME_NAMES", set()
        ), patch("vice.app_catalog.discover_applications", return_value={
            "Example App": ["C:/VendorA/Example.exe"],
        }):
            apps._record_application_candidate(
                "Example App", ["C:/VendorA/Example.exe"],
                source="uninstall_registry", publisher="Vendor A", version="1.0",
            )
            apps._record_application_candidate(
                "Example App", ["C:/VendorB/Example.exe"],
                source="uninstall_registry", publisher="Vendor B", version="2.0",
            )
            records = discover_application_records()
        self.assertEqual(len(records), 2)
        self.assertEqual({item["publisher"] for item in records}, {"Vendor A", "Vendor B"})
        self.assertEqual(len({item["candidate_id"] for item in records}), 2)


    def test_explorer_folder_verification_uses_encoded_powershell_and_exact_marker(self):
        with tempfile.TemporaryDirectory() as directory:
            completed = type("Completed", (), {"returncode": 0, "stdout": "VICE_FOLDER_VERIFIED"})()
            with patch("vice.apps.sys.platform", "win32"), patch(
                "vice.apps.shutil.which", return_value="powershell.exe"
            ), patch("vice.apps.subprocess.run", return_value=completed) as run:
                self.assertTrue(verify_explorer_folder_open(directory))
            args = run.call_args.args[0]
            self.assertIn("-EncodedCommand", args)
            self.assertNotIn("-Command", args)
            self.assertFalse(run.call_args.kwargs.get("shell", False))

    def test_explorer_folder_verification_does_not_accept_a_nonmatching_path(self):
        with tempfile.TemporaryDirectory() as directory:
            completed = type("Completed", (), {"returncode": 1, "stdout": ""})()
            with patch("vice.apps.sys.platform", "win32"), patch(
                "vice.apps.shutil.which", return_value="powershell.exe"
            ), patch("vice.apps.subprocess.run", return_value=completed):
                self.assertFalse(verify_explorer_folder_open(directory))

    def test_explorer_folder_verification_is_unavailable_off_windows(self):
        with tempfile.TemporaryDirectory() as directory, patch("vice.apps.sys.platform", "linux"):
            self.assertIsNone(verify_explorer_folder_open(directory))


if __name__ == "__main__":
    unittest.main()
