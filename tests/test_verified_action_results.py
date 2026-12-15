import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from vice.supplied_ui.vice_backend import WindowsActionBroker


class VerifiedActionResultTests(unittest.TestCase):
    def test_empty_executor_result_is_not_reported_as_completed(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock()
        broker._policy.emergency_stopped = False
        broker._policy._pending = {
            "action-1": SimpleNamespace(action_id="action-1", fingerprint="fingerprint")
        }
        broker._policy.approve.return_value = object()
        broker._task_step_kinds = {"action-1": "open_app"}
        broker._cancel_event = threading.Event()

        with patch("vice.supplied_ui.vice_backend.execute_approved", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "cannot confirm completion"):
                broker.execute_task_proposal("action-1")

        self.assertNotIn("action-1", broker._task_step_kinds)

    def test_empty_search_result_is_a_verified_no_matches_result(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock()
        broker._policy.emergency_stopped = False
        broker._policy._pending = {
            "action-search": SimpleNamespace(action_id="action-search", fingerprint="fingerprint")
        }
        broker._policy.approve.return_value = object()
        broker._task_step_kinds = {"action-search": "search_files"}
        broker._cancel_event = threading.Event()

        with patch("vice.supplied_ui.vice_backend.execute_approved", return_value=[]):
            result = broker.execute_task_proposal("action-search")

        self.assertIn("completed and found no matching items", result)

    def test_empty_non_search_collection_is_not_reported_as_completed(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock()
        broker._policy.emergency_stopped = False
        broker._policy._pending = {
            "action-open": SimpleNamespace(action_id="action-open", fingerprint="fingerprint")
        }
        broker._policy.approve.return_value = object()
        broker._task_step_kinds = {"action-open": "open_app"}
        broker._cancel_event = threading.Event()

        with patch("vice.supplied_ui.vice_backend.execute_approved", return_value=[]):
            with self.assertRaisesRegex(RuntimeError, "cannot confirm completion"):
                broker.execute_task_proposal("action-open")

        self.assertNotIn("action-open", broker._task_step_kinds)

    def test_executor_exception_is_propagated_for_failure_reporting(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock()
        broker._policy.emergency_stopped = False
        broker._policy._pending = {
            "action-2": SimpleNamespace(action_id="action-2", fingerprint="fingerprint")
        }
        broker._policy.approve.return_value = object()
        broker._task_step_kinds = {"action-2": "open_app"}
        broker._cancel_event = threading.Event()

        with patch(
            "vice.supplied_ui.vice_backend.execute_approved",
            side_effect=OSError("window could not be verified"),
        ):
            with self.assertRaisesRegex(OSError, "could not be verified"):
                broker.execute_task_proposal("action-2")

        self.assertNotIn("action-2", broker._task_step_kinds)


if __name__ == "__main__":
    unittest.main()
