import unittest

from vice.supplied_ui.browser_ui_service import BrowserTaskWorker
from vice.supplied_ui.document_ui_service import DocumentTaskWorker


class GamingWorkerBusyStateTests(unittest.TestCase):
    def test_browser_worker_exposes_active_operation_state(self):
        worker = BrowserTaskWorker()
        self.assertFalse(worker.busy)
        worker._busy.set()
        self.assertTrue(worker.busy)
        worker._busy.clear()
        worker._queue.put(("queued", "inspect", {}, 0))
        self.assertTrue(worker.busy)
        worker._queue.get_nowait()

    def test_document_worker_exposes_active_operation_state(self):
        worker = DocumentTaskWorker()
        self.assertFalse(worker.busy)
        worker._busy.set()
        self.assertTrue(worker.busy)
        worker._busy.clear()
        worker._queue.put(("queued", "analyze", {}, 0))
        self.assertTrue(worker.busy)
        worker._queue.get_nowait()


if __name__ == "__main__":
    unittest.main()
