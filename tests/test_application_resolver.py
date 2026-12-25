import unittest
from unittest.mock import patch

from vice.application_resolver import (
    add_application_alias, build_application_records, get_application_aliases,
    rank_application_entries, remove_application_alias, resolve_application,
    application_identity_token, resolve_application_choice,
)
from vice.supplied_ui.application_library import application_launch_identity


class ApplicationResolverTests(unittest.TestCase):
    def setUp(self):
        self.inventory = [
            {"id": "ea sports fc 26", "name": "EA SPORTS FC 26", "cmd": ["C:/Games/FC26.exe"], "publisher": "Electronic Arts", "is_game": True},
            {"id": "ea sports fc 25", "name": "EA SPORTS FC 25", "cmd": ["C:/Games/FC25.exe"], "publisher": "Electronic Arts", "is_game": True},
            {"id": "hp omen gaming hub", "name": "HP OMEN Gaming Hub", "cmd": ["C:/Program Files/HP/OMEN/OmenHub.exe"], "publisher": "HP Inc."},
            {"id": "omen command center", "name": "OMEN Command Center", "cmd": ["C:/Program Files/HP/OMEN/CommandCenter.exe"], "publisher": "HP Inc."},
        ]

    def test_fc26_variants_resolve_from_installed_inventory(self):
        for phrase in ("fc26", "fc 26", "EA sports FC 26"):
            result = resolve_application(phrase, self.inventory)
            self.assertEqual(result.status, "matched", phrase)
            self.assertEqual(result.application["name"], "EA SPORTS FC 26")

    def test_fc_alone_is_ambiguous_when_multiple_versions_are_installed(self):
        result = resolve_application("fc", self.inventory)
        self.assertEqual(result.status, "ambiguous")
        self.assertEqual(set(result.candidate_names), {"EA SPORTS FC 26", "EA SPORTS FC 25"})

    def test_omen_hub_handles_asr_spacing_and_token_order(self):
        for phrase in ("omen hub", "HP omen hub", "oh men hub"):
            result = resolve_application(phrase, self.inventory)
            self.assertEqual(result.status, "matched", phrase)
            self.assertEqual(result.application["name"], "HP OMEN Gaming Hub")

    def test_omen_alone_is_ambiguous_for_multiple_omen_products(self):
        self.assertEqual(resolve_application("omen", self.inventory).status, "ambiguous")

    def test_typo_tolerance_is_bounded(self):
        result = resolve_application("whatsap", [{"name": "WhatsApp", "cmd": ["C:/Apps/WhatsApp.exe"]}])
        self.assertEqual(result.status, "matched")
        self.assertEqual(result.application["name"], "WhatsApp")

    def test_competing_fuzzy_application_matches_require_clarification(self):
        inventory = [
            {"name": "WhatsApp", "cmd": ["C:/Apps/WhatsApp.exe"]},
            {"name": "WhatApp", "cmd": ["C:/Apps/WhatApp.exe"]},
        ]
        result = resolve_application("whatsap", inventory, aliases={})
        self.assertEqual(result.status, "ambiguous")
        self.assertEqual(set(result.candidate_names), {"WhatsApp", "WhatApp"})

        # An exact installed name remains authoritative over a fuzzy lookalike.
        exact = resolve_application("WhatsApp", inventory, aliases={})
        self.assertEqual(exact.status, "matched")
        self.assertEqual(exact.application["name"], "WhatsApp")

    def test_longer_product_name_is_not_treated_as_a_truncated_app_prefix(self):
        result = resolve_application("chromebook", [
            {"name": "Chrome", "cmd": ["C:/Apps/chrome.exe"]}
        ])
        self.assertEqual(result.status, "not_found")

    def test_google_browser_alias_resolves_to_google_chrome(self):
        inventory = [
            {"name": "Google Chrome", "cmd": ["C:/Program Files/Google/Chrome/Application/chrome.exe"]},
            {"name": "Microsoft Edge", "cmd": ["C:/Program Files/Microsoft/Edge/msedge.exe"]},
        ]
        result = resolve_application("google browser", inventory, aliases={})
        self.assertEqual(result.status, "matched")
        self.assertEqual(result.application["name"], "Google Chrome")
        self.assertEqual(result.matches[0].matched_on, "default_alias")

    def test_chrome_does_not_resolve_to_chromebook(self):
        result = resolve_application("chrome", [
            {"name": "Chromebook", "cmd": ["C:/Apps/Chromebook.exe"]}
        ])
        self.assertEqual(result.status, "not_found")

    def test_omen_hub_search_does_not_match_omen_command_center(self):
        results = rank_application_entries("omen hub", self.inventory)
        self.assertEqual([item["name"] for item in results], ["HP OMEN Gaming Hub"])

    def test_uninstaller_entries_are_excluded(self):
        result = resolve_application("fc26", [
            {"name": "EA SPORTS FC 26 Uninstall", "cmd": ["C:/Games/unins000.exe"]},
            self.inventory[0],
        ])
        self.assertEqual(result.status, "matched")
        self.assertEqual(result.application["name"], "EA SPORTS FC 26")

    def test_publisher_metadata_is_never_treated_as_an_application_name(self):
        inventory = [
            {"name": "Calculator", "cmd": ["calc.exe"], "publisher": "Microsoft Store", "source": "packaged_app"},
            {"name": "Camera", "cmd": ["explorer.exe", "shell:AppsFolder\\Microsoft.Camera!App"], "publisher": "Microsoft Store", "source": "packaged_app"},
            {"name": "ChatGPT", "cmd": ["explorer.exe", "shell:AppsFolder\\OpenAI.ChatGPT!App"], "publisher": "Microsoft Store", "source": "packaged_app"},
        ]
        result = resolve_application("Microsoft Store", inventory, aliases={})
        self.assertEqual(result.status, "not_found")
        self.assertEqual(rank_application_entries("Microsoft Store", inventory, aliases={}), [])

    def test_executable_and_package_metadata_are_not_fuzzy_application_aliases(self):
        inventory = [
            {"name": "Calculator", "cmd": ["calc.exe"], "package_id": "Microsoft.WindowsCalculator!App"},
            {"name": "Camera", "cmd": ["camera.exe"], "package_id": "Microsoft.WindowsCamera!App"},
        ]
        self.assertEqual(resolve_application("WindowsCalculator", inventory, aliases={}).status, "not_found")
        self.assertEqual(resolve_application("camera.exe", inventory, aliases={}).status, "not_found")

    def test_publisher_version_and_package_metadata_are_preserved(self):
        records = build_application_records(
            {"Example Store App": ["explorer.exe", r"shell:AppsFolder\Publisher.Example!Main"]},
            metadata={"example store app": {"publisher": "Example Publisher", "version": "2.4"}},
        )
        self.assertEqual(records[0]["publisher"], "Example Publisher")
        self.assertEqual(records[0]["version"], "2.4")
        self.assertEqual(records[0]["package_id"], "Publisher.Example!Main")

    def test_user_alias_round_trip_uses_stable_identity(self):
        record = {"name": "Example App", "cmd": ["C:/Apps/Example.exe"]}
        identity = application_launch_identity(record)
        saved = {}
        def save(updates):
            saved.clear()
            saved.update(updates["vice_app_aliases"])
        with patch("vice.config.load_config", side_effect=lambda: {"vice_app_aliases": saved}), patch(
            "vice.config.save_config_updates", side_effect=save
        ):
            self.assertTrue(add_application_alias(record, "my editor"))
            aliases = get_application_aliases({"vice_app_aliases": saved})
            self.assertIn("my editor", aliases[identity])
            self.assertEqual(resolve_application("my editor", [record], aliases=aliases).status, "matched")
            self.assertTrue(remove_application_alias(record, "my editor"))
            self.assertEqual(get_application_aliases({"vice_app_aliases": saved}), {})

    def test_alias_collision_is_rejected(self):
        first = {"name": "First App", "cmd": ["C:/Apps/First.exe"]}
        second = {"name": "Second App", "cmd": ["C:/Apps/Second.exe"]}
        saved = {application_launch_identity(first): ["my tool"]}
        with patch("vice.config.load_config", return_value={"vice_app_aliases": saved}):
            with self.assertRaises(ValueError):
                add_application_alias(second, "my tool")

    def test_search_ranks_fuzzy_matches(self):
        results = rank_application_entries("omen hub", self.inventory)
        self.assertEqual([x["name"] for x in results], ["HP OMEN Gaming Hub"])


    def test_duplicate_display_names_are_preserved_and_candidates_are_distinguishable(self):
        candidates = [
            {"name": "Example App", "cmd": ["C:/EA/Example.exe"], "publisher": "Publisher One", "version": "1.0"},
            {"name": "Example App", "cmd": ["C:/Steam/Example.exe"], "publisher": "Publisher Two", "version": "2.0"},
        ]
        result = resolve_application("Example App", candidates)
        self.assertEqual(result.status, "ambiguous")
        self.assertEqual(len(result.candidate_names), 2)
        self.assertEqual(len(result.candidate_labels), 2)
        self.assertTrue(any("Publisher One" in label for label in result.candidate_labels))
        self.assertTrue(any("Publisher Two" in label for label in result.candidate_labels))

    def test_exact_default_alias_beats_nearby_fuzzy_application_names(self):
        inventory = [
            {"name": "Calculator", "cmd": ["C:/Windows/calc.exe"]},
            {"name": "CalcuPro", "cmd": ["C:/Apps/CalcuPro.exe"]},
        ]
        result = resolve_application("calc", inventory, aliases={})
        self.assertEqual(result.status, "matched")
        self.assertEqual(result.application["name"], "Calculator")
        self.assertEqual(result.matches[0].matched_on, "default_alias")

    def test_exact_installed_name_beats_another_apps_default_alias(self):
        inventory = [
            {"name": "Calculator", "cmd": ["C:/Windows/calc.exe"]},
            {"name": "Calc", "cmd": ["C:/Apps/Calc.exe"]},
        ]
        result = resolve_application("calc", inventory, aliases={})
        self.assertEqual(result.status, "matched")
        self.assertEqual(result.application["name"], "Calc")
        self.assertEqual(result.matches[0].matched_on, "name")

    def test_calculator_default_alias_survives_merged_secondary_display_label(self):
        # Windows discovery can collapse multiple labels for one executable
        # into a primary name plus inventory aliases. The built-in "calc"
        # alias must still identify Calculator, not a Calc-prefixed lookalike.
        calculator = {
            "name": "Calc Mathematics",
            "aliases": ["Calculator"],
            "cmd": ["C:/Windows/System32/calc.exe"],
        }
        lookalike = {
            "name": "Calc Mathematics Pro",
            "cmd": ["C:/Apps/CalcMathPro.exe"],
        }
        result = resolve_application("calc", [calculator, lookalike], aliases={})
        self.assertEqual(result.status, "matched")
        self.assertEqual(result.application["name"], "Calc Mathematics")
        self.assertEqual(result.matches[0].matched_on, "default_alias")

    def test_saved_alias_beats_fuzzy_name_lookalikes(self):
        target = {"name": "My Editor", "cmd": ["C:/Apps/Editor.exe"]}
        lookalike = {"name": "Workbanch", "cmd": ["C:/Apps/Workbanch.exe"]}
        aliases = {application_launch_identity(target): ["workbench"]}
        result = resolve_application("workbench", [target, lookalike], aliases=aliases)
        self.assertEqual(result.status, "matched")
        self.assertEqual(result.application["name"], "My Editor")
        self.assertEqual(result.matches[0].matched_on, "saved_alias")

    def test_inventory_aliases_are_used_without_product_specific_hardcoding(self):
        record = {
            "name": "Example Utility",
            "cmd": ["C:/Apps/Example.exe"],
            "aliases": ["my custom tool"],
        }
        result = resolve_application("my custom tool", [record])
        self.assertEqual(result.status, "matched")
        self.assertEqual(result.application["name"], "Example Utility")

    def test_application_choice_second_one_stays_bound_to_its_pending_candidate_list(self):
        edge = {
            "name": "Microsoft Edge",
            "cmd": [r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"],
            "publisher": "Microsoft Corporation",
        }
        chrome = {
            "name": "Google Chrome",
            "cmd": [r"C:\Program Files\Google\Chrome\Application\chrome.exe"],
            "publisher": "Google LLC",
        }
        unrelated = {
            "name": "Control Panel",
            "cmd": ["control.exe"],
            "publisher": "Microsoft Corporation",
        }
        pending = {
            "kind": "application_selection",
            "candidates": [
                {"identity": application_identity_token(edge), "label": "Microsoft Edge — Microsoft Corporation"},
                {"identity": application_identity_token(chrome), "label": "Google Chrome — Google LLC"},
            ],
        }
        result = resolve_application_choice("Open the second one", pending, [edge, chrome, unrelated])
        self.assertEqual(result.status, "matched")
        self.assertEqual(result.application["name"], "Google Chrome")

    def test_application_choice_accepts_explicit_correction_prefixes(self):
        edge = {
            "name": "Microsoft Edge",
            "cmd": ["C:/Program Files/Microsoft/Edge/Application/msedge.exe"],
            "publisher": "Microsoft Corporation",
        }
        chrome = {
            "name": "Google Chrome",
            "cmd": ["C:/Program Files/Google/Chrome/Application/chrome.exe"],
            "publisher": "Google LLC",
        }
        pending = {
            "kind": "application_selection",
            "candidates": [
                {"identity": application_identity_token(edge), "label": "Microsoft Edge — Microsoft Corporation"},
                {"identity": application_identity_token(chrome), "label": "Google Chrome — Google LLC"},
            ],
        }
        for answer in ("No, I meant Edge", "I meant Microsoft Edge", "Actually, Edge"):
            with self.subTest(answer=answer):
                result = resolve_application_choice(answer, pending, [edge, chrome])
                self.assertEqual(result.status, "matched")
                self.assertEqual(result.application["name"], "Microsoft Edge")

    def test_unicode_application_names_and_aliases_are_supported(self):
        record = {
            "name": "照片查看器",
            "cmd": ["C:/Apps/Photos.exe"],
            "aliases": ["我的照片"],
        }
        self.assertEqual(resolve_application("照片查看器", [record]).status, "matched")
        alias = resolve_application("我的照片", [record])
        self.assertEqual(alias.status, "matched")
        self.assertEqual(alias.application["name"], "照片查看器")


    def test_supporting_updater_and_crash_reporter_executables_are_not_resolvable(self):
        for executable in (
            "GoogleUpdate.exe", "ExampleUpdater.exe",
            "crashpad_handler.exe", "CrashReporter.exe",
        ):
            with self.subTest(executable=executable):
                result = resolve_application(
                    "Example App",
                    [{"name": "Example App", "cmd": [f"C:/Apps/{executable}"]}],
                    aliases={},
                )
                self.assertEqual(result.status, "not_found")



    def test_supporting_library_driver_and_installer_files_are_not_resolvable(self):
        from vice.application_resolver import resolve_application
        for suffix in (".dll", ".sys", ".ocx", ".mui", ".cpl", ".msi", ".msp", ".manifest"):
            with self.subTest(suffix=suffix):
                result = resolve_application(
                    "Example Support",
                    [{"name": "Example Support", "cmd": [r"C:\\Apps\\Example" + suffix]}],
                )
                self.assertNotEqual(result.status, "matched")


    def test_known_windows_and_vendor_helper_executables_are_not_resolvable(self):
        helpers = (
            "claude-ssh-askpass.exe", "WindowsPackageManagerServer.exe", "winget.exe",
            "msoadfsb.exe", "msoasb.exe", "msoxmled.exe", "SDXHelper.exe",
            "skypeserver.exe", "XboxPcAppAdminServer.exe",
        )
        for executable in helpers:
            with self.subTest(executable=executable):
                result = resolve_application(
                    "Example App",
                    [{"name": "Example App", "cmd": ["C:/Program Files/Support/" + executable]}],
                    aliases={},
                )
                self.assertEqual(result.status, "not_found")

if __name__ == "__main__":
    unittest.main()
