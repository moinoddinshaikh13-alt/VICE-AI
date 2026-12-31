import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from vice.supplied_ui.browser_ui_service import BrowserTaskWorker


class BrowserTaskWorkerLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_service_is_created_used_and_shutdown_on_the_browser_worker_thread(self):
        completed = threading.Event()
        caller_thread = threading.get_ident()
        observations = {}

        class FakeService:
            def __init__(self, coordinator, planner_client=None):
                observations["created_thread"] = threading.get_ident()
                self.policy = SimpleNamespace(emergency_stopped=False)
                self.browser = None

            def status(self):
                observations["operation_thread"] = threading.get_ident()
                return {"open": False, "bridge_connected": False, "tabs": []}

            def shutdown(self):
                observations["shutdown_thread"] = threading.get_ident()

        worker = BrowserTaskWorker()
        worker.completed.connect(lambda *_args: completed.set(), Qt.ConnectionType.DirectConnection)
        try:
            with patch(
                "vice.supplied_ui.browser_ui_service.BrowserWorkspaceService",
                FakeService,
            ):
                worker.start()
                worker.submit("status-check", "status")
                self.assertTrue(completed.wait(5), "browser status request did not complete")
                worker.stop()
                self.assertTrue(worker.wait(5000), "browser worker did not stop cleanly")
        finally:
            if worker.isRunning():
                worker.stop()
                worker.wait(5000)

        self.assertNotEqual(observations["created_thread"], caller_thread)
        self.assertEqual(observations["created_thread"], observations["operation_thread"])
        self.assertEqual(observations["created_thread"], observations["shutdown_thread"])
        self.assertFalse(worker.isRunning())
        self.assertIsNotNone(self._app)


    def test_service_startup_failure_fails_queued_requests_and_closes_submission(self):
        failed = threading.Event()
        errors = []

        worker = BrowserTaskWorker()
        worker.failed.connect(
            lambda request_id, message: (
                errors.append((request_id, message)), failed.set()
            ),
            Qt.ConnectionType.DirectConnection,
        )
        worker.submit("queued-before-start", "status")
        try:
            with patch(
                "vice.supplied_ui.browser_ui_service.BrowserWorkspaceService",
                side_effect=RuntimeError("database unavailable"),
            ):
                worker.start()
                self.assertTrue(
                    failed.wait(5),
                    "browser worker did not report its service startup failure",
                )
                self.assertTrue(
                    worker.wait(5000),
                    "browser worker did not exit after service startup failure",
                )
        finally:
            if worker.isRunning():
                worker.stop()
                worker.wait(5000)

        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0][0], "queued-before-start")
        self.assertIn("database unavailable", errors[0][1])
        with self.assertRaisesRegex(RuntimeError, "stopping"):
            worker.submit("late-request", "status")

    def test_worker_reports_service_errors_and_still_shuts_down_cleanly(self):
        failed = threading.Event()
        observations = {}

        class FakeService:
            def __init__(self, coordinator, planner_client=None):
                observations["created"] = threading.get_ident()
                self.policy = SimpleNamespace(emergency_stopped=False)
                self.browser = None

            def status(self):
                raise RuntimeError("controlled browser test failure")

            def shutdown(self):
                observations["shutdown"] = threading.get_ident()

        worker = BrowserTaskWorker()
        worker.failed.connect(lambda *_args: failed.set(), Qt.ConnectionType.DirectConnection)
        try:
            with patch(
                "vice.supplied_ui.browser_ui_service.BrowserWorkspaceService",
                FakeService,
            ):
                worker.start()
                worker.submit("failing-status", "status")
                self.assertTrue(failed.wait(5), "browser worker did not report the failure")
                worker.stop()
                self.assertTrue(worker.wait(5000), "browser worker did not stop after failure")
        finally:
            if worker.isRunning():
                worker.stop()
                worker.wait(5000)

        self.assertEqual(observations["created"], observations["shutdown"])
        self.assertFalse(worker.isRunning())
        self.assertIsNotNone(self._app)


if __name__ == "__main__":
    unittest.main()
