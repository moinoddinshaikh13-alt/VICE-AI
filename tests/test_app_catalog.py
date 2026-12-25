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
        ])
        self.assertEqual(len(records), 1)
        self.assertEqual(len(records[0]["launch_targets"]), 2)

    def test_same_display_name_from_different_publishers_stays_distinct(self):
        records = catalog._merge_candidates([
            self.candidate("Editor", r"C:\VendorA\editor.exe", "Vendor A", "Editor A"),
            self.candidate("Editor", r"C:\VendorB\editor.exe", "Vendor B", "Editor B"),
        ])
        self.assertEqual(len(records), 2)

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

    def test_microsoft_store_is_not_a_publisher_match_for_every_store_app(self):
        records = catalog._merge_candidates([
            self.candidate("Calculator", r"C:\Windows\calc.exe", "Microsoft Corporation", "Calculator"),
            self.candidate("Camera", r"C:\Windows\camera.exe", "Microsoft Corporation", "Camera"),
            self.candidate("ChatGPT", r"C:\Apps\chatgpt.exe", "Microsoft Store", "ChatGPT"),
        ])
        self.assertEqual(catalog.resolve_application("Microsoft Store", records).status, "not_found")

    def test_ambiguous_exact_name_is_only_between_distinct_canonical_apps(self):
        records = catalog._merge_candidates([
            self.candidate("Editor", r"C:\A\editor.exe", "Vendor A", "Editor A"),
            self.candidate("Editor", r"C:\B\editor.exe", "Vendor B", "Editor B"),
        ])
        result = catalog.resolve_application("Editor", records)
        self.assertEqual(result.status, "ambiguous")
        self.assertEqual(len(result.matches), 2)

    def test_numbered_choice_is_bound_to_canonical_identity(self):
        records = catalog._merge_candidates([
            self.candidate("Editor", r"C:\A\editor.exe", "Vendor A", "Editor A"),
            self.candidate("Editor", r"C:\B\editor.exe", "Vendor B", "Editor B"),
        ])
        pending = {"candidates": [{"identity": item["id"]} for item in records]}
        chosen = catalog.resolve_application_choice("2", pending, records)
        self.assertEqual(chosen.status, "matched")
        self.assertEqual(chosen.application["id"], records[1]["id"])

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


if __name__ == "__main__":
    unittest.main()
