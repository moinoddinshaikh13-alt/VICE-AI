import json
import subprocess
import unittest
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

    def _patch_windows(self):
        return (
            patch("vice.ui_automation.sys.platform", "win32"),
            patch("vice.ui_automation.shutil.which", return_value="powershell.exe"),
            patch("vice.windows_control.active_window_identity", return_value=self._approved_identity()),
        )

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
        windows, powershell, identity = self._patch_windows()
        with windows, powershell, patch(
            "vice.windows_control.active_window_identity",
            return_value={"title": "Other window", "hwnd": 101, "pid": 201},
        ):
            with self.assertRaisesRegex(PermissionError, "no longer the foreground"):
                ui_automation.inspect_foreground_controls(100, 200, approved=True)

    def test_missing_powershell_fails_without_running_process(self):
        windows, powershell, identity = self._patch_windows()
        with windows, patch("vice.ui_automation.shutil.which", return_value=None):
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
        windows, powershell, identity = self._patch_windows()
        with windows, powershell, identity, self._run(payload):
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
        windows, powershell, identity = self._patch_windows()
        with windows, powershell, identity, self._run(payload):
            with self.assertRaisesRegex(ui_automation.UIAutomationUnavailable, "invalid control tree"):
                ui_automation.inspect_foreground_controls(100, 200, approved=True)

    def test_invalid_json_is_rejected(self):
        completed = Mock(stdout="not-json", stderr="", returncode=0)
        windows, powershell, identity = self._patch_windows()
        with windows, powershell, identity, patch(
            "vice.ui_automation.subprocess.run", return_value=completed
        ):
            with self.assertRaisesRegex(ui_automation.UIAutomationUnavailable, "invalid control metadata"):
                ui_automation.inspect_foreground_controls(100, 200, approved=True)

    def test_timeout_is_reported_as_unavailable(self):
        windows, powershell, identity = self._patch_windows()
        with windows, powershell, identity, patch(
            "vice.ui_automation.subprocess.run",
            side_effect=subprocess.TimeoutExpired("powershell.exe", 8),
        ):
            with self.assertRaisesRegex(ui_automation.UIAutomationUnavailable, "timed out"):
                ui_automation.inspect_foreground_controls(100, 200, approved=True)

    def test_powershell_receives_only_validated_handle_and_static_script(self):
        payload = []
        windows, powershell, identity = self._patch_windows()
        with windows, powershell, identity, self._run(payload), patch(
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
