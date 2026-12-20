import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from vice.agent import ActionExecutionResult, ActionVerificationError, execute_approved
from vice.cancellation import EmergencyStopCoordinator
from vice.supplied_ui.vice_backend import WindowsActionBroker


class VerifiedActionResultTests(unittest.TestCase):
    def test_empty_executor_result_is_not_reported_as_completed(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._coordinator = EmergencyStopCoordinator()
        broker._policy = Mock()
        broker._policy.emergency_stopped = False
        broker._policy._pending = {
            "action-1": SimpleNamespace(action_id="action-1", fingerprint="fingerprint")
        }
        broker._policy.approve.return_value = SimpleNamespace(generation=0)
        broker._task_step_kinds = {"action-1": "open_app"}
        broker._cancel_event = threading.Event()

        with patch("vice.supplied_ui.vice_backend.execute_approved", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "cannot confirm completion"):
                broker.execute_task_proposal("action-1")

        self.assertNotIn("action-1", broker._task_step_kinds)

    def test_empty_search_result_is_a_verified_no_matches_result(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._coordinator = EmergencyStopCoordinator()
        broker._policy = Mock()
        broker._policy.emergency_stopped = False
        broker._policy._pending = {
            "action-search": SimpleNamespace(action_id="action-search", fingerprint="fingerprint")
        }
        broker._policy.approve.return_value = SimpleNamespace(generation=0)
        broker._task_step_kinds = {"action-search": "search_files"}
        broker._cancel_event = threading.Event()

        with patch("vice.supplied_ui.vice_backend.execute_approved", return_value=[]):
            result = broker.execute_task_proposal("action-search")

        self.assertIn("completed and found no matching items", result)

    def test_empty_non_search_collection_is_not_reported_as_completed(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._coordinator = EmergencyStopCoordinator()
        broker._policy = Mock()
        broker._policy.emergency_stopped = False
        broker._policy._pending = {
            "action-open": SimpleNamespace(action_id="action-open", fingerprint="fingerprint")
        }
        broker._policy.approve.return_value = SimpleNamespace(generation=0)
        broker._task_step_kinds = {"action-open": "open_app"}
        broker._cancel_event = threading.Event()

        with patch("vice.supplied_ui.vice_backend.execute_approved", return_value=[]):
            with self.assertRaisesRegex(RuntimeError, "cannot confirm completion"):
                broker.execute_task_proposal("action-open")

        self.assertNotIn("action-open", broker._task_step_kinds)

    def test_executor_exception_is_propagated_for_failure_reporting(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._coordinator = EmergencyStopCoordinator()
        broker._policy = Mock()
        broker._policy.emergency_stopped = False
        broker._policy._pending = {
            "action-2": SimpleNamespace(action_id="action-2", fingerprint="fingerprint")
        }
        broker._policy.approve.return_value = SimpleNamespace(generation=0)
        broker._task_step_kinds = {"action-2": "open_app"}
        broker._cancel_event = threading.Event()

        with patch(
            "vice.supplied_ui.vice_backend.execute_approved",
            side_effect=OSError("window could not be verified"),
        ):
            with self.assertRaisesRegex(OSError, "could not be verified") as raised:
                broker.execute_task_proposal("action-2")

        self.assertFalse(getattr(raised.exception, "may_have_side_effect", False))
        self.assertNotIn("action-2", broker._task_step_kinds)

    def test_executor_marks_generic_exception_uncertain_after_side_effect_started(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._coordinator = EmergencyStopCoordinator()
        broker._policy = Mock()
        broker._policy.emergency_stopped = False
        broker._policy._pending = {
            "action-3": SimpleNamespace(action_id="action-3", fingerprint="fingerprint")
        }
        broker._policy.approve.return_value = SimpleNamespace(generation=0)
        broker._task_step_kinds = {"action-3": "copy_file"}
        broker._cancel_event = threading.Event()

        def fail_after_side_effect(_proposal, cancel_event=None):
            cancel_event.mark_side_effect_started()
            raise OSError("post-operation verification failed")

        with patch(
            "vice.supplied_ui.vice_backend.execute_approved",
            side_effect=fail_after_side_effect,
        ):
            with self.assertRaisesRegex(OSError, "post-operation verification failed") as raised:
                broker.execute_task_proposal("action-3")

        self.assertTrue(raised.exception.may_have_side_effect)
        self.assertNotIn("action-3", broker._task_step_kinds)


    def test_verified_launch_window_is_persisted_as_conversation_reference(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._load_action_state = Mock(return_value={})
        broker._save_action_state = Mock(return_value=True)
        proposal = SimpleNamespace(
            target="Notepad",
            parameters=["C:/Windows/notepad.exe"],
        )
        broker._persist_verified_action_result(
            42, "open_app", proposal,
            "Application window detected: Untitled - Notepad (PID 1234, HWND 5678).",
        )
        updates = broker._save_action_state.call_args.args[1]
        self.assertEqual(updates["last_app"]["name"], "Notepad")
        self.assertEqual(updates["last_app"]["title"], "Untitled - Notepad")
        self.assertEqual(updates["last_app"]["pid"], 1234)
        self.assertEqual(updates["last_app"]["hwnd"], 5678)
        self.assertTrue(updates["last_app"]["verified"])

    def test_unverified_launch_is_not_persisted_as_last_app(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._load_action_state = Mock(return_value={})
        broker._save_action_state = Mock(return_value=True)
        proposal = SimpleNamespace(target="Notepad", parameters=["notepad.exe"])
        broker._persist_verified_action_result(
            42, "open_app", proposal,
            "Application process is running for Notepad, but VICE did not detect a matching new window.",
        )
        updates = broker._save_action_state.call_args.args[1]
        self.assertIn("last_app", updates)
        self.assertIsNone(updates["last_app"])

    def test_search_result_paths_are_saved_without_document_contents(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._load_action_state = Mock(return_value={})
        broker._save_action_state = Mock(return_value=True)
        proposal = SimpleNamespace(target="resume", parameters=["resume"])
        broker._persist_verified_action_result(
            42, "search_files", proposal,
            [{"path": "C:/safe/resume.pdf", "name": "resume.pdf", "content": "must not persist"}],
        )
        updates = broker._save_action_state.call_args.args[1]
        self.assertEqual(updates["last_search_results"][0]["path"], "C:/safe/resume.pdf")
        self.assertNotIn("content", updates["last_search_results"][0])


    def test_desktop_typing_is_accepted_but_not_reported_as_verified(self):
        proposal = SimpleNamespace(
            action_id="type-1", operation="desktop_type_text",
            target="Untitled - Notepad",
            parameters=("hello", "Untitled - Notepad", 123, 456),
        )
        with patch("vice.windows_control.type_text", return_value="Typed 5 characters."), \
             patch("vice.agent.database.log_event") as log_event:
            result = execute_approved(proposal)
        self.assertIsInstance(result, ActionExecutionResult)
        self.assertEqual(result.status, ActionExecutionResult.ACCEPTED_UNVERIFIED)
        self.assertIn("not independently read back", str(result))
        self.assertEqual(log_event.call_args.args[1], "unverified")

    def test_desktop_hotkey_is_accepted_but_not_reported_as_verified(self):
        proposal = SimpleNamespace(
            action_id="hotkey-1", operation="desktop_hotkey",
            target="Untitled - Notepad",
            parameters=("ctrl", "s", "__WINDOW__", "Untitled - Notepad", "__IDENTITY__", 123, 456),
        )
        with patch("vice.windows_control.press_hotkey", return_value="Sent Ctrl+S."), \
             patch("vice.agent.database.log_event") as log_event:
            result = execute_approved(proposal)
        self.assertEqual(result.status, ActionExecutionResult.ACCEPTED_UNVERIFIED)
        self.assertIn("state was not independently verified", str(result))
        self.assertEqual(log_event.call_args.args[1], "unverified")

    def test_browser_click_and_type_are_not_reported_as_verified(self):
        browser = Mock()
        browser.current_url = "https://example.com"
        browser.click.return_value = {"url": "https://example.com", "title": "Example"}
        click = SimpleNamespace(
            action_id="click-1", operation="browser_click",
            target="https://example.com",
            parameters=("click", "v1", "Open menu", ""),
        )
        with patch("vice.agent.database.log_event"):
            click_result = execute_approved(click, browser=browser)
        self.assertEqual(click_result.status, ActionExecutionResult.ACCEPTED_UNVERIFIED)

        browser.type_text.return_value = "Text entered into Search."
        typed = SimpleNamespace(
            action_id="type-web-1", operation="browser_type",
            target="https://example.com",
            parameters=("type", "v2", "Search", "hello"),
        )
        with patch("vice.agent.database.log_event"):
            type_result = execute_approved(typed, browser=browser)
        self.assertEqual(type_result.status, ActionExecutionResult.ACCEPTED_UNVERIFIED)
        self.assertIn("not independently read back", str(type_result))

    def test_external_browser_open_is_accepted_but_not_verified(self):
        proposal = SimpleNamespace(
            action_id="open-url-1", operation="browser_open_url",
            target="https://example.com", parameters=("https://example.com",),
        )
        with patch("webbrowser.open", return_value=True), \
             patch("vice.agent.database.log_event") as log_event:
            result = execute_approved(proposal)
        self.assertEqual(result.status, ActionExecutionResult.ACCEPTED_UNVERIFIED)
        self.assertIn("did not verify", str(result))
        self.assertEqual(log_event.call_args.args[1], "unverified")

    def test_browser_close_verifies_all_runtime_resources_were_cleared(self):
        class FakeBrowser:
            def __init__(self):
                self._context = object()
                self._browser = object()
                self._page = object()
                self._network_proxy = object()
            def close(self):
                self._context = self._browser = self._page = self._network_proxy = None
        proposal = SimpleNamespace(
            action_id="close-browser-1", operation="browser_close",
            target="isolated browser session", parameters=(),
        )
        with patch("vice.agent.database.log_event"):
            result = execute_approved(proposal, browser=FakeBrowser())
        self.assertEqual(result.status, ActionExecutionResult.COMPLETED_VERIFIED)

    def test_accepted_unverified_result_is_never_reported_as_completed(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._coordinator = EmergencyStopCoordinator()
        broker._policy = Mock()
        broker._policy.emergency_stopped = False
        broker._policy._pending = {
            "action-4": SimpleNamespace(action_id="action-4", fingerprint="fingerprint")
        }
        broker._policy.approve.return_value = SimpleNamespace(generation=0)
        broker._task_step_kinds = {"action-4": "desktop_type_text"}
        broker._cancel_event = threading.Event()
        broker._persist_verified_action_result = Mock()
        result = ActionExecutionResult(
            ActionExecutionResult.ACCEPTED_UNVERIFIED,
            "Text entry was accepted but not independently verified.",
        )
        with patch("vice.supplied_ui.vice_backend.execute_approved", return_value=result):
            with self.assertRaises(ActionVerificationError):
                broker.execute_task_proposal("action-4")
        broker._persist_verified_action_result.assert_called_once()

if __name__ == "__main__":
    unittest.main()
