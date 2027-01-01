import unittest
from unittest.mock import patch

from vice import app_catalog as catalog


class CanonicalIdentityTests(unittest.TestCase):
    def candidate(self, name, path, publisher="", product="", **extra):
        return {
            "name": name,
            "publisher": publisher,
            "product_name": product,
            "source": extra.pop("source", "test"),
            "launch_targets": [{
                "cmd": [path],
                "kind": "executable",
                "priority": extra.pop("priority", 10),
            }],
            **extra,
        }


    def test_legacy_cmd_only_records_are_retained_by_canonical_reconciliation(self):
        records = catalog._merge_candidates([
            {"name": "Vendor A App", "cmd": [r"C:\VendorA\App.exe"], "source": "legacy"},
            {"name": "Vendor B App", "cmd": [r"C:\VendorB\App.exe"], "source": "legacy"},
        ])
        self.assertEqual(len(records), 2)
        self.assertEqual(
            {item["name"] for item in records},
            {"Vendor A App", "Vendor B App"},
        )
        self.assertTrue(all(item["launch_targets"] for item in records))

    def test_legacy_duplicate_cmd_only_records_merge_by_executable_identity(self):
        records = catalog._merge_candidates([
            {"name": "Google Chrome", "cmd": [r"C:\Apps\Chrome\chrome.exe"]},
            {"name": "Chrome", "cmd": [r"c:\apps\chrome\chrome.exe"]},
        ])
        self.assertEqual(len(records), 1)
        self.assertIn("Chrome", records[0]["aliases"])

    def test_legacy_aumid_shell_command_preserves_packaged_identity(self):
        records = catalog._merge_candidates([
            {"name": "Shared App", "cmd": ["explorer.exe", r"shell:AppsFolder\VendorA.App!App"]},
            {"name": "Shared App", "cmd": ["explorer.exe", r"shell:AppsFolder\VendorB.App!App"]},
        ])
        self.assertEqual(len(records), 2)
        self.assertEqual(len({item["id"] for item in records}), 2)
        self.assertEqual(
            {tuple(item["cmd"]) for item in records},
            {
                ("explorer.exe", r"shell:AppsFolder\VendorA.App!App"),
                ("explorer.exe", r"shell:AppsFolder\VendorB.App!App"),
            },
        )

    def test_legacy_executable_arguments_remain_part_of_launch_identity(self):
        records = catalog._merge_candidates([
            {"name": "Browser Default", "cmd": [r"C:\Apps\browser.exe", "--profile-directory=Default"]},
            {"name": "Browser Work", "cmd": [r"C:\Apps\browser.exe", "--profile-directory=Work"]},
        ])
        self.assertEqual(len(records), 2)
        self.assertEqual(
            {tuple(item["cmd"]) for item in records},
            {
                (r"C:\Apps\browser.exe", "--profile-directory=Default"),
                (r"C:\Apps\browser.exe", "--profile-directory=Work"),
            },
        )

    def test_start_menu_packaged_shortcut_uses_aumid_identity(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "explorer.exe"
            executable.write_text("test", encoding="utf-8")
            with patch("vice.app_catalog._run_powershell", return_value=[{
                "path": r"C:\Users\Test\Start Menu\Programs\Photos.lnk",
                "target": str(executable),
                "arguments": r"shell:AppsFolder\Microsoft.Photos_8wekyb3d8bbwe!App",
                "working_directory": r"C:\Users\Test\Photos",
            }]):
                records = catalog._resolve_shortcuts([r"C:\Users\Test\Start Menu\Programs\Photos.lnk"])
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["aumid"], "Microsoft.Photos_8wekyb3d8bbwe!App")
        self.assertEqual(records[0]["launch_targets"][0]["kind"], "aumid")
        self.assertEqual(records[0]["launch_targets"][0]["working_directory"], r"C:\Users\Test\Photos")

    def test_same_executable_from_different_sources_becomes_one_application(self):
        records = catalog._merge_candidates([
            self.candidate("Chrome", r"C:\Program Files\Google\Chrome\Application\chrome.exe", "Google LLC", "Google Chrome", source="start_menu"),
            self.candidate("Google Chrome", r"C:\Program Files\Google\Chrome\Application\chrome.exe", "Google LLC", "Google Chrome", source="registry"),
        ])
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["name"], "Google Chrome")
        self.assertIn("Chrome", records[0]["aliases"])
        self.assertEqual(len(records[0]["launch_targets"]), 1)

    def test_same_product_from_different_paths_becomes_one_application(self):
        records = catalog._merge_candidates([
            self.candidate("chrome", r"C:\ChromeA\chrome.exe", "Google LLC", "Google Chrome"),
            self.candidate("Chrome", r"D:\ChromeB\chrome.exe", "Google LLC", "Google Chrome"),
            self.candidate("Google Chrome", r"C:\Program Files\Google\Chrome\Application\chrome.exe", "Google LLC", "Google Chrome"),
        ])
        self.assertEqual(len(records), 1)
        self.assertEqual(len(records[0]["launch_targets"]), 3)

    def test_distinct_browser_channels_remain_separate_products(self):
        records = catalog._merge_candidates([
            self.candidate("Google Chrome", r"C:\Chrome\chrome.exe", "Google LLC", "Google Chrome"),
            self.candidate("Google Chrome Beta", r"C:\Chrome Beta\chrome.exe", "Google LLC", "Google Chrome"),
        ])
        self.assertEqual(len(records), 2)

    def test_same_name_and_publisher_do_not_merge_conflicting_product_identities(self):
        records = catalog._merge_candidates([
            self.candidate("Photos", r"C:\Apps\Photos.exe", "Microsoft Corporation", "OneDrive"),
            self.candidate("Photos", r"C:\Apps\OneDrive.exe", "Microsoft Corporation", "Microsoft Photos"),
        ])
        self.assertEqual(len(records), 2)

    def test_same_display_name_from_different_publishers_stays_distinct(self):
        records = catalog._merge_candidates([
            self.candidate("Editor", r"C:\VendorA\editor.exe", "Vendor A", "Editor A"),
            self.candidate("Editor", r"C:\VendorB\editor.exe", "Vendor B", "Editor B"),
        ])
        self.assertEqual(len(records), 2)

    def test_duplicate_notepad_registrations_with_same_publisher_collapse_even_if_product_metadata_differs(self):
        records = [
            self.candidate("Notepad", r"C:\\Windows\\System32\\notepad.exe", "Microsoft Corporation", "Notepad"),
            self.candidate("notepad", r"C:\\Program Files\\WindowsApps\\Notepad.exe", "Microsoft Corporation", "Microsoft Notepad"),
        ]
        merged = catalog._merge_candidates(records)
        matches = [item for item in merged if catalog.normalize_name(item["name"]) == "notepad"]
        self.assertEqual(len(matches), 1)
        self.assertEqual(catalog.resolve_application("notepad", merged).status, "matched")

    def test_aumid_and_desktop_record_merge_by_canonical_name_and_publisher(self):
        records = catalog._merge_candidates([
            {
                "name": "Notepad",
                "publisher": "Microsoft Corporation",
                "aumid": "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App",
                "package_id": "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App",
                "launch_targets": [{
                    "cmd": ["explorer.exe", r"shell:AppsFolder\Microsoft.WindowsNotepad_8wekyb3d8bbwe!App"],
                    "kind": "aumid", "priority": 20,
                }],
            },
            self.candidate("Notepad", r"C:\Windows\System32\notepad.exe", "Microsoft Corporation", "Notepad"),
        ])
        self.assertEqual(len(records), 1)
        self.assertEqual(len(records[0]["launch_targets"]), 2)

    def test_shared_explorer_host_does_not_merge_different_packaged_apps(self):
        records = catalog._merge_candidates([
            {
                "name": "Photos", "publisher": "Microsoft Corporation",
                "aumid": "Microsoft.Photos_8wekyb3d8bbwe!App",
                "launch_targets": [{"cmd": ["explorer.exe", r"shell:AppsFolder\Microsoft.Photos_8wekyb3d8bbwe!App"], "priority": 1}],
            },
            {
                "name": "Microsoft Store", "publisher": "Microsoft Corporation",
                "aumid": "Microsoft.WindowsStore_8wekyb3d8bbwe!App",
                "launch_targets": [{"cmd": ["explorer.exe", r"shell:AppsFolder\Microsoft.WindowsStore_8wekyb3d8bbwe!App"], "priority": 1}],
            },
        ])
        self.assertEqual(len(records), 2)

    def test_explorer_folder_destinations_remain_distinct(self):
        records = catalog._merge_candidates([
            {
                "name": "Downloads", "publisher": "Microsoft Windows",
                "launch_targets": [{"cmd": ["explorer.exe", r"C:\Users\Test\Downloads"], "priority": 1}],
            },
            {
                "name": "Documents", "publisher": "Microsoft Windows",
                "launch_targets": [{"cmd": ["explorer.exe", r"C:\Users\Test\Documents"], "priority": 1}],
            },
        ])
        self.assertEqual(len(records), 2)

    def test_distinct_aumids_remain_distinct_when_app_names_differ(self):
        records = catalog._merge_candidates([
            {
                "name": "Photos",
                "publisher": "Microsoft Corporation",
                "aumid": "Microsoft.Photos_8wekyb3d8bbwe!App",
                "launch_targets": [{"cmd": ["explorer.exe", r"shell:AppsFolder\Microsoft.Photos_8wekyb3d8bbwe!App"], "kind": "aumid", "priority": 20}],
            },
            {
                "name": "Photos Legacy",
                "publisher": "Microsoft Corporation",
                "aumid": "Microsoft.Photos_8wekyb3d8bbwe!Legacy",
                "launch_targets": [{"cmd": ["explorer.exe", r"shell:AppsFolder\Microsoft.Photos_8wekyb3d8bbwe!Legacy"], "kind": "aumid", "priority": 20}],
            },
        ])
        self.assertEqual(len(records), 2)

    def test_exact_aliases_resolve_and_publisher_metadata_does_not(self):
        records = catalog._merge_candidates([
            self.candidate("Google Chrome", r"C:\Chrome\chrome.exe", "Google LLC", "Google Chrome"),
            self.candidate("Calculator", r"C:\Windows\calc.exe", "Microsoft Corporation", "Calculator"),
            self.candidate("Camera", r"C:\Windows\camera.exe", "Microsoft Corporation", "Camera"),
        ])
        self.assertEqual(catalog.resolve_application("chrome", records).application["name"], "Google Chrome")
        self.assertEqual(catalog.resolve_application("calc", records).application["name"], "Calculator")
        self.assertEqual(catalog.resolve_application("Microsoft Corporation", records).status, "not_found")
        self.assertEqual(catalog.resolve_application("Google LLC", records).status, "not_found")

    def test_reserved_control_panel_alias_cannot_leak_to_other_apps(self):
        records = [
            {
                "id": "a" * 64,
                "name": "Windows PowerShell ISE 5.1 (x86)",
                "aliases": ["control panel"],
                "cmd": ["powershell_ise.exe"],
            },
            {
                "id": "b" * 64,
                "name": "NVIDIA Control Panel",
                "aliases": ["control panel"],
                "cmd": ["nvcplui.exe"],
            },
            {
                "id": "c" * 64,
                "name": "XAMPP Control Panel",
                "aliases": ["control panel"],
                "cmd": ["xampp-control.exe"],
            },
            {
                "id": "d" * 64,
                "name": "Control Panel",
                "aliases": ["windows control panel"],
                "cmd": ["control.exe"],
            },
        ]
        inventory = catalog._inventory_records(records)
        result = catalog.resolve_application("control panel", inventory)
        self.assertEqual(result.status, "matched")
        self.assertEqual(result.application["name"], "Control Panel")
        for item in inventory:
            if item["name"] != "Control Panel":
                self.assertNotIn("control panel", [catalog.normalize_name(x) for x in item["aliases"]])

    def test_requested_productivity_and_game_aliases_resolve(self):
        records = [
            {"id": "a" * 64, "name": "Microsoft Word", "aliases": ["winword"], "cmd": ["winword.exe"]},
            {"id": "b" * 64, "name": "Microsoft Excel", "aliases": ["excel"], "cmd": ["excel.exe"]},
            {"id": "c" * 64, "name": "Microsoft PowerPoint", "aliases": ["powerpnt"], "cmd": ["powerpnt.exe"]},
            {"id": "d" * 64, "name": "Visual Studio Code", "aliases": ["code"], "cmd": ["code.exe"]},
            {"id": "e" * 64, "name": "EA SPORTS FC 26", "cmd": ["fc26.exe"]},
            {"id": "f" * 64, "name": "VALORANT", "cmd": ["valorant.exe"]},
            {"id": "g" * 64, "name": "Calculator", "cmd": ["calc.exe"]},
        ]
        expected = {
            "word": "Microsoft Word",
            "excel": "Microsoft Excel",
            "powerpoint": "Microsoft PowerPoint",
            "vscode": "Visual Studio Code",
            "fc": "EA SPORTS FC 26",
            "fc26": "EA SPORTS FC 26",
            "valo": "VALORANT",
            "calc": "Calculator",
        }
        for alias, name in expected.items():
            with self.subTest(alias=alias):
                result = catalog.resolve_application(alias, records)
                self.assertEqual(result.status, "matched")
                self.assertEqual(result.application["name"], name)

    def test_microsoft_vs_code_discovery_label_resolves_all_canonical_aliases(self):
        records = [
            {
                "name": "Microsoft VS Code",
                "publisher": "Microsoft Corporation",
                "cmd": [r"C:\\Users\\Example\\AppData\\Local\\Programs\\Microsoft VS Code\\Code.exe"],
            }
        ]
        for alias in ("visual studio code", "vs code", "vscode", "code"):
            with self.subTest(alias=alias):
                result = catalog.resolve_application(alias, records)
                self.assertEqual(result.status, "matched")
                self.assertEqual(result.application["name"], "Microsoft VS Code")

    def test_discovered_executable_stem_is_added_as_alias(self):
        records = catalog._merge_candidates([
            {
                "name": "Vendor Product Display Name",
                "publisher": "Example Publisher",
                "launch_targets": [{"cmd": [r"C:\\Program Files\\Vendor\\vendorapp.exe"], "priority": 1}],
            }
        ])
        self.assertEqual(len(records), 1)
        self.assertIn("vendorapp", [catalog.normalize_name(x) for x in records[0]["aliases"]])

    def test_unqualified_request_never_selects_obsolete_app_variant(self):
        records = [
            {"id": "a" * 64, "name": "Notepad (old)", "cmd": ["old-notepad.exe"]},
            {"id": "b" * 64, "name": "Calculator", "cmd": ["calc.exe"]},
        ]
        self.assertEqual(catalog.resolve_application("notepad", records).status, "not_found")

    def test_control_panel_alias_beats_apps_containing_control_panel_in_their_names(self):
        records = [
            {"id": "a" * 64, "name": "NVIDIA Control Panel", "cmd": ["nvcplui.exe"]},
            {"id": "b" * 64, "name": "XAMPP Control Panel", "cmd": ["xampp-control.exe"]},
            {"id": "c" * 64, "name": "Control Panel", "cmd": ["control.exe"]},
        ]
        result = catalog.resolve_application("control panel", records)
        self.assertEqual(result.status, "matched")
        self.assertEqual(result.application["name"], "Control Panel")

    def test_control_panel_typo_resolves_to_canonical_windows_app(self):
        records = [
            {"id": "a" * 64, "name": "NVIDIA Control Panel", "cmd": ["nvcplui.exe"]},
            {"id": "b" * 64, "name": "XAMPP Control Panel", "cmd": ["xampp-control.exe"]},
            {"id": "c" * 64, "name": "Control Panel", "cmd": ["control.exe"]},
        ]
        result = catalog.resolve_application("control paenl", records)
        self.assertEqual(result.status, "matched")
        self.assertEqual(result.application["name"], "Control Panel")

    def test_reserved_alias_does_not_select_similarly_named_wrong_app_if_target_missing(self):
        records = [
            {"id": "a" * 64, "name": "NVIDIA Control Panel", "cmd": ["nvcplui.exe"]},
            {"id": "b" * 64, "name": "XAMPP Control Panel", "cmd": ["xampp-control.exe"]},
        ]
        self.assertEqual(catalog.resolve_application("control panel", records).status, "not_found")

    def test_saved_reserved_alias_is_not_migrated_to_wrong_application(self):
        record = {
            "id": "a" * 64,
            "name": "Windows PowerShell ISE 5.1 (x86)",
            "aliases": [],
            "cmd": ["powershell_ise.exe"],
        }
        migrated = catalog.apply_saved_aliases([record], saved={"a" * 64: ["control panel"]})
        self.assertNotIn("control panel", [catalog.normalize_name(x) for x in migrated[0]["aliases"]])

    def test_windows_system_control_panel_uses_system32_fallback(self):
        with patch("vice.app_catalog.sys.platform", "win32"), \
             patch("vice.app_catalog.shutil.which", return_value=None), \
             patch("vice.app_catalog.Path.is_file", return_value=True), \
             patch("vice.app_catalog._valid_executable", side_effect=lambda value: str(value)), \
             patch.dict("os.environ", {"SystemRoot": r"C:\Windows"}):
            records = catalog._discover_system_apps()
        control_panel = next(item for item in records if item["name"] == "Control Panel")
        actual = control_panel["launch_targets"][0]["cmd"][0].replace("/", "\\")
        self.assertEqual(actual, r"C:\Windows\System32\control.exe")

    def test_legacy_voice_aliases_and_fuzzy_names_are_supported(self):
        records = [
            "Visual Studio Code", "Command Prompt", "WhatsApp",
            "Recycle Bin", "EA SPORTS FC 26",
        ]
        expected = {
            "vscode": "Visual Studio Code",
            "code": "Visual Studio Code",
            "cmd": "Command Prompt",
            "whatsap": "WhatsApp",
            "recy bin": "Recycle Bin",
            "fc26": "EA SPORTS FC 26",
        }
        for query, name in expected.items():
            with self.subTest(query=query):
                result = catalog.resolve_application(query, records)
                self.assertEqual(result.status, "matched")
                self.assertEqual(result.application["name"], name)

    def test_chrome_does_not_match_chromebook_as_a_prefix(self):
        result = catalog.resolve_application("chrome", ["Chromebook"])
        self.assertEqual(result.status, "not_found")

    def test_notepad_does_not_collapse_into_notepad_plus_plus(self):
        records = ["Notepad", "Notepad++"]
        result = catalog.resolve_application("notepad", records)
        self.assertEqual(result.status, "matched")
        self.assertEqual(result.application["name"], "Notepad")

    def test_exact_installed_name_beats_another_app_alias(self):
        records = [
            {"id": "calculator", "name": "Calculator", "aliases": ["calc"], "cmd": ["calc.exe"]},
            {"id": "calc", "name": "Calc", "aliases": [], "cmd": ["C:/Apps/Calc.exe"]},
        ]
        result = catalog.resolve_application("calc", records)
        self.assertEqual(result.status, "matched")
        self.assertEqual(result.application["name"], "Calc")

    def test_same_exact_alias_on_two_canonical_apps_is_ambiguous(self):
        records = [
            {"id": "one", "name": "First Tool", "aliases": ["my tool"], "cmd": ["one.exe"]},
            {"id": "two", "name": "Second Tool", "aliases": ["my tool"], "cmd": ["two.exe"]},
        ]
        self.assertEqual(catalog.resolve_application("my tool", records).status, "ambiguous")

    def test_microsoft_store_is_not_a_publisher_match_for_every_store_app(self):
        records = catalog._merge_candidates([
            self.candidate("Calculator", r"C:\Windows\calc.exe", "Microsoft Corporation", "Calculator"),
            self.candidate("Camera", r"C:\Windows\camera.exe", "Microsoft Corporation", "Camera"),
            self.candidate("ChatGPT", r"C:\Apps\chatgpt.exe", "Microsoft Store", "ChatGPT"),
        ])
        self.assertEqual(catalog.resolve_application("Microsoft Store", records).status, "not_found")

    def test_missing_ids_are_stabilized_before_ambiguity_resolution(self):
        records = [
            {"name": "Editor", "cmd": [r"C:\VendorA\editor.exe"], "publisher": "Vendor A"},
            {"name": "Editor", "cmd": [r"C:\VendorB\editor.exe"], "publisher": "Vendor B"},
        ]
        result = catalog.resolve_application("Editor", records)
        self.assertEqual(result.status, "ambiguous")
        self.assertEqual(len({item["id"] for item in catalog._inventory_records(records)}), 2)

    def test_shared_omen_token_stays_ambiguous_across_different_products(self):
        records = [
            {"name": "HP OMEN Gaming Hub", "cmd": ["C:/HP/OmenHub.exe"]},
            {"name": "OMEN Command Center", "cmd": ["C:/HP/CommandCenter.exe"]},
        ]
        result = catalog.resolve_application("omen", records)
        self.assertEqual(result.status, "ambiguous")
        self.assertEqual(len(result.matches), 2)

    def test_shared_fc_token_stays_ambiguous_across_game_versions(self):
        records = ["EA SPORTS FC 26", "EA SPORTS FC 25"]
        result = catalog.resolve_application("fc", records)
        self.assertEqual(result.status, "ambiguous")
        self.assertEqual(len(result.matches), 2)

    def test_ambiguous_exact_name_is_only_between_distinct_canonical_apps(self):
        records = catalog._merge_candidates([
            self.candidate("Editor", r"C:\A\editor.exe", "Vendor A", "Editor A"),
            self.candidate("Editor", r"C:\B\editor.exe", "Vendor B", "Editor B"),
        ])
        result = catalog.resolve_application("Editor", records)
        self.assertEqual(result.status, "ambiguous")
        self.assertEqual(len(result.matches), 2)

    def test_publisher_disambiguation_is_scoped_to_pending_candidates(self):
        records = catalog._merge_candidates([
            self.candidate("Editor", r"C:\A\editor.exe", "Vendor A", "Editor A"),
            self.candidate("Editor", r"C:\B\editor.exe", "Vendor B", "Editor B"),
        ])
        pending = {"candidates": [{"identity": item["id"]} for item in records]}
        chosen = catalog.resolve_application_choice("Vendor B", pending, records)
        self.assertEqual(chosen.status, "matched")
        self.assertEqual(chosen.application["publisher"], "Vendor B")
        self.assertEqual(catalog.resolve_application("Vendor B", records).status, "not_found")

    def test_canonical_id_remains_compatible_with_existing_approval_handoff(self):
        record = catalog._merge_candidates([
            self.candidate("Notepad", r"C:\Windows\notepad.exe", "Microsoft Corporation", "Notepad")
        ])[0]
        from vice.action_feedback import _app_launch_details
        self.assertRegex(record["id"], r"^[a-f0-9]{64}$")
        self.assertEqual(
            _app_launch_details("APP_LAUNCH:" + record["id"] + ":Notepad"),
            ("Notepad", record["id"]),
        )

    def test_numbered_choice_is_bound_to_canonical_identity(self):
        records = catalog._merge_candidates([
            self.candidate("Editor", r"C:\A\editor.exe", "Vendor A", "Editor A"),
            self.candidate("Editor", r"C:\B\editor.exe", "Vendor B", "Editor B"),
        ])
        pending = {"candidates": [{"identity": item["id"]} for item in records]}
        chosen = catalog.resolve_application_choice("2", pending, records)
        self.assertEqual(chosen.status, "matched")
        self.assertEqual(chosen.application["id"], records[1]["id"])

    def test_eight_reported_windows_apps_each_collapse_to_one_canonical_record(self):
        candidates = [
            self.candidate("chrome", r"C:\ChromeA\chrome.exe", "Google LLC", "Google Chrome"),
            self.candidate("Chrome", r"D:\ChromeB\chrome.exe", "Google LLC", "Google Chrome"),
            {
                "name": "Notepad", "publisher": "CN=Microsoft Corporation, O=Microsoft Corporation",
                "aumid": "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App",
                "launch_targets": [{"cmd": ["explorer.exe", r"shell:AppsFolder\Microsoft.WindowsNotepad_8wekyb3d8bbwe!App"], "priority": 20}],
            },
            self.candidate("notepad", r"C:\Windows\System32\notepad.exe", "Microsoft Corporation", "Notepad"),
            self.candidate("Control Panel", r"C:\Windows\System32\control.exe", "Microsoft Corporation", "Control Panel"),
            self.candidate("File Explorer", r"C:\Windows\explorer.exe", "Microsoft Corporation", "Windows Explorer"),
            {
                "name": "Calculator", "publisher": "CN=Microsoft Corporation",
                "aumid": "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App",
                "launch_targets": [{"cmd": ["explorer.exe", r"shell:AppsFolder\Microsoft.WindowsCalculator_8wekyb3d8bbwe!App"], "priority": 20}],
            },
            self.candidate("Calculator", r"C:\Windows\System32\calc.exe", "Microsoft Corporation", "Calculator"),
            {
                "name": "Photos", "publisher": "CN=Microsoft Corporation",
                "aumid": "Microsoft.Photos_8wekyb3d8bbwe!App",
                "launch_targets": [{"cmd": ["explorer.exe", r"shell:AppsFolder\Microsoft.Photos_8wekyb3d8bbwe!App"], "priority": 20}],
            },
            self.candidate("Photos", r"C:\Apps\OneDrive.App.exe", "Microsoft Corporation", "Microsoft Photos"),
            {
                "name": "Microsoft Store", "publisher": "CN=Microsoft Corporation",
                "aumid": "Microsoft.WindowsStore_8wekyb3d8bbwe!App",
                "launch_targets": [{"cmd": ["explorer.exe", r"shell:AppsFolder\Microsoft.WindowsStore_8wekyb3d8bbwe!App"], "priority": 20}],
            },
            {
                "name": "Microsoft Store", "publisher": "Microsoft Corporation",
                "aumid": "Microsoft.WindowsStore_8wekyb3d8bbwe!App",
                "launch_targets": [{"cmd": ["explorer.exe", r"shell:AppsFolder\Microsoft.WindowsStore_8wekyb3d8bbwe!App"], "priority": 20}],
            },
            {
                "name": "Paint", "publisher": "CN=Microsoft Corporation",
                "aumid": "Microsoft.Paint_8wekyb3d8bbwe!App",
                "launch_targets": [{"cmd": ["explorer.exe", r"shell:AppsFolder\Microsoft.Paint_8wekyb3d8bbwe!App"], "priority": 20}],
            },
            self.candidate("Paint", r"C:\Windows\System32\mspaint.exe", "Microsoft Corporation", "Paint"),
        ]
        records = catalog._merge_candidates(candidates)
        self.assertEqual(len(records), 8)
        expected = {
            "chrome": "Google Chrome",
            "notepad": "Notepad",
            "control panel": "Control Panel",
            "file explorer": "File Explorer",
            "calc": "Calculator",
            "photos": "Photos",
            "microsoft store": "Microsoft Store",
            "paint": "Paint",
        }
        for query, name in expected.items():
            with self.subTest(query=query):
                result = catalog.resolve_application(query, records)
                self.assertEqual(result.status, "matched")
                self.assertEqual(result.application["name"], name)

    def test_old_application_identity_token_resolves_after_catalogue_replacement(self):
        from vice.supplied_ui.application_library import application_launch_identity
        import hashlib
        record = {
            "id": "Notepad",
            "name": "Notepad",
            "cmd": [r"C:\Windows\System32\notepad.exe"],
        }
        legacy_token = hashlib.sha256(
            application_launch_identity(record).encode("utf-8")
        ).hexdigest()
        resolved = catalog.resolve_application_identity(legacy_token, [record])
        self.assertEqual(resolved.status, "matched")
        self.assertEqual(resolved.application["name"], "Notepad")

    def test_old_path_and_aumid_alias_keys_are_migrated_into_new_catalogue(self):
        record = {
            "id": "app:new-canonical-id",
            "name": "Notepad",
            "shortcut_paths": [r"C:\Users\Test\Start Menu\Programs\Notepad.lnk"],
            "launch_targets": [
                {"cmd": [r"C:\Windows\System32\notepad.exe"], "priority": 1},
                {"cmd": ["explorer.exe", r"shell:AppsFolder\Microsoft.WindowsNotepad_8wekyb3d8bbwe!App"], "priority": 20},
            ],
            "aliases": [],
        }
        saved = {
            r"path:c:\windows\system32\notepad.exe": ["old notepad alias"],
            "aumid:microsoft.windowsnotepad_8wekyb3d8bbwe!app": ["legacy packaged alias"],
            r"path:c:\users\test\start menu\programs\notepad.lnk": ["legacy shortcut alias"],
        }
        applied = catalog.apply_saved_aliases([record], saved)[0]
        self.assertIn("old notepad alias", applied["aliases"])
        self.assertIn("legacy packaged alias", applied["aliases"])
        self.assertIn("legacy shortcut alias", applied["aliases"])

    def test_user_aliases_persist_under_canonical_id(self):
        record = {
            "id": "a" * 64,
            "name": "Example App",
            "aliases": [],
            "cmd": ["C:/Apps/Example.exe"],
        }
        saved = {}
        def save(updates):
            saved.clear()
            saved.update(updates["vice_app_aliases"])
        with patch("vice.config.load_config", return_value={"vice_app_aliases": {}}), patch(
            "vice.config.save_config_updates", side_effect=save
        ):
            self.assertTrue(catalog.add_application_alias(record, "my example", [record]))
        self.assertEqual(saved[record["id"]], ["my example"])
        self.assertIn("my example", catalog.apply_saved_aliases([record], saved)[0]["aliases"])

    def test_legacy_name_to_command_mapping_is_adapted_without_old_resolver(self):
        result = catalog.resolve_application("calc", {"Calculator": ["C:/Windows/calc.exe"]})
        self.assertEqual(result.status, "matched")
        self.assertEqual(result.application["name"], "Calculator")

    def test_game_discovery_providers_are_included_in_canonical_catalog(self):
        from unittest.mock import patch
        with (
            patch("vice.app_catalog.sys.platform", "win32"),
            patch("vice.app_catalog._discover_steam_apps", return_value={
                "Steam Example": ["steam://rungameid/12345"],
            }),
            patch("vice.app_catalog._discover_ea_games", return_value={}),
            patch("vice.app_catalog._discover_epic_games", return_value={}),
            patch("vice.app_catalog._discover_xbox_games", return_value={}),
            patch("vice.app_catalog._package_metadata", return_value={}),
            patch("vice.app_catalog._discover_start_apps", return_value=[]),
            patch("vice.app_catalog._resolve_shortcuts", return_value=[]),
            patch("vice.app_catalog._discover_registry_apps", return_value=[]),
            patch("vice.app_catalog._discover_app_paths", return_value=[]),
            patch("vice.app_catalog._discover_system_apps", return_value=[]),
            patch("vice.app_catalog._file_metadata", return_value={}),
        ):
            records = catalog.discover_applications(refresh=True)
        game = next(item for item in records if item["name"] == "Steam Example")
        self.assertTrue(game["is_game"])
        self.assertEqual(game["category"], "Installed game")
        self.assertEqual(game["cmd"], ["steam://rungameid/12345"])
        self.assertEqual(game["launch_targets"][0]["kind"], "steam_uri")

    def test_all_supported_game_launchers_emit_typed_canonical_records(self):
        from unittest.mock import patch
        with (
            patch("vice.app_catalog.sys.platform", "win32"),
            patch("vice.app_catalog._discover_steam_apps", return_value={
                "EA Sports FC 26": ["steam://rungameid/12345"],
            }),
            patch("vice.app_catalog._discover_ea_games", return_value={
                "It Takes Two": [r"C:\\Games\\ItTakesTwo.exe"],
            }),
            patch("vice.app_catalog._discover_epic_games", return_value={
                "Rocket League": [r"D:\\Epic\\RocketLeague.exe"],
            }),
            patch("vice.app_catalog._discover_xbox_games", return_value={
                "Minecraft": ["explorer.exe", r"shell:AppsFolder\Microsoft.MinecraftUWP_8wekyb3d8bbwe!App"],
            }),
            patch("vice.app_catalog._valid_executable", side_effect=lambda value: str(value)),
        ):
            records = catalog._discover_game_candidates()
        by_name = {record["name"]: record for record in records}
        self.assertEqual(by_name["EA Sports FC 26"]["launch_targets"][0]["kind"], "steam_uri")
        self.assertEqual(by_name["It Takes Two"]["launch_targets"][0]["kind"], "executable")
        self.assertEqual(by_name["Rocket League"]["launch_targets"][0]["kind"], "executable")
        self.assertEqual(by_name["Minecraft"]["launch_targets"][0]["kind"], "aumid")
        self.assertTrue(all(record["is_game"] for record in records))


    def test_merged_record_exposes_consistent_typed_launch_metadata(self):
        record = catalog._merge_candidates([{
            "name": "Example Editor Pro",
            "publisher": "Example Inc.",
            "source": "start_menu",
            "launch_targets": [{
                "cmd": [r"C:\\Apps\\Editor\\editor.exe", "--safe-mode"],
                "kind": "executable",
                "priority": 1,
                "working_directory": r"C:\\Apps\\Editor",
            }],
        }])[0]
        self.assertEqual(record["executable"], r"C:\\Apps\\Editor\\editor.exe")
        self.assertEqual(record["launch_kind"], "executable")
        self.assertEqual(record["args"], ["--safe-mode"])
        self.assertEqual(record["working_directory"], r"C:\\Apps\\Editor")
        self.assertEqual(record["edition_key"], "pro")
        self.assertEqual(record["cmd"], [record["executable"], *record["args"]])

    def test_known_aliases_are_preloaded_for_windows_apps(self):
        rows = [{
            "name": "Microsoft Store",
            "publisher": "Microsoft Corporation",
            "aumid": "Microsoft.WindowsStore_8wekyb3d8bbwe!App",
            "launch_targets": [{"cmd": ["explorer.exe", r"shell:AppsFolder\Microsoft.WindowsStore_8wekyb3d8bbwe!App"], "priority": 20}],
        }]
        record = catalog._merge_candidates(rows)[0]
        self.assertIn("store", record["aliases"])
        self.assertEqual(catalog.resolve_application("store", [record]).application["name"], "Microsoft Store")


    def test_discovery_cache_can_be_explicitly_invalidated(self):
        catalog._CACHE = [{"name": "stale snapshot"}]
        catalog._CACHE_AT = 123.0
        catalog.invalidate_discovery_cache()
        self.assertIsNone(catalog._CACHE)
        self.assertEqual(catalog._CACHE_AT, 0.0)



    def test_start_menu_discovery_scans_current_user_and_all_users(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            user = base / "user"
            machine = base / "machine"
            user_root = user / "Microsoft/Windows/Start Menu/Programs"
            machine_root = machine / "Microsoft/Windows/Start Menu/Programs"
            user_root.mkdir(parents=True)
            machine_root.mkdir(parents=True)
            user_shortcut = user_root / "User App.lnk"
            machine_shortcut = machine_root / "Machine App.lnk"
            user_shortcut.touch()
            machine_shortcut.touch()
            with patch.dict("os.environ", {"APPDATA": str(user), "PROGRAMDATA": str(machine)}):
                paths = catalog._start_menu_shortcuts()
        self.assertEqual(set(paths), {str(user_shortcut), str(machine_shortcut)})

    def test_get_start_apps_records_package_identity_and_publisher(self):
        aumid = "Microsoft.Photos_8wekyb3d8bbwe!App"
        with patch("vice.app_catalog._run_powershell", return_value=[{
            "Name": "Photos", "AppID": aumid,
        }]):
            records = catalog._discover_start_apps({
                "microsoft.photos_8wekyb3d8bbwe": {"publisher": "Microsoft Corporation"},
            })
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["aumid"], aumid)
        self.assertEqual(records[0]["publisher"], "Microsoft Corporation")
        self.assertEqual(records[0]["launch_targets"][0]["kind"], "aumid")

    def test_registry_and_app_paths_scan_both_hives_and_bitness_views(self):
        from unittest.mock import patch
        class FakeWinreg:
            HKEY_CURRENT_USER = "HKCU"
            HKEY_LOCAL_MACHINE = "HKLM"
            KEY_READ = 1
            KEY_WOW64_64KEY = 2
            KEY_WOW64_32KEY = 4
            def __init__(self):
                self.calls = []
            def OpenKey(self, hive, path, *args):
                self.calls.append((hive, path, args))
                return (hive, path)
            def QueryInfoKey(self, key):
                return (0, 0, 0)
            def CloseKey(self, key):
                return None
        fake = FakeWinreg()
        with patch("vice.app_catalog.sys.platform", "win32"), patch.dict("sys.modules", {"winreg": fake}):
            self.assertEqual(catalog._discover_registry_apps(), [])
            registry_calls = list(fake.calls)
            fake.calls.clear()
            self.assertEqual(catalog._discover_app_paths(), [])
            app_path_calls = list(fake.calls)
        expected = {
            ("HKCU", 1 | 2), ("HKCU", 1 | 4),
            ("HKLM", 1 | 2), ("HKLM", 1 | 4),
        }
        self.assertEqual(
            {(hive, args[-1]) for hive, _path, args in registry_calls},
            expected,
        )
        self.assertEqual(
            {(hive, args[-1]) for hive, _path, args in app_path_calls},
            expected,
        )



    def test_canonical_filter_rejects_redistributables_and_helper_binaries(self):
        candidates = [
            {
                "name": "Microsoft Visual C++ 2015-2022 Redistributable",
                "publisher": "Microsoft Corporation",
                "launch_targets": [{"cmd": [r"C:\\Windows\\System32\\vcredist.exe"], "kind": "executable"}],
            },
            {
                "name": "Example App Background Helper",
                "publisher": "Example Inc.",
                "launch_targets": [{"cmd": [r"C:\\Apps\\Example\\example_helper.exe"], "kind": "executable"}],
            },
            {
                "name": "Example App",
                "publisher": "Example Inc.",
                "launch_targets": [{"cmd": [r"C:\\Apps\\GoogleUpdate.exe"], "kind": "executable"}],
            },
        ]
        self.assertEqual(catalog._merge_candidates(candidates), [])



    def test_builtin_aliases_are_shorthand_not_redundant_display_name_variants(self):
        for canonical, aliases in catalog.BUILTIN_ALIASES.items():
            canonical_normalized = catalog.normalize_name(canonical)
            for alias in aliases:
                with self.subTest(canonical=canonical, alias=alias):
                    self.assertNotEqual(catalog.normalize_name(alias), canonical_normalized)
                    self.assertFalse(
                        catalog.normalize_name(alias).startswith(canonical_normalized + " "),
                        "A built-in alias must not merely append a generic product descriptor.",
                    )
        self.assertNotIn("whatsapp", catalog.BUILTIN_ALIASES)
        self.assertNotIn("telegram", catalog.BUILTIN_ALIASES)
        self.assertNotIn("discord", catalog.BUILTIN_ALIASES)
        self.assertNotIn("zoom", catalog.BUILTIN_ALIASES)
        self.assertEqual(catalog.BUILTIN_ALIASES["valorant"], ("valo",))
        self.assertEqual(catalog.BUILTIN_ALIASES["microsoft store"], ("store",))

    def test_builtin_alias_inventory_does_not_store_the_canonical_name_as_its_own_alias(self):
        record = {
            "id": "whatsapp-id",
            "name": "WhatsApp",
            "aliases": ["WhatsApp", "WhatsApp Desktop"],
            "cmd": [r"C:\\Apps\\WhatsApp.exe"],
        }
        catalog.apply_saved_aliases([record], saved={})
        normalized = {catalog.normalize_name(value) for value in record["aliases"]}
        self.assertNotIn("whatsapp", normalized)
        self.assertIn("whatsapp desktop", normalized)

if __name__ == "__main__":
    unittest.main()
