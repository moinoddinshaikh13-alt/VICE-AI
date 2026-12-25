import unittest
from unittest.mock import patch

from vice.command_router import parse_slash_command
from vice.supplied_ui.vice_backend import WindowsActionBroker


_action_state_test_patch = patch(
    "vice.supplied_ui.vice_backend.database.get_conversation_action_state",
    return_value=None,
)


def setUpModule():
    _action_state_test_patch.start()


def tearDownModule():
    _action_state_test_patch.stop()

from vice.command_router import parse_slash_command
from vice.supplied_ui.vice_backend import WindowsActionBroker


class SlashCommandRouterTests(unittest.TestCase):
    def test_help_lists_only_commands_available_in_supplied_interface(self):
        result = parse_slash_command("/help")
        self.assertEqual(result["kind"], "reply")
        self.assertIn("/reminders", result["reply"])
        self.assertIn("Workspace route", result["reply"])
        self.assertNotIn("Legacy commands not listed here are not migrated", result["reply"])
        self.assertNotIn("/gfg", result["reply"])

    def test_slash_commands_rewrite_to_shared_natural_language_router(self):
        cases = {
            "/apps": "list installed applications",
            "/backups": "list VICE backups",
            "/startup": "show Windows startup status",
            "/windows": "list open windows",
            "/window": "list open windows",
            "/wifi": "show network status",
            "/processes": "show running processes",
            "/gpu": "show GPU usage and VRAM status",
            "/time": "what time is it",
            "/reminders": "what are my reminders",
            "/cancelreminder 2": "cancel reminder 2",
            "/volume 50": "set volume to 50",
            "/brightness 70": "set brightness to 70",
            "/readweb https://example.com": "read public webpage https://example.com",
            "/web python tutorials": "open https://www.google.com/search?q=python+tutorials",
            "/plan open Notepad then Calculator": "open Notepad then Calculator",
            "/copy C:/safe/a.txt | C:/safe/b.txt": "copy C:/safe/a.txt to C:/safe/b.txt",
            "/move C:/safe/a.txt | C:/safe/b.txt": "move C:/safe/a.txt to C:/safe/b.txt",
        }
        for command, expected in cases.items():
            with self.subTest(command=command):
                self.assertEqual(parse_slash_command(command)["request"], expected)

    def test_removed_gfg_command_remains_unknown(self):
        result = parse_slash_command("/gfg")
        self.assertEqual(result["kind"], "unknown")

    def test_read_only_system_aliases_reject_unexpected_arguments(self):
        for command in ("/processes extra", "/gpu extra", "/time extra"):
            with self.subTest(command=command):
                self.assertEqual(parse_slash_command(command)["kind"], "invalid")

    def test_memory_commands_route_through_explicit_memory_intents(self):
        cases = {
            "/remember preference | I prefer dark mode": "remember I prefer dark mode as preference",
            "/memories": "show my saved memories",
            "/recall VICE UI": "what do you remember about VICE UI",
            "/forget 12": "forget memory 12",
            "/edit-memory 12 | Use concise responses | preference": "update memory #12 to Use concise responses as preference",
        }
        for command, expected in cases.items():
            with self.subTest(command=command):
                self.assertEqual(parse_slash_command(command)["request"], expected)

    def test_memory_commands_validate_categories_and_ids(self):
        for command in ("/remember unknown | value", "/forget all", "/edit-memory x | value", "/edit-memory 2 | value | invalid"):
            with self.subTest(command=command):
                result = parse_slash_command(command)
                self.assertIn(result["kind"], {"invalid", "reply"})

    def test_approved_desktop_command_aliases_use_shared_action_router(self):
        cases = {
            "/folder C:/safe/Reports": "create folder C:/safe/Reports",
            "/rename C:/safe/old.txt | new.txt": "rename C:/safe/old.txt to new.txt",
            "/recycle C:/safe/old.txt": "recycle C:/safe/old.txt",
            "/type hello world": "type hello world",
            "/hotkey ctrl+c": "press ctrl+c",
            "/cancelrepeat 4": "cancel recurring reminder 4",
            "/repeatreminders": "what are my reminders",
        }
        for command, expected in cases.items():
            with self.subTest(command=command):
                self.assertEqual(parse_slash_command(command)["request"], expected)

    def test_desktop_command_aliases_reject_malformed_arguments(self):
        for command in ("/folder", "/rename C:/safe/a.txt", "/recycle", "/type", "/hotkey", "/cancelrepeat x"):
            with self.subTest(command=command):
                self.assertEqual(parse_slash_command(command)["kind"], "invalid")

    def test_summary_commands_have_explicit_modes(self):
        self.assertEqual(parse_slash_command("/summary")["mode"], "status")
        self.assertEqual(parse_slash_command("/summary on")["mode"], "on")
        self.assertEqual(parse_slash_command("/summary off")["mode"], "off")
        self.assertEqual(parse_slash_command("/summary edit revised notes")["text"], "revised notes")
        self.assertEqual(parse_slash_command("/summary unknown")["kind"], "invalid")

    def test_recurring_reminder_commands_validate_and_route(self):
        create = parse_slash_command("/repeatremind 60 | 2026-12-16T10:00:00+05:30 | study")
        self.assertEqual(create["kind"], "recurring")
        self.assertEqual(create["action"], "create")
        self.assertEqual(create["interval_minutes"], 60)
        self.assertEqual(create["text"], "study")
        self.assertEqual(parse_slash_command("/pauserepeat 7")["action"], "pause")
        self.assertEqual(parse_slash_command("/resumerepeat 7")["action"], "resume")
        edited = parse_slash_command("/editrepeat 7 | 60 | 2026-12-16T10:00:00+05:30 | study")
        self.assertEqual(edited["kind"], "recurring")
        self.assertEqual(edited["action"], "edit")
        self.assertEqual(edited["reminder_id"], 7)
        self.assertEqual(edited["interval_minutes"], 60)
        self.assertEqual(edited["text"], "study")
        for command in ("/repeatremind x | due | study", "/pauserepeat x", "/resumerepeat", "/summary edit"):
            with self.subTest(command=command):
                self.assertEqual(parse_slash_command(command)["kind"], "invalid")

    def test_workflow_and_task_commands_are_parsed(self):
        self.assertEqual(parse_slash_command("/tasks")["action"], "list_runs")
        self.assertEqual(parse_slash_command("/task 12")["run_id"], 12)
        self.assertEqual(parse_slash_command("/recover 12")["action"], "recover_run")
        self.assertEqual(parse_slash_command("/workflow")["action"], "list_definitions")
        self.assertEqual(parse_slash_command("/workflow show 7")["definition_id"], 7)
        create = parse_slash_command('/workflow create Daily | Study | [{"operation":"open_app","target":"notepad"}]')
        self.assertEqual(create["action"], "create_definition")
        schedule = parse_slash_command("/workflow schedule 7 | interval | 60 | 2026-12-16T10:00:00+05:30")
        self.assertEqual(schedule["interval_minutes"], 60)
        self.assertEqual(parse_slash_command("/workflow enable 7")["action"], "enable_definition")
        self.assertEqual(parse_slash_command("/workflow pause 7")["action"], "pause_definition")
        self.assertEqual(parse_slash_command("/workflow run 7")["action"], "run_definition")
        self.assertEqual(parse_slash_command("/workflow delete 7")["kind"], "reply")
        self.assertEqual(parse_slash_command("/workflow background on")["kind"], "reply")
        for command in ("/task", "/recover nope", "/workflow show nope", "/workflow schedule 7 | interval | 0 | due"):
            with self.subTest(command=command):
                self.assertEqual(parse_slash_command(command)["kind"], "invalid")

    def test_tile_command_routes_to_explicit_system_workspace_guidance(self):
        result = parse_slash_command("/tile left")
        self.assertEqual(result["kind"], "workspace")
        self.assertEqual(result["page"], "System")
        self.assertIn("No window was changed", result["message"])

    def test_permissions_command_reports_shared_policy_without_side_effects(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = type("Policy", (), {"emergency_stopped": False})()
        reply, note = broker.process_request("/permissions", None, [], conversation_id="42")
        self.assertIn("Emergency Stop overrides all action permissions", reply)
        self.assertIn("copy_file", reply)
        self.assertEqual(note, "Permission policy")

    def test_self_interface_inventory_command_is_read_only(self):
        self.assertEqual(parse_slash_command("/self")["kind"], "self_interface_inventory")
        self.assertEqual(parse_slash_command("/self extra")["kind"], "invalid")

    def test_notifications_history_command_uses_shared_history_without_calling_model(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = type("Policy", (), {"emergency_stopped": False})()
        with patch("vice.capabilities.build_runtime_capability_context", return_value="RUNTIME FACTS"), patch(
            "vice.capabilities.resolve_capability_query", return_value=None
        ), patch("vice.notifications.get_notification_history", return_value=[{"title": "Warning"}]) as history, patch(
            "vice.notifications.format_notification_history", return_value="Your latest VICE notifications:\n1. Warning"
        ) as formatter:
            reply, note = broker.process_request("/notifications", None, [], conversation_id="42")
        self.assertIn("Your latest VICE notifications", reply)
        self.assertEqual(note, "Notification history")
        history.assert_called_once_with(limit=10, severity=None)
        formatter.assert_called_once_with([{"title": "Warning"}])

    def test_natural_notification_history_query_is_routed_before_capability_fallback(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = type("Policy", (), {"emergency_stopped": False})()
        with patch("vice.capabilities.build_runtime_capability_context", return_value="RUNTIME FACTS"), patch(
            "vice.capabilities.resolve_capability_query", return_value=None
        ), patch("vice.notifications.get_notification_history", return_value=[]) as history, patch(
            "vice.notifications.format_notification_history", return_value="There are no saved notifications matching that request."
        ):
            reply, note = broker.process_request("show my latest warning notifications", None, [], conversation_id="42")
        self.assertIn("no saved notifications", reply)
        self.assertEqual(note, "Notification history")
        history.assert_called_once_with(limit=1, severity="warning")

    def test_toast_status_command_reads_setting_without_changing_it(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = type("Policy", (), {"emergency_stopped": False})()
        with patch("vice.supplied_ui.vice_backend.load_config", return_value={"windows_notifications_enabled": False}) as load:
            reply, note = broker.process_request("/toast-status", None, [], conversation_id="42")
        self.assertIn("notifications are disabled", reply)
        self.assertEqual(note, "Notification settings")
        load.assert_called_once_with()

    def test_notification_slash_commands_separate_history_from_toast_settings(self):
        self.assertEqual(parse_slash_command("/notifications")["kind"], "notifications_history")
        self.assertEqual(parse_slash_command("/notifications errors")["severity"], "error")
        self.assertEqual(parse_slash_command("/notifications warnings")["severity"], "warning")
        self.assertEqual(parse_slash_command("/toast-status")["kind"], "notifications_setting")
        self.assertEqual(parse_slash_command("/toast-status extra")["kind"], "invalid")
        self.assertEqual(parse_slash_command("/notifications unknown")["kind"], "invalid")

    def test_privacy_command_reports_storage_counts_without_paths(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = type("Policy", (), {"emergency_stopped": False})()
        with patch("vice.privacy_storage.storage_inventory", return_value={
            "configuration": {"exists": True, "files": 1, "directories": 0, "bytes": 100, "path": "C:/private/config.json"},
        }) as inventory:
            reply, note = broker.process_request("/privacy", None, [], conversation_id="42")
        self.assertIn("configuration: present; 1 file(s)", reply)
        self.assertNotIn("C:/private", reply)
        self.assertEqual(note, "Local privacy inventory")
        inventory.assert_called_once_with()

    def test_all_remaining_legacy_commands_are_recognized_and_safely_routed(self):
        from vice.command_router import _WORKSPACE_COMMANDS
        self.assertEqual(len(_WORKSPACE_COMMANDS), 30)
        for name in _WORKSPACE_COMMANDS:
            with self.subTest(command=name):
                parsed = parse_slash_command("/" + ("delete-data" if name == "deletedata" else name))
                self.assertEqual(parsed["kind"], "workspace")
                self.assertTrue(parsed["page"])
                self.assertTrue(parsed["message"])

    def test_backup_commands_route_to_encrypted_first_data_protection(self):
        for command in ("/backup", "/securebackup", "/securebackups", "/restoresafebackup", "/restorebackup"):
            with self.subTest(command=command):
                result = parse_slash_command(command)
                self.assertEqual(result["kind"], "workspace")
                self.assertEqual(result["page"], "Tools > Data Protection")
                self.assertIn("Tools > Data Protection", result["message"])

    def test_backup_inspection_commands_accept_filenames_only(self):
        self.assertEqual(parse_slash_command("/inspectbackup backup.zip")["kind"], "backup_inspect")
        self.assertEqual(parse_slash_command("/inspectsecurebackup backup.vicebackup")["kind"], "backup_inspect")
        self.assertEqual(parse_slash_command("/inspectbackup .." + chr(92) + "secret.zip")["kind"], "invalid")
        self.assertEqual(parse_slash_command("/inspectbackup backup.txt")["kind"], "invalid")

    def test_backup_inspection_commands_use_only_listed_local_backup_files(self):
        from pathlib import Path
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = type("Policy", (), {"emergency_stopped": False})()
        with patch("vice.backup.list_backups", return_value=[Path("backup.zip")]), patch(
            "vice.backup.inspect_backup",
            return_value={"created_at": "2026-12-15", "files": ["backup.json", "vice.db"], "security_note": "local"},
        ) as inspect:
            reply, note = broker.process_request("/inspectbackup backup.zip", None, [], conversation_id="42")
        self.assertIn("VICE backup: backup.zip", reply)
        self.assertEqual(note, "Backup metadata")
        inspect.assert_called_once()
        with patch("vice.encrypted_backup.list_encrypted_backups", return_value=[Path("secure.vicebackup")]), patch(
            "vice.encrypted_backup.inspect_encrypted_backup",
            return_value={"size_bytes": 1024, "encrypted": True, "kdf": "scrypt"},
        ) as inspect_secure:
            reply, note = broker.process_request("/inspectsecurebackup secure.vicebackup", None, [], conversation_id="42")
        self.assertIn("Encrypted VICE backup: secure.vicebackup", reply)
        self.assertEqual(note, "Encrypted backup metadata")
        inspect_secure.assert_called_once()

    def test_security_and_audit_commands_return_local_report_even_when_stopped(self):
        self.assertEqual(parse_slash_command("/security")["kind"], "security")
        self.assertEqual(parse_slash_command("/audit")["kind"], "security")
        self.assertEqual(parse_slash_command("/security extra")["kind"], "invalid")
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = type("Policy", (), {"emergency_stopped": True})()
        with patch("vice.security_report.build_security_report", return_value="LOCAL SECURITY REPORT") as report:
            reply, note = broker.process_request("/security", None, [], conversation_id="42")
        self.assertEqual(reply, "LOCAL SECURITY REPORT")
        self.assertEqual(note, "Local security status")
        report.assert_called_once_with(emergency_stopped=True, wake_enabled=None)

    def test_backend_handles_help_without_calling_ollama(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = type("Policy", (), {"emergency_stopped": False})()
        ollama = type("Ollama", (), {"chat": lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("model called"))})()
        reply, note = broker.process_request("/help", ollama, [], conversation_id="42")
        self.assertIn("Commands available", reply)
        self.assertEqual(note, "Command help")


if __name__ == "__main__":
    unittest.main()
