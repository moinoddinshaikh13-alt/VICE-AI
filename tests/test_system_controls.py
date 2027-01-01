import unittest

from vice.system_controls import parse_system_control_command


class NativeWindowPermissionBoundaryTests(unittest.TestCase):
    def test_launch_window_verification_surfaces_enumeration_failure(self):
        from unittest.mock import patch
        from vice.system_controls import wait_for_new_application_window

        with patch(
            "vice.system_controls.list_visible_windows",
            side_effect=OSError("Windows window enumeration unavailable"),
        ):
            with self.assertRaisesRegex(RuntimeError, "could not inspect visible windows"):
                wait_for_new_application_window(set(), "Google Chrome", timeout_seconds=0)

    def test_close_surfaces_win32_access_denied_without_bypassing_uipi(self):
        import ctypes
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        from vice.system_controls import _native_window_action

        user32 = SimpleNamespace(
            EnumWindows=Mock(side_effect=lambda callback, _lparam: callback(123, 0)),
            IsWindowVisible=Mock(return_value=True),
            GetWindowTextLengthW=Mock(return_value=6),
            GetWindowTextW=Mock(side_effect=lambda _hwnd, buffer, _size: setattr(buffer, "value", "Editor")),
            PostMessageW=Mock(return_value=False),
        )
        fake_ctypes = SimpleNamespace(
            WINFUNCTYPE=lambda *_args: (lambda callback: callback),
            create_unicode_buffer=ctypes.create_unicode_buffer,
            get_last_error=lambda: 5,
        )
        fake_wintypes = SimpleNamespace(BOOL=object, HWND=object, LPARAM=object)

        with patch("vice.system_controls.sys.platform", "win32"), patch(
            "vice.system_controls._native_window_api",
            return_value=(fake_ctypes, fake_wintypes, user32),
        ), patch(
            "vice.system_controls._native_window_identity",
            return_value={"pid": 456, "process_path": r"C:\\Apps\\editor.exe", "app_user_model_id": ""},
        ), patch(
            "vice.system_controls._matches_approved_window_identity", return_value=True
        ):
            with self.assertRaisesRegex(PermissionError, "integrity boundary"):
                _native_window_action(
                    "close", "Editor", verification_timeout=0,
                    expected_hwnd=123, expected_pid=456,
                    expected_process_path=r"C:\\Apps\\editor.exe",
                )

        user32.PostMessageW.assert_called_once_with(123, 0x0010, 0, 0)

    def _native_window_fakes(self, **user32_overrides):
        import ctypes
        from types import SimpleNamespace
        from unittest.mock import Mock

        defaults = {
            "EnumWindows": Mock(side_effect=lambda callback, _lparam: callback(123, 0)),
            "IsWindowVisible": Mock(return_value=True),
            "GetWindowTextLengthW": Mock(return_value=6),
            "GetWindowTextW": Mock(side_effect=lambda _hwnd, buffer, _size: setattr(buffer, "value", "Editor")),
            "ShowWindow": Mock(return_value=True),
        }
        defaults.update(user32_overrides)
        user32 = SimpleNamespace(**defaults)
        fake_ctypes = SimpleNamespace(
            WINFUNCTYPE=lambda *_args: (lambda callback: callback),
            create_unicode_buffer=ctypes.create_unicode_buffer,
            get_last_error=lambda: 5,
        )
        fake_wintypes = SimpleNamespace(BOOL=object, HWND=object, LPARAM=object)
        return fake_ctypes, fake_wintypes, user32

    def test_activate_surfaces_windows_foreground_permission_denial(self):
        from unittest.mock import Mock, patch
        from vice.system_controls import _native_window_action

        fake_ctypes, fake_wintypes, user32 = self._native_window_fakes(
            SetForegroundWindow=Mock(return_value=False),
            GetForegroundWindow=Mock(return_value=999),
        )
        with patch("vice.system_controls.sys.platform", "win32"), patch(
            "vice.system_controls._native_window_api",
            return_value=(fake_ctypes, fake_wintypes, user32),
        ), patch(
            "vice.system_controls._native_window_identity",
            return_value={"pid": 456, "process_path": r"C:\\Apps\\editor.exe", "app_user_model_id": ""},
        ), patch("vice.system_controls._matches_approved_window_identity", return_value=True):
            with self.assertRaisesRegex(PermissionError, "foreground"):
                _native_window_action(
                    "activate", "Editor", verification_timeout=0,
                    expected_hwnd=123, expected_pid=456,
                    expected_process_path=r"C:\\Apps\\editor.exe",
                )

        user32.SetForegroundWindow.assert_called_once_with(123)

    def test_terminate_surfaces_psutil_access_denied_without_forceful_fallback(self):
        import psutil
        from unittest.mock import Mock, patch
        from vice.system_controls import _native_window_action

        fake_ctypes, fake_wintypes, user32 = self._native_window_fakes()
        process = Mock()
        process.exe.return_value = r"C:\\Apps\\editor.exe"
        process.terminate.side_effect = psutil.AccessDenied(pid=456)

        with patch("vice.system_controls.sys.platform", "win32"), patch(
            "vice.system_controls._native_window_api",
            return_value=(fake_ctypes, fake_wintypes, user32),
        ), patch(
            "vice.system_controls._native_window_identity",
            return_value={"pid": 456, "process_path": r"C:\\Apps\\editor.exe", "app_user_model_id": ""},
        ), patch("vice.system_controls._matches_approved_window_identity", return_value=True), patch(
            "psutil.Process", return_value=process
        ):
            with self.assertRaisesRegex(PermissionError, "did not bypass Windows permissions"):
                _native_window_action(
                    "terminate", "Editor", verification_timeout=0,
                    expected_hwnd=123, expected_pid=456,
                    expected_process_path=r"C:\\Apps\\editor.exe",
                )

        process.terminate.assert_called_once_with()

