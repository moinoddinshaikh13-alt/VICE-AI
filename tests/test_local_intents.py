import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from vice.local_intents import (
    is_local_query_request, is_unavailable_live_fact_request,
    resolve_local_query, resolve_unavailable_live_fact,
)


class LocalIntentTests(unittest.TestCase):
    def test_live_weather_fast_path_detector_is_separate_from_educational_questions(self):
        self.assertTrue(is_unavailable_live_fact_request("Weather in Pune"))
        self.assertTrue(is_unavailable_live_fact_request("Will it rain tomorrow?"))
        self.assertFalse(is_unavailable_live_fact_request("Explain how weather works"))
        self.assertFalse(is_unavailable_live_fact_request("What is weather?"))
        self.assertFalse(is_unavailable_live_fact_request("What causes rain?"))

    def test_local_query_intent_detector_matches_read_only_fast_paths_without_executing_them(self):
        for question in (
            "What time is it?",
            "Show my PC specs",
            "List installed apps",
            "Show open windows",
            "Check my battery status",
            "Run diagnostics",
        ):
            with self.subTest(question=question):
                self.assertTrue(is_local_query_request(question))
        for question in (
            "Explain time complexity",
            "What is RAM?",
            "How do I check battery health?",
            "open Windows Settings",
            "I am worried about my computer",
        ):
            with self.subTest(question=question):
                self.assertFalse(is_local_query_request(question))

    def test_routes_wifi_connection_status_to_verified_network_report(self):
        with patch("vice.local_intents.network_report", return_value="NETWORK") as report:
            for question in (
                "Is my Wi-Fi connected?",
                "Check WiFi status",
                "Is my wifi on?",
                "Show Wi-Fi connection status",
            ):
                with self.subTest(question=question):
                    self.assertEqual(resolve_local_query(question), "NETWORK")
            self.assertEqual(report.call_count, 4)

    def test_routes_backup_inventory_read_only(self):
        with patch("vice.local_intents.list_backups", return_value=[]) as backups:
            self.assertEqual(resolve_local_query("List VICE backups"), "No local VICE backups were found.")
            backups.assert_called_once()

    def test_routes_startup_status_read_only(self):
        with patch("vice.local_intents.startup_status", return_value={"enabled": True, "command": "pythonw.exe"}):
            self.assertEqual(resolve_local_query("Show Windows startup status"), "VICE sign-in startup is enabled.")

    def test_routes_local_clock_questions_with_concise_default_answers(self):
        fixed_local = datetime(2026, 12, 15, 12, 30, 45, tzinfo=timezone(timedelta(hours=5, minutes=30)))
        with patch("vice.local_intents.datetime") as clock:
            clock.now.return_value = fixed_local
            for question in (
                "What time is it?",
                "What's the time?",
                "Tell me the time",
                "Abhi kitne baje hain?",
                "Time kya hua hai?",
                "Abhi time batao",
            ):
                with self.subTest(question=question):
                    self.assertEqual(resolve_local_query(question), "It's 12:30 PM.")
            for question in (
                "What is today's date?",
                "Aaj ka date kya hai?",
                "Aaj ki tareekh kya hai?",
                "Aaj ki date batao",
            ):
                with self.subTest(question=question):
                    self.assertEqual(resolve_local_query(question), "Today is Tuesday, 15 December 2026.")
            for question in ("What day is it?", "Aaj kaun sa din hai?"):
                with self.subTest(question=question):
                    self.assertEqual(resolve_local_query(question), "It's Tuesday.")
            self.assertEqual(
                resolve_local_query("What time and date is it?"),
                "It's Tuesday, 15 December 2026, 12:30 PM.",
            )

    def test_clock_answer_uses_aware_local_datetime_and_offset_when_requested(self):
        fixed_local = datetime(2026, 12, 15, 12, 30, 45, tzinfo=timezone(timedelta(hours=5, minutes=30)))
        with patch("vice.local_intents.datetime") as clock:
            clock.now.return_value = fixed_local
            result = resolve_local_query("What time is it? Include seconds and UTC offset.")
        self.assertIn("Tuesday, 15 December 2026 at 12:30:45 PM", result)
        self.assertIn("UTC offset +0530", result)

    def test_does_not_route_unrelated_time_questions(self):
        self.assertIsNone(resolve_local_query("Explain time complexity"))
        self.assertIsNone(resolve_local_query("What is time dilation?"))
        self.assertIsNone(resolve_local_query("Explain how time zones work"))
        self.assertIsNone(resolve_local_query("What is time complexity?"))

    def test_live_weather_requests_are_honest_when_no_source_is_connected(self):
        for question in (
            "What's the weather like today?",
            "Weather in Pune",
            "Will it rain tomorrow?",
            "What is the temperature outside?",
            "How is the weather today?",
        ):
            with self.subTest(question=question):
                result = resolve_unavailable_live_fact(question)
                self.assertIn("does not currently have a connected", result)
                self.assertIn("I won't guess", result)

    def test_educational_weather_questions_remain_normal_chat(self):
        for question in (
            "Explain how weather works",
            "What is the meaning of weather?",
            "What is weather?",
            "Define weather",
            "How is rain formed?",
            "Explain climate change",
        ):
            with self.subTest(question=question):
                self.assertIsNone(resolve_unavailable_live_fact(question))

    def test_routes_clear_system_status_question(self):
        with patch("vice.local_intents.system_report", return_value="SYSTEM") as report:
            self.assertEqual(resolve_local_query("Show my PC specs"), "SYSTEM")
            report.assert_called_once()

    def test_routes_storage_question(self):
        with patch("vice.local_intents.storage_report", return_value="STORAGE"):
            self.assertEqual(resolve_local_query("How much storage space is free?"), "STORAGE")

    def test_routes_battery_question(self):
        with patch("vice.local_intents.battery_report", return_value="BATTERY"):
            self.assertEqual(resolve_local_query("Check my battery status"), "BATTERY")


    def test_routes_natural_battery_percentage_questions(self):
        with patch("vice.local_intents.battery_report", return_value="BATTERY") as report:
            for question in (
                "What's my battery percentage?",
                "What is my battery level?",
                "Tell me my battery percentage",
                "Battery percentage please",
            ):
                with self.subTest(question=question):
                    self.assertEqual(resolve_local_query(question), "BATTERY")
            self.assertEqual(report.call_count, 4)

    def test_routes_process_question(self):
        with patch("vice.local_intents.process_report", return_value="PROCESSES"):
            self.assertEqual(resolve_local_query("What is using the most memory?"), "PROCESSES")

    def test_status_questions_with_what_is_or_what_are_are_not_blocked_as_educational(self):
        cases = (
            ("What is my GPU usage?", "vice.local_intents.gpu_report", "GPU"),
            ("What is my storage status?", "vice.local_intents.storage_report", "STORAGE"),
            ("What is my network status?", "vice.local_intents.network_report", "NETWORK"),
            ("What are the running processes?", "vice.local_intents.process_report", "PROCESSES"),
        )
        for question, target, expected in cases:
            with self.subTest(question=question):
                with patch(target, return_value=expected):
                    self.assertEqual(resolve_local_query(question), expected)

    def test_routes_installed_apps_request(self):
        with patch("vice.local_intents.discover_applications", return_value={"notepad": ["notepad.exe"], "calculator": ["calc.exe"]}):
            result = resolve_local_query("List installed apps")
        self.assertIn("- notepad", result)
        self.assertIn("- calculator", result)
        self.assertIn("launch requires approval", result)

    def test_routes_running_apps_to_open_window_inventory(self):
        with patch("vice.local_intents.list_windows", return_value="OPEN WINDOWS") as windows:
            with patch("vice.local_intents.discover_applications") as installed:
                for question in (
                    "List running apps",
                    "Show currently open applications",
                    "What apps are running?",
                    "Which programs are open?",
                ):
                    with self.subTest(question=question):
                        self.assertEqual(resolve_local_query(question), "OPEN WINDOWS")
                self.assertEqual(windows.call_count, 4)
                installed.assert_not_called()

    def test_installed_apps_request_still_uses_application_inventory(self):
        with patch("vice.local_intents.discover_applications", return_value={"notepad": ["notepad.exe"]}):
            with patch("vice.local_intents.list_windows") as windows:
                result = resolve_local_query("List installed apps")
        self.assertIn("- notepad", result)
        self.assertIn("launch requires approval", result)
        windows.assert_not_called()

    def test_routes_diagnostics_request(self):
        with patch("vice.local_intents.run_diagnostics", return_value=[{"status": "OK", "check": "Test", "detail": "Passed"}]):
            with patch("vice.local_intents.format_diagnostics", return_value="DIAGNOSTICS"):
                self.assertEqual(resolve_local_query("Run diagnostics"), "DIAGNOSTICS")

    def test_does_not_route_educational_questions(self):
        self.assertIsNone(resolve_local_query("How do I check battery health?"))
        self.assertIsNone(resolve_local_query("What is RAM?"))
        self.assertIsNone(resolve_local_query("Explain network adapters"))
        self.assertIsNone(resolve_local_query("What are application diagnostics?"))

    def test_ambiguous_request_falls_through(self):
        self.assertIsNone(resolve_local_query("I am worried about my computer"))
        self.assertIsNone(resolve_local_query(""))
        self.assertIsNone(resolve_local_query("x" * 501))


    def test_windows_settings_is_not_misrouted_as_window_inventory(self):
        with patch("vice.local_intents.list_windows", return_value="WINDOWS") as report:
            self.assertIsNone(resolve_local_query("open Windows Settings"))
            report.assert_not_called()

    def test_explicit_open_window_inventory_phrases_still_route(self):
        with patch("vice.local_intents.list_windows", return_value="WINDOWS") as report:
            self.assertEqual(resolve_local_query("show open windows"), "WINDOWS")
            report.assert_called_once()


    def test_routes_gpu_and_vram_status_requests(self):
        with patch("vice.local_intents.gpu_report", return_value="GPU REPORT") as report:
            for question in (
                "Show GPU usage",
                "How much VRAM is used?",
                "Check my graphics card status",
                "GPU report",
            ):
                with self.subTest(question=question):
                    self.assertEqual(resolve_local_query(question), "GPU REPORT")
            self.assertEqual(report.call_count, 4)

    def test_educational_gpu_questions_remain_normal_chat(self):
        for question in (
            "What is a GPU?",
            "Explain how VRAM works",
            "How do graphics processors render images?",
        ):
            with self.subTest(question=question):
                self.assertIsNone(resolve_local_query(question))


if __name__ == "__main__":
    unittest.main()
