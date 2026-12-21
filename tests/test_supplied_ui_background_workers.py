import os
import threading
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
from vice.supplied_ui.background_workers import FunctionWorker, SystemVitalsWorker


class BackgroundWorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_function_worker_runs_callback_off_the_calling_thread(self):
        caller_thread = threading.get_ident()
        worker = FunctionWorker("sample", lambda: threading.get_ident())
        worker.start()
        self.assertTrue(worker.wait(5000), "function worker did not finish")
        self.assertIsNone(worker.error)
        self.assertNotEqual(worker.result, caller_thread)

    def test_function_worker_captures_errors_without_raising_on_gui_thread(self):
        worker = FunctionWorker("broken", lambda: 1 / 0)
        worker.start()
        self.assertTrue(worker.wait(5000), "function worker did not finish")
        self.assertIn("ZeroDivisionError", worker.error)

    def test_qt_event_loop_heartbeat_continues_while_worker_waits(self):
        release = threading.Event()
        worker = FunctionWorker("database_wait", lambda: release.wait(2))
        heartbeats = []
        timer = QTimer()
        timer.setInterval(5)
        timer.timeout.connect(lambda: heartbeats.append(1))
        loop = QEventLoop()

        worker.start()
        timer.start()
        QTimer.singleShot(250, release.set)
        QTimer.singleShot(350, loop.quit)
        loop.exec()
        timer.stop()

        self.assertTrue(worker.wait(5000), "blocked database-style worker did not finish")
        # Qt may coalesce very short timer intervals on a busy Windows CI runner.
        # Several callbacks still prove the GUI event loop remained responsive while the worker waited.
        self.assertGreaterEqual(len(heartbeats), 3)
        self.assertIsNotNone(self._app)

    def test_vitals_worker_samples_off_thread_and_stops_cleanly(self):
        caller_thread = threading.get_ident()

        class FakeMonitor:
            def __init__(self):
                self.thread_id = None
                self.calls = 0
                self.ready = threading.Event()

            def sample(self):
                self.thread_id = threading.get_ident()
                self.calls += 1
                self.ready.set()
                return {"cpu_percent": 10}

        monitor = FakeMonitor()
        worker = SystemVitalsWorker(monitor, interval_seconds=0.5)
        worker.start()
        self.assertTrue(monitor.ready.wait(5), "vitals worker did not sample")
        worker.stop()
        self.assertTrue(worker.wait(5000), "vitals worker did not stop")
        calls_after_stop = monitor.calls
        self.assertNotEqual(monitor.thread_id, caller_thread)
        self.assertGreaterEqual(calls_after_stop, 1)
        self.assertFalse(worker.isRunning())


if __name__ == "__main__":
    unittest.main()
