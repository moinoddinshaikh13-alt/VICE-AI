import json
import subprocess
import unittest
from contextlib import ExitStack, contextmanager
from unittest.mock import patch, Mock

from vice import ui_automation


class WindowsUIAutomationAdapterTests(unittest.TestCase):
    def _approved_identity(self):
        return {"title": "Calculator", "hwnd": 100, "pid": 200}

    def _run(self, payload, *, returncode=0):
        completed = Mock(
            stdout=json.dumps(payload),
            stderr="",
            returncode=returncode,
        )
        return patch("vice.ui_automation.subprocess.run", return_value=completed)

    @contextmanager
    def _patch_windows(self):
        with ExitStack() as stack:
            stack.enter_context(patch("vice.ui_automation.sys.platform", "win32"))
            stack.enter_context(patch("vice.ui_automation.shutil.which", return_value="powershell.exe"))
            stack.enter_context(patch(
                "vice.windows_control.active_window_identity",
                return_value=self._approved_identity(),
            ))
            yield

    def test_inspection_requires_explicit_approval(self):
        with self.assertRaisesRegex(PermissionError, "explicit approval"):
            ui_automation.inspect_foreground_controls(100, 200)

    def test_non_windows_platform_fails_closed(self):
        with patch("vice.ui_automation.sys.platform", "linux"):
            with self.assertRaisesRegex(ui_automation.UIAutomationUnavailable, "only on Windows"):
                ui_automation.inspect_foreground_controls(100, 200, approved=True)

    def test_invalid_window_identity_is_rejected(self):
        with patch("vice.ui_automation.sys.platform", "win32"):
            for hwnd, pid in ((0, 200), (100, 0), ("bad", 200)):
                with self.subTest(hwnd=hwnd, pid=pid):
                    with self.assertRaises(ValueError):
                        ui_automation.inspect_foreground_controls(hwnd, pid, approved=True)

    def test_stale_or_non_foreground_window_is_rejected(self):
        with self._patch_windows(), patch(
            "vice.windows_control.active_window_identity",
            return_value={"title": "Other window", "hwnd": 101, "pid": 201},
        ):
            with self.assertRaisesRegex(PermissionError, "no longer the foreground"):
                ui_automation.inspect_foreground_controls(100, 200, approved=True)

    def test_foreground_change_during_inspection_is_rejected(self):
        with self._patch_windows(), self._run([]), patch(
            "vice.windows_control.active_window_identity",
            side_effect=[
                self._approved_identity(),
                {"title": "Other window", "hwnd": 101, "pid": 201},
            ],
        ):
            with self.assertRaisesRegex(PermissionError, "changed during"):
                ui_automation.inspect_foreground_controls(100, 200, approved=True)

    def test_password_control_name_is_not_exposed(self):
        payload = [{
            "name": "potentially sensitive value",
            "automation_id": "PasswordBox",
            "control_type": "ControlType.Edit",
            "enabled": True,
            "offscreen": False,
            "password": True,
            "depth": 1,
        }]
        with self._patch_windows(), self._run(payload):
            result = ui_automation.inspect_foreground_controls(100, 200, approved=True)
        self.assertEqual(result["elements"][0]["name"], "")

    def test_missing_powershell_fails_without_running_process(self):
        with self._patch_windows(), patch("vice.ui_automation.shutil.which", return_value=None):
            with patch("vice.ui_automation.subprocess.run") as run:
                with self.assertRaises(ui_automation.UIAutomationUnavailable):
                    ui_automation.inspect_foreground_controls(100, 200, approved=True)
                run.assert_not_called()

    def test_returns_bounded_metadata_without_control_values(self):
        payload = [
            {
                "name": "Search",
                "automation_id": "SearchBox",
                "control_type": "ControlType.Edit",
                "enabled": True,
                "offscreen": False,
                "password": False,
                "depth": 1,
            },
            {
                "name": "Password",
                "automation_id": "PasswordBox",
                "control_type": "ControlType.Edit",
                "enabled": True,
                "offscreen": False,
                "password": True,
                "depth": 2,
            },
        ]
        with self._patch_windows(), self._run(payload):
            result = ui_automation.inspect_foreground_controls(100, 200, approved=True)
        self.assertEqual(result["window"]["hwnd"], 100)
        self.assertEqual(result["window"]["pid"], 200)
        self.assertEqual(result["count"], 2)
        self.assertTrue(result["read_only"])
        self.assertTrue(result["elements"][1]["password"])
        self.assertNotIn("value", result["elements"][0])
        self.assertNotIn("text", result["elements"][0])

    def test_oversized_control_tree_is_rejected(self):
        payload = [{"name": "x" * 200, "depth": 0}] * (ui_automation._MAX_ELEMENTS + 1)
        with self._patch_windows(), self._run(payload):
            with self.assertRaisesRegex(ui_automation.UIAutomationUnavailable, "invalid control tree"):
                ui_automation.inspect_foreground_controls(100, 200, approved=True)

    def test_invalid_json_is_rejected(self):
        completed = Mock(stdout="not-json", stderr="", returncode=0)
        with self._patch_windows(), patch(
            "vice.ui_automation.subprocess.run", return_value=completed
        ):
            with self.assertRaisesRegex(ui_automation.UIAutomationUnavailable, "invalid control metadata"):
                ui_automation.inspect_foreground_controls(100, 200, approved=True)

    def test_timeout_is_reported_as_unavailable(self):
        with self._patch_windows(), patch(
            "vice.ui_automation.subprocess.run",
            side_effect=subprocess.TimeoutExpired("powershell.exe", 8),
        ):
            with self.assertRaisesRegex(ui_automation.UIAutomationUnavailable, "timed out"):
                ui_automation.inspect_foreground_controls(100, 200, approved=True)

    def test_control_action_requires_approval_and_exact_selector(self):
        with self.assertRaisesRegex(PermissionError, "explicit approval"):
            ui_automation.act_on_foreground_control(
                100, 200, {"control_type": "ControlType.Button", "name": "Save"}, "invoke"
            )
        with self._patch_windows():
            with self.assertRaisesRegex(ValueError, "Automation ID or exact control name"):
                ui_automation.act_on_foreground_control(
                    100, 200, {"control_type": "ControlType.Button"}, "invoke", approved=True
                )

    def test_control_action_rejects_sensitive_text_fields(self):
        with self._patch_windows():
            with self.assertRaisesRegex(PermissionError, "credentials or personal data"):
                ui_automation.act_on_foreground_control(
                    100, 200,
                    {"control_type": "ControlType.Edit", "automation_id": "SearchBox", "name": "Search"},
                    "set_value", "moin@example.com", approved=True,
                )
            with self.assertRaisesRegex(PermissionError, "sensitive field"):
                ui_automation.act_on_foreground_control(
                    100, 200,
                    {"control_type": "ControlType.Edit", "automation_id": "PasswordBox", "name": "Password"},
                    "set_value", "not-a-real-secret", approved=True,
                )

    def test_control_action_uses_static_script_and_exact_selector(self):
        completed = Mock(
            stdout=json.dumps({"status": "completed_verified", "message": "Control state verified."}),
            stderr="", returncode=0,
        )
        cancellation = Mock()
        cancellation.is_set.return_value = False
        with self._patch_windows(), patch(
            "vice.ui_automation._run_powershell_action", return_value=completed
        ) as run:
            actual = ui_automation.act_on_foreground_control(
                100, 200,
                {"control_type": "ControlType.CheckBox", "automation_id": "SyncToggle", "name": "Sync"},
                "toggle", approved=True, cancel_event=cancellation,
            )
        self.assertEqual(actual["status"], "completed_verified")
        self.assertEqual(run.call_args.args[0], "powershell.exe")
        payload = json.loads(run.call_args.args[1])
        self.assertEqual(payload["hwnd"], 100)
        self.assertEqual(payload["pid"], 200)
        self.assertEqual(payload["selector"]["automation_id"], "SyncToggle")
        self.assertEqual(payload["action"], "toggle")
        self.assertEqual(payload["value"], "")
        self.assertEqual(payload["expected_text"], "")
        cancellation.mark_side_effect_started.assert_called_once()
        self.assertIn("TreeWalker", ui_automation._UIA_ACTION_SCRIPT)
        self.assertIn("control_search_limit", ui_automation._UIA_ACTION_SCRIPT)
        self.assertIn("$visited -ge 500", ui_automation._UIA_ACTION_SCRIPT)
        self.assertIn("foreground_changed", ui_automation._UIA_ACTION_SCRIPT)

    def test_invoke_expected_postcondition_is_bound_to_provider_payload(self):
        completed = Mock(
            stdout=json.dumps({"status": "completed_verified", "message": "Expected text appeared."}),
            stderr="", returncode=0,
        )
        with self._patch_windows(), patch(
            "vice.ui_automation._run_powershell_action", return_value=completed
        ) as run:
            actual = ui_automation.act_on_foreground_control(
                100, 200, {"control_type": "ControlType.Button", "name": "Save"},
                "invoke", expected_text="Saved", approved=True,
            )
        self.assertEqual(actual["status"], "completed_verified")
        payload = json.loads(run.call_args.args[1])
        self.assertEqual(payload["expected_text"], "Saved")
        self.assertIn("Get-VisibleTextCount", ui_automation._UIA_ACTION_SCRIPT)
        self.assertIn("$expectedTextBefore", ui_automation._UIA_ACTION_SCRIPT)
        self.assertIn("$expectedTextAfter", ui_automation._UIA_ACTION_SCRIPT)

    def test_expected_postcondition_is_only_allowed_for_distinct_invoke_text(self):
        with self._patch_windows():
            with self.assertRaisesRegex(ValueError, "only for invoke"):
                ui_automation.act_on_foreground_control(
                    100, 200, {"control_type": "ControlType.CheckBox", "name": "Sync"},
                    "toggle", expected_text="Enabled", approved=True,
                )
            with self.assertRaisesRegex(ValueError, "differ from the invoked control name"):
                ui_automation.act_on_foreground_control(
                    100, 200, {"control_type": "ControlType.Button", "name": "Save"},
                    "invoke", expected_text="Save", approved=True,
                )

    def test_control_action_invocation_is_not_claimed_verified(self):
        completed = Mock(
            stdout=json.dumps({"status": "accepted_unverified", "message": "Invocation accepted; state unverified."}),
            stderr="", returncode=0,
        )
        with self._patch_windows(), patch(
            "vice.ui_automation._run_powershell_action", return_value=completed
        ):
            actual = ui_automation.act_on_foreground_control(
                100, 200, {"control_type": "ControlType.Button", "name": "Submit"},
                "invoke", approved=True,
            )
        self.assertEqual(actual["status"], "accepted_unverified")

    def test_control_action_cancellation_prevents_provider_start(self):
        cancelled = Mock()
        cancelled.is_set.return_value = True
        with self._patch_windows(), patch("vice.ui_automation.subprocess.run") as run:
            with self.assertRaisesRegex(InterruptedError, "cancelled before"):
                ui_automation.act_on_foreground_control(
                    100, 200, {"control_type": "ControlType.Button", "name": "Save"},
                    "invoke", approved=True, cancel_event=cancelled,
                )
            run.assert_not_called()

    def test_control_action_rejects_malformed_provider_result(self):
        completed = Mock(stdout="not-json", stderr="", returncode=0)
        with self._patch_windows(), patch("vice.ui_automation._run_powershell_action", return_value=completed):
            with self.assertRaisesRegex(ui_automation.UIAutomationUnavailable, "invalid action metadata"):
                ui_automation.act_on_foreground_control(
                    100, 200, {"control_type": "ControlType.Button", "name": "Save"},
                    "invoke", approved=True,
                )


    def test_cancellable_provider_terminates_on_emergency_stop(self):
        cancellation = Mock()
        cancellation.is_set.return_value = True
        process = Mock()
        process.poll.return_value = None
        process.communicate.side_effect = [
            subprocess.TimeoutExpired("powershell.exe", 0.1),
            ("", ""),
        ]
        with patch("vice.ui_automation.subprocess.Popen", return_value=process) as popen:
            with self.assertRaisesRegex(InterruptedError, "Emergency Stop terminated") as raised:
                ui_automation._run_powershell_action("powershell.exe", '{"action":"invoke"}', cancellation)
        self.assertTrue(getattr(raised.exception, "may_have_side_effect", False))
        process.terminate.assert_called_once()
        process.communicate.assert_any_call(input='{"action":"invoke"}', timeout=0.1)
        popen.assert_called_once()
        self.assertEqual(popen.call_args.args[0][-1], ui_automation._UIA_ACTION_SCRIPT)

    def test_cancellable_provider_terminates_after_bounded_timeout(self):
        process = Mock()
        process.poll.return_value = None
        process.communicate.side_effect = [
            subprocess.TimeoutExpired("powershell.exe", 0.1),
            subprocess.TimeoutExpired("powershell.exe", 1.0),
            ("", ""),
        ]
        with patch("vice.ui_automation.subprocess.Popen", return_value=process), patch(
            "vice.ui_automation.time.monotonic", side_effect=[0.0, 100.0]
        ):
            with self.assertRaisesRegex(ui_automation.UIAutomationUnavailable, "must not be replayed") as raised:
                ui_automation._run_powershell_action("powershell.exe", '{"action":"invoke"}')
        self.assertTrue(getattr(raised.exception, "may_have_side_effect", False))
        process.terminate.assert_called_once()
        process.kill.assert_called_once()

    def test_uia_powershell_scripts_parse_on_windows(self):
        import shutil
        import subprocess
        import sys
        if sys.platform != "win32":
            self.skipTest("PowerShell parser validation runs on Windows.")
        executable = shutil.which("powershell.exe") or shutil.which("pwsh.exe")
        if not executable:
            self.skipTest("PowerShell executable is unavailable.")
        parser = (
            "$source=[Console]::In.ReadToEnd(); $tokens=$null; $errors=$null; "
            "[System.Management.Automation.Language.Parser]::ParseInput($source,[ref]$tokens,[ref]$errors) | Out-Null; "
            "if ($errors.Count -gt 0) { $errors | ForEach-Object { Write-Error $_ }; exit 1 }"
        )
        for script in (ui_automation._UIA_SCRIPT, ui_automation._UIA_ACTION_SCRIPT):
            with self.subTest(script=script[:20]):
                result = subprocess.run(
                    [executable, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", parser],
                    input=script, capture_output=True, text=True, timeout=10, check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_powershell_receives_only_validated_handle_and_static_script(self):
        payload = []
        with self._patch_windows(), self._run(payload), patch(
            "vice.ui_automation.subprocess.run"
        ) as run:
            run.return_value = Mock(stdout="[]", stderr="", returncode=0)
            ui_automation.inspect_foreground_controls(100, 200, approved=True)
        args = run.call_args.args[0]
        self.assertEqual(args[-1], ui_automation._UIA_SCRIPT)
        self.assertIn("AutomationElement", args[args.index("-Command") + 1])
        self.assertNotIn("valuepattern", args[args.index("-Command") + 1].casefold())
        self.assertEqual(run.call_args.kwargs["env"]["VICE_UIA_TARGET_HWND"], "100")
        self.assertEqual(run.call_args.kwargs["timeout"], ui_automation._TIMEOUT_SECONDS)


if __name__ == "__main__":
    unittest.main()
