import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice.agent import ActionExecutionResult, execute_approved
from vice.action_outcome import ActionOutcomeStatus
from vice.policy import ActionProposal


class ApprovedFileOperationVerificationTests(unittest.TestCase):
    def test_new_window_mode_does_not_reuse_an_existing_window_as_success(self):
        from types import SimpleNamespace
        proposal = SimpleNamespace(
            action_id="new-window-test",
            operation="open_application",
            target="Example Editor",
            parameters=("editor.exe",),
            launch_mode="new_window",
            identity="app-id|executable",
            generation=0,
        )
        process = SimpleNamespace(pid=1234)
        with (
            patch("vice.system_controls.snapshot_visible_windows", return_value=[]),
            patch("vice.agent.launch_application", return_value=process) as launch,
            patch("vice.system_controls.wait_for_new_application_window", return_value={
                "already_open": True, "title": "Example Editor", "pid": 100, "hwnd": 200,
            }) as wait,
            patch("vice.database.log_event"),
        ):
            result = execute_approved(proposal)
        self.assertEqual(result.outcome_status, ActionOutcomeStatus.ACCEPTED_UNVERIFIED)
        self.assertFalse(result.verified)
        launch.assert_called_once_with(["editor.exe"])
        wait.assert_called_once()



    def test_approved_launch_passes_bound_working_directory(self):
        from types import SimpleNamespace
        proposal = SimpleNamespace(
            action_id="shortcut-working-directory",
            operation="open_application",
            target="Shortcut App",
            parameters=(r"C:\\Program Files\\Shortcut App\\app.exe",),
            launch_mode="default",
            identity="shortcut-app|executable",
            generation=0,
            working_directory=r"C:\\Users\\Test\\Shortcut App",
        )
        process = SimpleNamespace(pid=1234)
        with (
            patch("vice.system_controls.snapshot_visible_windows", return_value=[]),
            patch("vice.agent.launch_application", return_value=process) as launch,
            patch("vice.system_controls.wait_for_new_application_window", return_value=None),
            patch("vice.agent.verify_process_launch", return_value=True),
            patch("vice.database.log_event"),
        ):
            result = execute_approved(proposal)
        self.assertFalse(result.verified)
        self.assertEqual(result.outcome_status, ActionOutcomeStatus.ACCEPTED_UNVERIFIED)
        launch.assert_called_once_with(
            [r"C:\\Program Files\\Shortcut App\\app.exe"],
            working_directory=r"C:\\Users\\Test\\Shortcut App",
        )

    def proposal(self, operation, target, *parameters):
        return ActionProposal(
            action_id="test-action",
            operation=operation,
            target=str(target),
            parameters=tuple(str(item) for item in parameters),
            fingerprint="test-fingerprint",
            expires_at=0,
        )

    def test_copy_is_verified_by_size_and_sha256(self):
        with tempfile.TemporaryDirectory() as directory, patch("vice.database.log_event"):
            root = Path(directory)
            source = root / "source.txt"
            destination = root / "copy.txt"
            source.write_bytes(b"VICE copy verification")
            result = execute_approved(self.proposal("copy_file", source, source, destination))
            self.assertIn("copied and basic verification passed", result)
            self.assertEqual(destination.read_bytes(), source.read_bytes())
            self.assertEqual(hashlib.sha256(destination.read_bytes()).digest(),
                             hashlib.sha256(source.read_bytes()).digest())

    def test_cancellation_before_copy_is_known_not_to_have_changed_destination(self):
        import threading
        with tempfile.TemporaryDirectory() as directory, patch("vice.database.log_event"):
            root = Path(directory)
            source = root / "source.txt"
            destination = root / "copy.txt"
            source.write_text("source", encoding="utf-8")
            event = threading.Event()
            event.set()
            with self.assertRaises(InterruptedError) as raised:
                execute_approved(
                    self.proposal("copy_file", source, source, destination),
                    cancel_event=event,
                )
            self.assertFalse(getattr(raised.exception, "may_have_side_effect", False))
            self.assertFalse(destination.exists())

    def test_cancellation_after_copy_is_marked_as_potential_side_effect(self):
        import threading
        with tempfile.TemporaryDirectory() as directory, patch("vice.database.log_event"):
            root = Path(directory)
            source = root / "source.txt"
            destination = root / "copy.txt"
            source.write_text("source", encoding="utf-8")
            event = threading.Event()
            original_copy = __import__("shutil").copy2
            def copy_then_stop(src, dst):
                original_copy(src, dst)
                event.set()
            with patch("vice.agent.shutil.copy2", side_effect=copy_then_stop):
                with self.assertRaises(InterruptedError) as raised:
                    execute_approved(
                        self.proposal("copy_file", source, source, destination),
                        cancel_event=event,
                    )
            self.assertTrue(getattr(raised.exception, "may_have_side_effect", False))
            self.assertEqual(destination.read_text(encoding="utf-8"), "source")

    def test_copy_refuses_existing_destination_without_overwrite(self):
        with tempfile.TemporaryDirectory() as directory, patch("vice.database.log_event"):
            root = Path(directory)
            source = root / "source.txt"
            destination = root / "copy.txt"
            source.write_text("source", encoding="utf-8")
            destination.write_text("keep existing", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                execute_approved(self.proposal("copy_file", source, source, destination))
            self.assertEqual(destination.read_text(encoding="utf-8"), "keep existing")

    def test_copy_verification_rejects_corrupted_destination(self):
        with tempfile.TemporaryDirectory() as directory, patch("vice.database.log_event"):
            root = Path(directory)
            source = root / "source.txt"
            destination = root / "copy.txt"
            source.write_bytes(b"expected")
            import vice.agent as agent

            original_copy = agent.shutil.copy2

            def copy_then_corrupt(src, dst):
                original_copy(src, dst)
                Path(dst).write_bytes(b"corrupted")

            with patch("vice.agent.shutil.copy2", side_effect=copy_then_corrupt):
                with self.assertRaises(IOError):
                    execute_approved(self.proposal("copy_file", source, source, destination))

    def test_move_is_verified_and_source_is_absent(self):
        with tempfile.TemporaryDirectory() as directory, patch("vice.database.log_event"):
            root = Path(directory)
            source = root / "source.txt"
            destination = root / "moved.txt"
            source.write_bytes(b"VICE move verification")
            result = execute_approved(self.proposal("move_file", source, source, destination))
            self.assertIn("moved and basic verification passed", result)
            self.assertFalse(source.exists())
            self.assertEqual(destination.read_bytes(), b"VICE move verification")

    def test_rename_is_verified_and_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as directory, patch("vice.database.log_event"):
            root = Path(directory)
            source = root / "before.txt"
            destination = root / "after.txt"
            source.write_bytes(b"VICE rename verification")
            result = execute_approved(self.proposal("rename_file", source, source, destination))
            self.assertIn("File renamed and basic verification passed", result)
            self.assertFalse(source.exists())
            self.assertEqual(destination.read_bytes(), b"VICE rename verification")

    def test_folder_creation_is_verified(self):
        with tempfile.TemporaryDirectory() as directory, patch("vice.database.log_event"):
            target = Path(directory) / "new-folder"
            result = execute_approved(self.proposal("create_folder", target, target))
            self.assertIn("Folder created and verified", result)
            self.assertTrue(target.is_dir())


class ApplicationLaunchPostconditionTests(unittest.TestCase):
    def proposal(self, target="example app", launch_mode="default"):
        return ActionProposal(
            action_id="launch-test",
            operation="open_application",
            target=target,
            parameters=("C:\\Apps\\Example.exe",),
            fingerprint="launch-fingerprint",
            expires_at=0,
            launch_mode=launch_mode,
        )

    def test_emergency_stop_winning_before_launch_blocks_real_side_effect(self):
        from vice.cancellation import EmergencyStopCoordinator

        coordinator = EmergencyStopCoordinator()
        token = coordinator.execution_token(generation=0)
        proposal = self.proposal("Notepad")

        def stop_after_window_inventory():
            # Model Stop arriving after the executor's preflight inventory but
            # before it crosses the atomic side-effect authorization gate.
            coordinator.stop()
            return set()

        with patch("vice.system_controls.list_visible_windows", return_value=[]), patch(
            "vice.system_controls.snapshot_visible_windows",
            side_effect=stop_after_window_inventory,
        ), patch("vice.agent.launch_application") as launch, patch(
            "vice.database.log_event"
        ) as log_event:
            with self.assertRaisesRegex(InterruptedError, "Emergency Stop"):
                execute_approved(proposal, cancel_event=token)

        launch.assert_not_called()
        log_event.assert_not_called()

    def test_existing_matching_application_window_is_activated_without_duplicate_launch(self):
        proposal = self.proposal("Google Chrome")
        existing = {
            "title": "Google Chrome", "pid": 1234, "hwnd": 5678,
            "process_path": r"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
            "app_user_model_id": "",
        }
        with patch("vice.agent.os.name", "nt"), patch(
            "vice.system_controls.list_visible_windows", return_value=[existing]
        ), patch("vice.system_controls._application_executable_match", return_value=True), patch(
            "vice.agent.execute_window_action", return_value="Window action 'activate' verified"
        ) as activate, patch(
            "vice.agent.launch_application"
        ) as launch, patch("vice.database.log_event") as log_event:
            result = execute_approved(proposal)
        self.assertTrue(result.verified)
        self.assertIn("already open", str(result).lower())
        self.assertIn("activated", str(result).lower())
        launch.assert_not_called()
        activate.assert_called_once_with(
            "activate", "Google Chrome", expected_hwnd=5678, expected_pid=1234,
            expected_process_path=existing["process_path"], expected_app_user_model_id=None,
        )
        log_event.assert_called_once_with("launch-test", "executed", result)

    def test_existing_window_fullscreen_failure_is_not_reported_as_verified(self):
        proposal = self.proposal("Google Chrome", launch_mode="fullscreen")
        existing = {
            "title": "Google Chrome", "pid": 1234, "hwnd": 5678,
            "process_path": r"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
            "app_user_model_id": "",
        }
        with patch("vice.agent.os.name", "nt"), patch(
            "vice.system_controls.list_visible_windows", return_value=[existing]
        ), patch("vice.system_controls._application_executable_match", return_value=True), patch(
            "vice.agent.execute_window_action", return_value=(False, "Fullscreen state was not observed.")
        ), patch("vice.agent.launch_application") as launch, patch(
            "vice.database.log_event"
        ) as log_event:
            result = execute_approved(proposal)
        self.assertFalse(result.verified)
        self.assertEqual(result.outcome_status, ActionOutcomeStatus.UNVERIFIED)
        self.assertIn("could not be verified", str(result).lower())
        launch.assert_not_called()
        log_event.assert_called_once_with("launch-test", "unverified", result)

    def test_multiple_existing_windows_are_not_followed_by_another_launch(self):
        proposal = self.proposal("Google Chrome")
        windows = [
            {"title": "Chrome - Profile 1", "pid": 1234, "hwnd": 5678},
            {"title": "Chrome - Profile 2", "pid": 1235, "hwnd": 5679},
        ]
        with patch("vice.agent.os.name", "nt"), patch(
            "vice.system_controls.list_visible_windows", return_value=windows
        ), patch("vice.system_controls._application_executable_match", return_value=True), patch(
            "vice.agent.launch_application"
        ) as launch, patch(
            "vice.database.log_event"
        ) as log_event:
            result = execute_approved(proposal)
        self.assertFalse(result.verified)
        self.assertIn("more than one existing window", str(result).lower())
        launch.assert_not_called()
        log_event.assert_called_once_with("launch-test", "unverified", result)

    def test_new_matching_window_is_stronger_than_launcher_process_status(self):
        proposal = self.proposal("Notepad")
        window = {"title": "Untitled - Notepad", "pid": 1234, "hwnd": 5678}
        with patch("vice.system_controls.snapshot_visible_windows", return_value=set()), patch(
            "vice.system_controls.wait_for_new_application_window", return_value=window
        ), patch("vice.agent.launch_application", return_value=None), patch(
            "vice.database.log_event"
        ) as log_event:
            result = execute_approved(proposal)
        self.assertIn("Application window detected", result)
        self.assertIn("Untitled - Notepad", result)
        self.assertIsInstance(result, str)
        self.assertEqual(result.status, "completed_verified")
        self.assertTrue(result.verified)
        log_event.assert_called_once_with("launch-test", "executed", result)

    def test_shell_execute_without_process_handle_is_not_reported_as_verified(self):
        with patch("vice.agent.launch_application", return_value=None), patch(
            "vice.agent.verify_process_launch", return_value=None
        ), patch("vice.database.log_event") as log_event:
            result = execute_approved(self.proposal())
        self.assertIn("cannot independently confirm", result)
        self.assertNotIn("launch verified", result.lower())
        self.assertEqual(result.status, "accepted_unverified")
        self.assertFalse(result.verified)
        log_event.assert_called_once_with("launch-test", "unverified", result)

    def test_packaged_app_launch_does_not_use_explorer_host_as_app_identity(self):
        proposal = ActionProposal(
            action_id="packaged-launch",
            operation="open_application",
            target="WhatsApp",
            parameters=("explorer.exe", r"shell:AppsFolder\5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App"),
            fingerprint="packaged-launch",
            expires_at=0,
        )
        window = {"title": "WhatsApp", "pid": 900, "hwnd": 901}
        with patch("vice.system_controls.snapshot_visible_windows", return_value=set()), patch(
            "vice.system_controls.wait_for_new_application_window", return_value=window
        ) as wait_window, patch("vice.agent.launch_application", return_value=None), patch(
            "vice.database.log_event"
        ):
            result = execute_approved(proposal)
        self.assertTrue(result.verified)
        wait_window.assert_called_once_with(
            set(), "WhatsApp", timeout_seconds=20.0,
            executable_path=None, process_id=None,
            application_user_model_id="5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App",
        )

    def test_existing_window_handoff_is_reported_as_already_open(self):
        proposal = self.proposal("Notepad")
        existing = {"title": "Untitled - Notepad", "pid": 1234, "hwnd": 5678, "already_open": True}
        before = {(5678, 1234, "Untitled - Notepad")}
        with patch("vice.agent.launch_application", return_value=None), patch(
            "vice.system_controls.snapshot_visible_windows", return_value=before
        ), patch("vice.system_controls.wait_for_new_application_window", return_value=existing) as wait_window, patch(
            "vice.agent.execute_window_action", return_value="Window action 'activate' verified"
        ) as activate, patch("vice.database.log_event") as log_event:
            result = execute_approved(proposal)
        self.assertIn("Application is already open", result)
        self.assertIn("activated", result.lower())
        activate.assert_called_once_with(
            "activate", "Untitled - Notepad", expected_hwnd=5678, expected_pid=1234,
            expected_process_path=None, expected_app_user_model_id=None,
        )
        self.assertEqual(result.status, "completed_verified")
        self.assertTrue(result.verified)
        wait_window.assert_called_once_with(
            before, "Notepad", timeout_seconds=12.0,
            executable_path="C:\\Apps\\Example.exe", process_id=None,
        )
        log_event.assert_called_once_with("launch-test", "executed", result)

    def test_spawned_process_survival_is_reported_as_process_level_only(self):
        process = object()
        with patch("vice.agent.launch_application", return_value=process), patch(
            "vice.agent.verify_process_launch", return_value=True
        ), patch("vice.database.log_event") as log_event:
            result = execute_approved(self.proposal())
        self.assertIn("window-level launch remains unverified", result.lower())
        self.assertNotIn("window appeared", result.lower())
        self.assertEqual(result.status, "accepted_unverified")
        self.assertFalse(result.verified)
        log_event.assert_called_once_with("launch-test", "unverified", result)

    def test_early_launcher_exit_is_reported_as_unverified_handoff(self):
        with patch("vice.agent.launch_application", return_value=object()), patch(
            "vice.agent.verify_process_launch", return_value=False
        ), patch("vice.database.log_event") as log_event:
            result = execute_approved(self.proposal())
        self.assertIn("exited before VICE detected a matching window", result)
        self.assertIn("may have handed the request", result)
        self.assertIn("cannot confirm whether the application window appeared", result)
        self.assertEqual(result.status, "accepted_unverified")
        self.assertFalse(result.verified)
        log_event.assert_called_once_with("launch-test", "unverified", result)


class WindowCloseApprovalTests(unittest.TestCase):
    def test_unverified_browser_tab_action_keeps_accepted_unverified_status(self):
        proposal = ActionProposal(
            action_id="window-new-tab",
            operation="window_action",
            target="Google Chrome",
            parameters=("new_tab", "Google Chrome", "123", "456", r"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe", ""),
            fingerprint="test",
            expires_at=9999999999,
            generation=0,
        )
        with patch("vice.system_controls.window_action", return_value=(
            False, "Browser new tab shortcut was sent, but the tab count could not be verified."
        )), patch("vice.database.log_event") as log:
            result = execute_approved(proposal)
        self.assertEqual(result.outcome_status, ActionOutcomeStatus.ACCEPTED_UNVERIFIED)
        self.assertFalse(result.verified)
        self.assertIn("could not be verified", str(result))
        log.assert_called_once()

    def test_close_window_action_uses_normal_window_adapter_and_logs_result(self):
        proposal = ActionProposal(
            action_id="window-close", operation="window_action",
            target="Untitled - Notepad", parameters=("close", "Untitled - Notepad", "5678", "1234", r"C:\Apps\notepad.exe", ""),
            fingerprint="window-close-fingerprint", expires_at=0,
        )
        with patch("vice.system_controls.window_action", return_value="Window close verified for: Untitled - Notepad") as close, patch("vice.database.log_event") as log:
            result = execute_approved(proposal)
        close.assert_called_once_with(
            "close", "Untitled - Notepad", expected_hwnd="5678", expected_pid="1234",
            expected_process_path=r"C:\Apps\notepad.exe", expected_app_user_model_id="",
        )
        self.assertIsInstance(result, ActionExecutionResult)
        self.assertEqual(result.status, ActionExecutionResult.COMPLETED_VERIFIED)
        self.assertTrue(result.verified)
        self.assertIn("Window close verified", result)
        log.assert_called_once_with("window-close", "executed", result)


class DesktopApprovalIdentityTests(unittest.TestCase):
    def test_legacy_typing_proposal_without_window_identity_is_rejected(self):
        proposal = ActionProposal(
            action_id="legacy-type", operation="desktop_type_text",
            target="Notepad", parameters=("hello", "Notepad"),
            fingerprint="legacy", expires_at=9999999999,
        )
        with self.assertRaisesRegex(PermissionError, "bound window identity"):
            execute_approved(proposal)

    def test_legacy_hotkey_proposal_without_window_identity_is_rejected(self):
        proposal = ActionProposal(
            action_id="legacy-hotkey", operation="desktop_hotkey",
            target="Notepad",
            parameters=("ctrl", "s", "__WINDOW__", "Notepad"),
            fingerprint="legacy", expires_at=9999999999,
        )
        with self.assertRaisesRegex(PermissionError, "bound window identity"):
            execute_approved(proposal)


class ApprovedDesktopInspectionTests(unittest.TestCase):
    def proposal(self, operation, target):
        return ActionProposal(
            action_id="inspection-test",
            operation=operation,
            target=str(target),
            parameters=(str(target),),
            fingerprint="inspection-fingerprint",
            expires_at=0,
        )

    def test_screenshot_runs_only_through_approved_operation_and_verifies_output(self):
        with tempfile.TemporaryDirectory() as directory, patch("vice.database.log_event") as log_event:
            target = Path(directory) / "screen.png"
            def capture(path):
                Path(path).write_bytes(b"png-bytes")
                return Path(path), (1920, 1080)
            with patch("vice.desktop_inspection.capture_screenshot", side_effect=capture) as screenshot:
                result = execute_approved(self.proposal("capture_screenshot", target))
            screenshot.assert_called_once_with(str(target))
            self.assertIn("Screenshot captured and verified", result)
            self.assertIn("1920×1080", result)
            log_event.assert_called_once()

    def test_screenshot_rejects_existing_destination_before_capture(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "screen.png"
            target.write_bytes(b"keep")
            with patch("vice.desktop_inspection.capture_screenshot") as screenshot:
                with self.assertRaisesRegex(PermissionError, "destination changed"):
                    execute_approved(self.proposal("capture_screenshot", target))
            screenshot.assert_not_called()

    def test_media_key_event_is_recorded_as_accepted_but_unverified(self):
        proposal = ActionProposal(
            action_id="test-action",
            operation="media_key",
            target="Windows media action play_pause",
            parameters=("play_pause",),
            fingerprint="test-fingerprint",
            expires_at=0,
        )
        with patch("vice.windows_control.send_media_key", return_value="media key sent"), \
             patch("vice.agent.database.log_event") as log_event:
            result = execute_approved(proposal)
        self.assertIsInstance(result, ActionExecutionResult)
        self.assertEqual(result.status, ActionExecutionResult.ACCEPTED_UNVERIFIED)
        self.assertFalse(result.verified)
        self.assertIn("Playback state was not independently verified", result)
        log_event.assert_called_once_with("test-action", "unverified", "media key sent")

    def test_ocr_uses_local_inspection_and_returns_extracted_text(self):
        with tempfile.TemporaryDirectory() as directory, patch("vice.database.log_event"):
            target = Path(directory) / "screen.png"
            target.write_bytes(b"image")
            with patch("vice.desktop_inspection.ocr_image", return_value="Recognized text") as ocr:
                result = execute_approved(self.proposal("ocr_image", target))
            ocr.assert_called_once_with(str(target))
            self.assertEqual(result, "Recognized text")



class ApprovedDesktopInputOutcomeTests(unittest.TestCase):
    def proposal(self, operation, target, parameters):
        return ActionProposal(
            action_id="desktop-input-test",
            operation=operation,
            target=target,
            parameters=tuple(parameters),
            fingerprint="desktop-input-fingerprint",
            expires_at=0,
        )

    def test_desktop_text_input_is_accepted_but_not_reported_as_verified(self):
        proposal = self.proposal(
            "desktop_type_text", "Untitled - Notepad",
            ("hello", "Untitled - Notepad", "123", "456"),
        )
        with patch("vice.windows_control.type_text",
                   return_value="Typed 5 characters into the currently focused window."), \
             patch("vice.database.log_event") as log_event:
            result = execute_approved(proposal)
        self.assertIsInstance(result, ActionExecutionResult)
        self.assertEqual(result.status, ActionExecutionResult.ACCEPTED_UNVERIFIED)
        self.assertFalse(result.verified)
        self.assertIn("not independently read back", result)
        log_event.assert_called_once()
        self.assertEqual(log_event.call_args.args[:2], ("desktop-input-test", "unverified"))

    def test_desktop_hotkey_is_accepted_but_not_reported_as_verified(self):
        proposal = self.proposal(
            "desktop_hotkey", "Untitled - Notepad",
            ("ctrl", "s", "__WINDOW__", "Untitled - Notepad", "__IDENTITY__", "123", "456"),
        )
        with patch("vice.windows_control.press_hotkey",
                   return_value="Sent approved keyboard shortcut: ctrl+s"), \
             patch("vice.database.log_event") as log_event:
            result = execute_approved(proposal)
        self.assertIsInstance(result, ActionExecutionResult)
        self.assertEqual(result.status, ActionExecutionResult.ACCEPTED_UNVERIFIED)
        self.assertFalse(result.verified)
        self.assertIn("not independently verified", result)
        log_event.assert_called_once()
        self.assertEqual(log_event.call_args.args[:2], ("desktop-input-test", "unverified"))


    def test_explorer_known_folder_reports_verified_only_for_exact_shell_path(self):
        with tempfile.TemporaryDirectory() as directory, patch(
            "vice.system_controls.snapshot_visible_windows", return_value=set()
        ), patch("vice.agent.launch_application", return_value=None), patch(
            "vice.agent.verify_explorer_folder_open", return_value=True
        ) as verify, patch("vice.database.log_event") as log_event:
            proposal = ActionProposal(
                action_id="explorer-folder",
                operation="open_application",
                target="pictures",
                parameters=("explorer.exe", directory),
                fingerprint="explorer-folder-fingerprint",
                expires_at=0,
            )
            result = execute_approved(proposal)
        verify.assert_called_once_with(directory, timeout_seconds=12.0)
        self.assertEqual(result.status, ActionExecutionResult.COMPLETED_VERIFIED)
        self.assertIn("File Explorer opened and verified", result)
        log_event.assert_called_once_with("explorer-folder", "executed", result)

    def test_explorer_folder_handoff_without_exact_match_remains_unverified(self):
        with tempfile.TemporaryDirectory() as directory, patch(
            "vice.system_controls.snapshot_visible_windows", return_value=set()
        ), patch("vice.agent.launch_application", return_value=None), patch(
            "vice.agent.verify_explorer_folder_open", return_value=False
        ), patch("vice.database.log_event") as log_event:
            proposal = ActionProposal(
                action_id="explorer-folder-unverified",
                operation="open_application",
                target="pictures",
                parameters=("explorer.exe", directory),
                fingerprint="explorer-folder-fingerprint",
                expires_at=0,
            )
            result = execute_approved(proposal)
        self.assertEqual(result.status, ActionExecutionResult.ACCEPTED_UNVERIFIED)
        self.assertFalse(result.verified)
        self.assertIn("exact Explorer folder path", result)
        log_event.assert_called_once_with("explorer-folder-unverified", "unverified", result)


    def test_wifi_profile_connection_is_reported_as_accepted_unverified(self):
        proposal = ActionProposal(
            action_id="wifi-connect", operation="wifi_connect_saved_profile",
            target="Home WiFi", parameters=("",), fingerprint="wifi", expires_at=0,
        )
        with patch("vice.wireless_controls.wifi_connect_saved_profile", return_value="Windows accepted connection"), patch(
            "vice.database.log_event"
        ) as log_event:
            result = execute_approved(proposal)
        self.assertEqual(result.status, ActionExecutionResult.ACCEPTED_UNVERIFIED)
        self.assertFalse(result.verified)
        self.assertIn("not independently verified", result)
        log_event.assert_called_once_with("wifi-connect", "unverified", "saved Wi-Fi profile connection requested")

    def test_bluetooth_device_toggle_is_reported_as_accepted_unverified(self):
        proposal = ActionProposal(
            action_id="bluetooth-toggle", operation="bluetooth_set_enabled",
            target="Sony Headphones", parameters=("BTH\\\\SONY", "disable"),
            fingerprint="bluetooth", expires_at=0,
        )
        with patch("vice.wireless_controls.set_bluetooth_device_enabled", return_value="Windows accepted disable"), patch(
            "vice.database.log_event"
        ) as log_event:
            result = execute_approved(proposal)
        self.assertEqual(result.status, ActionExecutionResult.ACCEPTED_UNVERIFIED)
        self.assertFalse(result.verified)
        self.assertIn("not independently verified", result)
        log_event.assert_called_once_with("bluetooth-toggle", "unverified", "Bluetooth device state change requested")

    def test_wireless_read_only_inventory_returns_data_without_mutation(self):
        proposal = ActionProposal(
            action_id="wifi-profiles", operation="wifi_profiles",
            target="saved Wi-Fi profiles", parameters=(),
            fingerprint="profiles", expires_at=0,
        )
        with patch("vice.wireless_controls.wifi_profiles", return_value=["Home WiFi", "Office"]), patch(
            "vice.database.log_event"
        ) as log_event:
            result = execute_approved(proposal)
        self.assertEqual(result, ["Home WiFi", "Office"])
        log_event.assert_called_once_with("wifi-profiles", "executed", "listed 2 saved Wi-Fi profiles")


if __name__ == "__main__":
    unittest.main()
