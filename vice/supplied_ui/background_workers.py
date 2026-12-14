"""Bounded background workers for non-interactive VICE UI tasks."""
from __future__ import annotations

import threading
from typing import Callable

from PySide6.QtCore import QThread, Signal


class FunctionWorker(QThread):
    """Run one blocking, read-only or bounded UI task outside the GUI thread."""

    completed = Signal(str, object)
    failed = Signal(str, str)

    def __init__(self, job_id: str, callback: Callable[[], object], parent=None):
        super().__init__(parent)
        self.job_id = str(job_id)
        self.callback = callback
        self.result = None
        self.error = None
        self._stop_requested = threading.Event()

    @property
    def stop_requested(self):
        return self._stop_requested.is_set()

    def stop(self):
        # One-shot callbacks are not forcibly interrupted. This prevents a
        # queued task from starting during shutdown; callers must join the QThread.
        self._stop_requested.set()

    def run(self):
        if self._stop_requested.is_set():
            return
        try:
            self.result = self.callback()
            if not self._stop_requested.is_set():
                self.completed.emit(self.job_id, self.result)
        except Exception as exc:
            self.error = f"{type(exc).__name__}: {exc}"
            if not self._stop_requested.is_set():
                self.failed.emit(self.job_id, self.error)


class SystemVitalsWorker(QThread):
    """Collect read-only host metrics off the GUI thread at a bounded interval."""

    sampled = Signal(object)
    failed = Signal(str)

    def __init__(self, monitor, interval_seconds: float = 2.0, parent=None):
        super().__init__(parent)
        self.monitor = monitor
        self.interval_seconds = max(0.5, min(30.0, float(interval_seconds)))
        self._stop_requested = threading.Event()
        self._failure_reported = False

    def stop(self):
        self._stop_requested.set()

    def run(self):
        while not self._stop_requested.is_set():
            try:
                sample = self.monitor.sample()
                self._failure_reported = False
                if not self._stop_requested.is_set():
                    self.sampled.emit(sample)
            except Exception as exc:
                if not self._failure_reported and not self._stop_requested.is_set():
                    self.failed.emit(f"{type(exc).__name__}: {exc}")
                self._failure_reported = True
            if self._stop_requested.wait(self.interval_seconds):
                break