class SystemControlCommandParsingTests(unittest.TestCase):
    def test_visible_window_resolution_rejects_ambiguous_titles(self):
        from unittest.mock import patch
        from vice.system_controls import resolve_visible_window
        with patch("vice.system_controls.list_visible_windows", return_value=[
            {"title": "Notepad", "hwnd": 10, "pid": 100},
            {"title": "Notepad", "hwnd": 11, "pid": 101},
        ]):
            with self.assertRaisesRegex(RuntimeError, "More than one"):
                resolve_visible_window("Notepad")

    def test_new_application_window_is_detected_by_new_hwnd_and_title(self):
        from unittest.mock import patch
        from vice.system_controls import wait_for_new_application_window
        before = {(1, 10, "Desktop")}
        current = [
            {"hwnd": 1, "pid": 10, "title": "Desktop"},
            {"hwnd": 2, "pid": 20, "title": "Untitled - Notepad"},
        ]
        with patch("vice.system_controls.list_visible_windows", return_value=current):
            result = wait_for_new_application_window(before, "Notepad", timeout_seconds=0)
        self.assertEqual(result, current[1])

    def test_new_application_window_does_not_claim_unmatched_title(self):
        from unittest.mock import patch
        from vice.system_controls import wait_for_new_application_window
        with patch("vice.system_controls.list_visible_windows", return_value=[
            {"hwnd": 2, "pid": 20, "title": "Unrelated Window"},
        ]):
            self.assertIsNone(wait_for_new_application_window(set(), "Notepad", timeout_seconds=0))

    def test_launch_window_match_requires_all_meaningful_app_name_tokens(self):
        from unittest.mock import patch
        from vice.system_controls import wait_for_new_application_window
        with patch("vice.system_controls.list_visible_windows", return_value=[
            {"hwnd": 2, "pid": 20, "title": "Control Center"},
        ]):
            self.assertIsNone(
                wait_for_new_application_window(set(), "Control Panel", timeout_seconds=0)
            )

    def test_launch_window_match_accepts_decorated_title_with_full_app_name(self):
        from unittest.mock import patch
        from vice.system_controls import wait_for_new_application_window
        expected = {"hwnd": 2, "pid": 20, "title": "Control Panel - All Control Panel Items"}
        with patch("vice.system_controls.list_visible_windows", return_value=[expected]):
            self.assertEqual(
                wait_for_new_application_window(set(), "Control Panel", timeout_seconds=0),
                expected,
            )

    def test_failed_window_snapshot_is_not_treated_as_an_empty_baseline(self):
        from unittest.mock import patch
        from vice.system_controls import snapshot_visible_windows, wait_for_new_application_window
        with patch("vice.system_controls.list_visible_windows", side_effect=RuntimeError("desktop unavailable")):
            baseline = snapshot_visible_windows()
        self.assertIsNone(baseline)
        self.assertIsNone(wait_for_new_application_window(baseline, "Notepad", timeout_seconds=0))

    def test_app_name_resolves_decorated_title_using_process_identity(self):
        from unittest.mock import patch
        from vice.system_controls import resolve_visible_window
        expected = {"title": "Untitled - Notepad", "hwnd": 10, "pid": 100, "process_name": "notepad.exe"}
        with patch("vice.system_controls.list_visible_windows", return_value=[expected]):
            self.assertEqual(resolve_visible_window("Notepad"), expected)

    def test_partial_app_name_resolves_case_insensitively_from_title(self):
        from unittest.mock import patch
        from vice.system_controls import resolve_visible_window
        expected = {"title": "Google Chrome - Profile 1", "hwnd": 20, "pid": 200}
        with patch("vice.system_controls.list_visible_windows", return_value=[expected]):
            self.assertEqual(resolve_visible_window("google chrome"), expected)

    def test_multiple_app_windows_require_user_disambiguation(self):
        from unittest.mock import patch
        from vice.system_controls import resolve_visible_window
        windows = [
            {"title": "Document 1 - Notepad", "hwnd": 10, "pid": 100, "process_name": "notepad.exe"},
            {"title": "Document 2 - Notepad", "hwnd": 11, "pid": 100, "process_name": "notepad.exe"},
        ]
        with patch("vice.system_controls.list_visible_windows", return_value=windows):
            with self.assertRaisesRegex(RuntimeError, "More than one"):
                resolve_visible_window("Notepad")

    def test_packaged_window_prefers_unique_child_process_identity(self):
        from vice.system_controls import _choose_child_process_identity
        result = _choose_child_process_identity(
            100, r"C:\\Windows\\System32\\ApplicationFrameHost.exe", "",
            [
                (200, r"C:\\Program Files\\App\\App.exe", "Vendor.App!App"),
                (200, r"C:\\Program Files\\App\\App.exe", "Vendor.App!App"),
            ],
        )
        self.assertEqual(result, (200, r"C:\\Program Files\\App\\App.exe", "Vendor.App!App"))

    def test_packaged_window_does_not_guess_between_multiple_child_processes(self):
        from vice.system_controls import _choose_child_process_identity
        parent = (100, r"C:\\Windows\\System32\\ApplicationFrameHost.exe", "")
        result = _choose_child_process_identity(
            *parent,
            [
                (200, r"C:\\Program Files\\AppA\\AppA.exe", "Vendor.AppA!App"),
                (201, r"C:\\Program Files\\AppB\\AppB.exe", "Vendor.AppB!App"),
            ],
        )
        self.assertEqual(result, parent)

    def test_approved_window_identity_rejects_reused_hwnd_for_different_process(self):
        from vice.system_controls import _matches_approved_window_identity
        live = {"pid": 101, "title": "Document - Notepad",
                "process_path": r"C:\\Windows\\System32\\notepad.exe",
                "app_user_model_id": ""}
        self.assertFalse(_matches_approved_window_identity(
            live, 10, "Document - Notepad", 10, 100,
            expected_process_path=r"C:\\Windows\\System32\\notepad.exe",
        ))

    def test_approved_window_identity_rejects_process_path_mismatch(self):
        from vice.system_controls import _matches_approved_window_identity
        live = {"pid": 100, "title": "Document - Notepad",
                "process_path": r"C:\\Temp\\malicious.exe", "app_user_model_id": ""}
        self.assertFalse(_matches_approved_window_identity(
            live, 10, "Document - Notepad", 10, 100,
            expected_process_path=r"C:\\Windows\\System32\\notepad.exe",
        ))

    def test_launch_window_rejects_same_executable_name_from_different_directory(self):
        from vice.system_controls import _application_executable_match
        self.assertFalse(_application_executable_match(
            {"pid": 200, "process_name": "editor.exe",
             "process_path": r"C:\\Untrusted\\editor.exe"},
            executable_path=r"C:\\Program Files\\Vendor\\editor.exe",
        ))

    def test_process_id_does_not_override_mismatched_executable_path(self):
        from vice.system_controls import _application_executable_match
        self.assertFalse(_application_executable_match(
            {"pid": 200, "process_name": "editor.exe",
             "process_path": r"C:\\Untrusted\\editor.exe"},
            executable_path=r"C:\\Program Files\\Vendor\\editor.exe",
            process_id=200,
        ))

    def test_approved_window_identity_rejects_missing_expected_package_identity(self):
        from vice.system_controls import _matches_approved_window_identity
        live = {"pid": 100, "title": "WhatsApp",
                "process_path": r"C:\Windows\explorer.exe", "app_user_model_id": ""}
        self.assertFalse(_matches_approved_window_identity(
            live, 10, "WhatsApp", 10, 100,
            expected_app_user_model_id="Vendor.WhatsApp!App",
        ))

    def test_approved_window_identity_accepts_exact_process_and_package_identity(self):
        from vice.system_controls import _matches_approved_window_identity
        live = {"pid": 100, "title": "WhatsApp",
                "process_path": r"C:\\Program Files\\WhatsApp\\WhatsApp.exe",
                "app_user_model_id": "Vendor.WhatsApp!App"}
        self.assertTrue(_matches_approved_window_identity(
            live, 10, "WhatsApp", 10, 100,
            expected_process_path=r"C:\\Program Files\\WhatsApp\\WhatsApp.exe",
            expected_app_user_model_id="Vendor.WhatsApp!App",
        ))

    def test_exact_approved_hwnd_selects_one_of_two_identically_titled_windows(self):
        from vice.system_controls import _select_exact_window_handle
        self.assertEqual(_select_exact_window_handle([10, 11], 11), 11)
        with self.assertRaisesRegex(RuntimeError, "not uniquely available"):
            _select_exact_window_handle([10, 11], None)
        with self.assertRaisesRegex(RuntimeError, "not uniquely available"):
            _select_exact_window_handle([10], 11)


    def test_close_process_exit_state_detects_running_and_exited_processes(self):
        from unittest.mock import patch, MagicMock
        from vice.system_controls import _process_exit_state
        process = MagicMock()
        process.is_running.return_value = True
        process.status.return_value = "running"
        with patch("psutil.Process", return_value=process):
            self.assertFalse(_process_exit_state(123))
        process.is_running.return_value = False
        with patch("psutil.Process", return_value=process):
            self.assertTrue(_process_exit_state(123))

    def test_confirmation_dialog_is_not_reported_as_a_clean_close(self):
        from vice.system_controls import _is_close_confirmation_window
        self.assertTrue(_is_close_confirmation_window({
            "class_name": "#32770", "title": "Save changes?",
        }))
        self.assertTrue(_is_close_confirmation_window({
            "class_name": "Chrome_WidgetWin_1", "title": "Confirm Exit",
        }))
        self.assertFalse(_is_close_confirmation_window({
            "class_name": "Chrome_WidgetWin_1", "title": "WhatsApp",
        }))

    def test_recent_window_identity_resolves_duplicate_titles_exactly(self):
        from unittest.mock import patch
        from vice.system_controls import resolve_visible_window
        recent = {
            "title": "Untitled - Notepad", "hwnd": 11, "pid": 101,
            "process_path": r"C:\\Windows\\System32\\notepad.exe",
            "app_user_model_id": "",
        }
        windows = [
            {"title": "Untitled - Notepad", "hwnd": 10, "pid": 100,
             "process_path": r"C:\\Windows\\System32\\notepad.exe"},
            {"title": "Untitled - Notepad", "hwnd": 11, "pid": 101,
             "process_path": r"C:\\Windows\\System32\\notepad.exe"},
        ]
        with patch("vice.system_controls.list_visible_windows", return_value=windows):
            self.assertEqual(resolve_visible_window("Untitled - Notepad", recent), windows[1])

    def test_recent_window_identity_fails_closed_after_process_replacement(self):
        from unittest.mock import patch
        from vice.system_controls import resolve_visible_window
        recent = {
            "title": "Untitled - Notepad", "hwnd": 11, "pid": 101,
            "process_path": r"C:\\Windows\\System32\\notepad.exe",
        }
        changed = {"title": "Untitled - Notepad", "hwnd": 11, "pid": 101,
                   "process_path": r"C:\\Temp\\other.exe"}
        with patch("vice.system_controls.list_visible_windows", return_value=[changed]):
            with self.assertRaisesRegex(RuntimeError, "different executable"):
                resolve_visible_window("Untitled - Notepad", recent)

    def test_policy_approval_binds_resolved_title_and_window_identity(self):
        from unittest.mock import patch
        from vice.policy import PolicyBroker
        identity = {"title": "Untitled - Notepad", "hwnd": 10, "pid": 100}
        with patch("vice.system_controls.resolve_visible_window", return_value=identity), patch(
            "vice.database.log_event"
        ):
            proposal = PolicyBroker().propose_window_action("minimize", "Notepad")
        self.assertEqual(proposal.target, "Untitled - Notepad")
        self.assertEqual(
            proposal.parameters, ("minimize", "Untitled - Notepad", "10", "100", "", "")
        )

    def test_new_window_can_match_executable_even_when_title_does_not(self):
        from unittest.mock import patch
        from vice.system_controls import wait_for_new_application_window
        before = {(1, 10, "Desktop")}
        launched = {"hwnd": 2, "pid": 20, "title": "Untitled", "process_name": "notes.exe",
                    "process_path": r"C:\\Apps\\Notes\\notes.exe"}
        with patch("vice.system_controls.list_visible_windows", return_value=[
            {"hwnd": 1, "pid": 10, "title": "Desktop"}, launched,
        ]):
            result = wait_for_new_application_window(
                before, "Example Notes", timeout_seconds=0,
                executable_path=r"C:\\Apps\\Notes\\notes.exe", process_id=20,
            )
        self.assertEqual(result, launched)

    def test_existing_app_window_handoff_is_marked_already_open(self):
        from unittest.mock import patch
        from vice.system_controls import wait_for_new_application_window
        existing = {"hwnd": 2, "pid": 20, "title": "Existing Notes", "process_name": "notes.exe",
                    "process_path": r"C:\\Apps\\Notes\\notes.exe"}
        with patch("vice.system_controls.list_visible_windows", return_value=[existing]):
            result = wait_for_new_application_window(
                {(2, 20, "Existing Notes")}, "Example Notes", timeout_seconds=0,
                executable_path=r"C:\\Apps\\Notes\\notes.exe",
            )
        self.assertTrue(result["already_open"])
        self.assertEqual(result["hwnd"], 2)

    def test_explorer_shell_host_does_not_verify_packaged_app_handoff(self):
        from unittest.mock import patch
        from vice.system_controls import wait_for_new_application_window
        existing = {"hwnd": 2, "pid": 20, "title": "File Explorer", "process_name": "explorer.exe",
                    "process_path": r"C:\Windows\explorer.exe"}
        with patch("vice.system_controls.list_visible_windows", return_value=[existing]):
            result = wait_for_new_application_window(
                {(2, 20, "File Explorer")}, "Packaged App", timeout_seconds=0,
                executable_path=r"C:\Windows\explorer.exe",
            )
        self.assertIsNone(result)

    def test_existing_packaged_app_window_is_recognized_by_full_title(self):
        from unittest.mock import patch
        from vice.system_controls import wait_for_new_application_window
        existing = {"hwnd": 22, "pid": 220, "title": "WhatsApp"}
        with patch("vice.system_controls.list_visible_windows", return_value=[existing]):
            result = wait_for_new_application_window(
                {(22, 220, "WhatsApp")}, "WhatsApp", timeout_seconds=0,
                executable_path=r"C:\Windows\explorer.exe",
            )
        self.assertTrue(result["already_open"])
        self.assertEqual(result["hwnd"], 22)

    def test_packaged_window_prefers_exact_aumid_over_same_title_from_another_package(self):
        from unittest.mock import patch
        from vice.system_controls import wait_for_new_application_window
        wrong_package = {"hwnd": 31, "pid": 310, "title": "WhatsApp",
                         "app_user_model_id": "OtherVendor.WhatsApp!App"}
        right_package = {"hwnd": 32, "pid": 320, "title": "WhatsApp",
                         "app_user_model_id": "5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App"}
        with patch("vice.system_controls.list_visible_windows", return_value=[wrong_package, right_package]):
            result = wait_for_new_application_window(
                set(), "WhatsApp", timeout_seconds=0,
                application_user_model_id="5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App",
            )
        self.assertEqual(result, right_package)

    def test_packaged_window_rejects_same_title_when_aumid_conflicts(self):
        from unittest.mock import patch
        from vice.system_controls import wait_for_new_application_window
        wrong_package = {"hwnd": 31, "pid": 310, "title": "WhatsApp",
                         "app_user_model_id": "OtherVendor.WhatsApp!App"}
        with patch("vice.system_controls.list_visible_windows", return_value=[wrong_package]):
            result = wait_for_new_application_window(
                set(), "WhatsApp", timeout_seconds=0,
                application_user_model_id="5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App",
            )
        self.assertIsNone(result)

    def test_existing_packaged_app_title_does_not_match_on_one_shared_token(self):
        from unittest.mock import patch
        from vice.system_controls import wait_for_new_application_window
        existing = {"hwnd": 23, "pid": 230, "title": "WhatsApp Settings"}
        with patch("vice.system_controls.list_visible_windows", return_value=[existing]):
            result = wait_for_new_application_window(
                {(23, 230, "WhatsApp Settings")}, "WhatsApp Desktop", timeout_seconds=0,
                executable_path=r"C:\Windows\explorer.exe",
            )
        self.assertIsNone(result)

    def test_window_close_is_supported_but_only_as_a_normal_close_request(self):
        import inspect
        from vice.system_controls import window_action
        source = inspect.getsource(window_action)
        self.assertIn('"close"', source)
        self.assertIn("window.close()", source)

    def test_explicit_volume_percentage_commands(self):
        cases = (
            ("set volume to 35 percent", "35"),
            ("set the master volume at 80%", "80"),
            ("volume 0", "0"),
        )
        for request, expected in cases:
            with self.subTest(request=request):
                self.assertEqual(
                    parse_system_control_command(request),
                    {"operation": "system_volume", "target": expected},
                )

    def test_explicit_brightness_percentage_commands(self):
        cases = (
            ("set brightness to 70", "70"),
            ("set screen brightness to 45 percent", "45"),
            ("brightness at 100%", "100"),
        )
        for request, expected in cases:
            with self.subTest(request=request):
                self.assertEqual(
                    parse_system_control_command(request),
                    {"operation": "system_brightness", "target": expected},
                )

    def test_out_of_range_percentages_are_not_mutation_requests(self):
        for request in (
            "set volume to 101",
            "set volume to 200 percent",
            "set brightness to 101",
            "set screen brightness to 150%",
        ):
            with self.subTest(request=request):
                self.assertIsNone(parse_system_control_command(request))

    def test_questions_and_non_commands_are_not_system_mutations(self):
        for request in (
            "what is volume",
            "explain screen brightness",
            "how do I change the volume",
            "volume up",
            "make the brightness better",
        ):
            with self.subTest(request=request):
                self.assertIsNone(parse_system_control_command(request))



    def test_fullscreen_verification_requires_exact_monitor_bounds(self):
        from types import SimpleNamespace
        from vice.system_controls import _window_rect_matches_monitor
        monitor = SimpleNamespace(left=0, top=0, right=1920, bottom=1080)
        fullscreen = SimpleNamespace(left=0, top=0, right=1920, bottom=1080)
        maximized = SimpleNamespace(left=0, top=0, right=1920, bottom=1040)
        self.assertTrue(_window_rect_matches_monitor(fullscreen, monitor))
        self.assertFalse(_window_rect_matches_monitor(maximized, monitor))


    def test_control_panel_shell_host_matches_only_exact_control_panel_window(self):
        from vice.system_controls import _application_executable_match
        expected = r"C:\Windows\System32\control.exe"
        shell_window = {
            "title": "Control Panel",
            "pid": 456,
            "process_path": r"C:\Windows\explorer.exe",
            "app_user_model_id": "",
        }
        self.assertTrue(_application_executable_match(
            shell_window, executable_path=expected, expected_application_name="Control Panel"
        ))
        wrong_title = dict(shell_window, title="Control Panel Help")
        self.assertFalse(_application_executable_match(
            wrong_title, executable_path=expected, expected_application_name="Control Panel"
        ))
        wrong_host = dict(shell_window, process_path=r"C:\Other\explorer.exe")
        self.assertFalse(_application_executable_match(
            wrong_host, executable_path=expected, expected_application_name="Control Panel"
        ))

if __name__ == "__main__":
    unittest.main()
