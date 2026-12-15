from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class WorkerThreadAffinityContractTests(unittest.TestCase):
    def test_worker_results_are_dispatched_through_bound_gui_slots(self):
        source = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        self.assertIn("worker.dispatch_completed.connect(self._dispatch_inference_completed)", source)
        self.assertIn("worker.dispatch_failed.connect(self._dispatch_inference_failed)", source)
        self.assertIn("worker.finished.connect(self._on_inference_worker_finished)", source)
        self.assertIn("self.speech_worker.error.connect(self._on_speech_capture_error)", source)
        self.assertIn("worker.error.connect(self._on_chat_dictation_error)", source)
        self.assertIn("worker.finished.connect(self._on_wakeword_worker_finished)", source)
        self.assertNotRegex(
            source,
            re.compile(r"(?:completed|failed|error|finished)\.connect\(\s*lambda"),
        )

    def test_all_inference_workers_are_tracked_and_joined_on_shutdown(self):
        source = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        self.assertIn("self._inference_workers = set()", source)
        self.assertIn("self._inference_workers.add(worker)", source)
        self.assertIn("for worker in tuple(self._inference_workers):", source)
        self.assertIn('self._stop_and_wait_for_worker(worker, "model inference", 10000)', source)
        self.assertIn("self._inference_workers.discard(worker)", source)


if __name__ == "__main__":
    unittest.main()
