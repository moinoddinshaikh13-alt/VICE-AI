import unittest
from pathlib import Path
from unittest.mock import patch

import vice.apps as apps
from vice.apps import (launch_application, launch_result_is_process_verified,
                       launch_result_is_shell_handoff, verify_process_launch)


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

        with patch("vice.apps.time.monotonic", side_effect=[0.0, 0.05, 0.1, 0.15, 0.2]), patch(
            "vice.apps.time.sleep"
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

        with patch("vice.apps.time.monotonic", side_effect=[0.0, 0.05]), patch(
            "vice.apps.time.sleep"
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


class ExplorerLaunchTests(unittest.TestCase):
    def test_absolute_explorer_executable_uses_shell_execute_without_false_failure(self):
        executable = r"C:\Windows\explorer.exe"
        with patch("vice.apps.sys.platform", "win32"), patch(
            "vice.apps.os.startfile", create=True
        ) as startfile, patch("vice.apps.subprocess.Popen") as popen:
            result = launch_application([executable])

        self.assertIsNone(result)
        startfile.assert_called_once_with(executable)
        popen.assert_not_called()
        self.assertIsNone(verify_process_launch(result))

    def test_explorer_folder_target_still_uses_shell_execute(self):
        executable = r"C:\Windows\explorer.exe"
        folder = r"C:\Users\Test\Downloads"
        with patch("vice.apps.sys.platform", "win32"), patch(
            "vice.apps.os.startfile", create=True
        ) as startfile, patch("vice.apps.subprocess.Popen") as popen:
            result = launch_application([executable, folder])

        self.assertIsNone(result)
        startfile.assert_called_once_with(folder)
        popen.assert_not_called()


class MaximizedWindowsLaunchTests(unittest.TestCase):
    def test_spawned_windows_gui_app_requests_maximized_startup(self):
        startup = type("StartupInfo", (), {"dwFlags": 0, "wShowWindow": 0})()
        with patch("vice.apps.sys.platform", "win32"), patch(
            "vice.apps.subprocess.STARTUPINFO", return_value=startup, create=True
        ), patch("vice.apps.subprocess.STARTF_USESHOWWINDOW", 1, create=True), patch(
            "vice.apps.subprocess.Popen", return_value="process"
        ) as popen:
            result = launch_application([r"C:\\Program Files\\Example\\app.exe"])
        self.assertEqual(result, "process")
        self.assertEqual(startup.dwFlags, 1)
        self.assertEqual(startup.wShowWindow, 3)
        popen.assert_called_once_with(
            [r"C:\\Program Files\\Example\\app.exe"],
            shell=False,
            startupinfo=startup,
        )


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


if __name__ == "__main__":
    unittest.main()
