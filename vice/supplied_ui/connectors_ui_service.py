"""Single-worker connector adapter for the supplied VICE UI."""
from __future__ import annotations

import queue
import threading

from PySide6.QtCore import QThread, Signal

from vice.connectors import ConnectorWorkspaceService


_ALLOWED_CONNECTOR_OPERATIONS = frozenset({
    "status", "configure_client", "begin_auth", "finish_auth", "cancel_auth",
    "disconnect", "gmail_unread", "gmail_summarize_unread", "calendar_events", "calendar_freebusy", "drive_search", "drive_analyze",
    "drive_read", "propose_write", "approve_write", "reject_write",
    "emergency_stop", "resume",
})


class ConnectorTaskWorker(QThread):
    completed = Signal(str, object)
    failed = Signal(str, str)

    def __init__(self, parent=None, service_factory=None):
        super().__init__(parent)
        self._queue = queue.Queue()
        self._service_factory = service_factory or ConnectorWorkspaceService
        self._service = None
        self._stopping = threading.Event()
        self._cancel_current = threading.Event()
        self._emergency_stop_requested = threading.Event()
        self._busy = threading.Event()

    def submit(self, request_id, operation, **kwargs):
        if self._stopping.is_set():
            raise RuntimeError("Connector worker is stopping.")
        selected = str(operation)
        if selected not in _ALLOWED_CONNECTOR_OPERATIONS:
            raise ValueError("Unsupported connector worker operation.")
        if self._emergency_stop_requested.is_set() and selected not in {"emergency_stop", "resume", "cancel_auth"}:
            raise PermissionError("Connector operations are paused by VICE Emergency Stop.")
        self._queue.put((str(request_id), selected, kwargs))

    def cancel_current(self):
        if not self._busy.is_set():
            return False
        self._cancel_current.set()
        return True

    def emergency_stop(self):
        self._emergency_stop_requested.set()
        self._cancel_current.set()
        self._queue.put(("connector-emergency-stop", "emergency_stop", {}))

    def resume_actions(self):
        self._queue.put(("connector-resume", "resume", {}))

    def run(self):
        self._service = self._service_factory()
        try:
            while not self._stopping.is_set():
                try:
                    item = self._queue.get(timeout=0.1)
                except queue.Empty:
                    continue
                if item is None:
                    break
                request_id, operation, kwargs = item
                self._busy.set()
                try:
                    if operation == "emergency_stop":
                        result = self._service.emergency_stop()
                        self.completed.emit(request_id, result)
                        continue
                    if operation == "resume":
                        result = self._service.resume()
                        self._emergency_stop_requested.clear()
                        self._cancel_current.clear()
                        self.completed.emit(request_id, result)
                        continue
                    if self._emergency_stop_requested.is_set():
                        raise PermissionError("Connector operations are paused by VICE Emergency Stop.")
                    if operation in {"finish_auth", "approve_write", "gmail_summarize_unread", "drive_analyze"}:
                        kwargs.setdefault("cancel_event", self._cancel_current)
                    method = getattr(self._service, operation, None)
                    if method is None or operation.startswith("_"):
                        raise ValueError("Unsupported connector operation.")
                    result = method(**kwargs)
                    if self._cancel_current.is_set() and operation == "finish_auth":
                        raise InterruptedError("Google sign-in was cancelled by VICE.")
                    if self._cancel_current.is_set() and operation == "approve_write":
                        raise InterruptedError(
                            "Emergency Stop arrived during the provider request. Check the provider before retrying; the change may have completed."
                        )
                    if self._cancel_current.is_set() and operation in {"gmail_summarize_unread", "drive_analyze"}:
                        raise InterruptedError("Connector document analysis was cancelled by VICE.")
                    if self._emergency_stop_requested.is_set():
                        if operation == "begin_auth":
                            self._service.cancel_auth(kwargs.get("provider", ""))
                        raise PermissionError("Connector result suppressed by VICE Emergency Stop.")
                    self.completed.emit(request_id, result)
                except Exception as exc:
                    self.failed.emit(request_id, f"{type(exc).__name__}: {exc}")
                finally:
                    self._busy.clear()
                    if operation in {"finish_auth", "approve_write", "gmail_summarize_unread", "drive_analyze"}:
                        self._cancel_current.clear()
        finally:
            if self._service is not None:
                try:
                    self._service.emergency_stop()
                except Exception:
                    pass
                self._service = None

    def stop(self):
        self._stopping.set()
        self._cancel_current.set()
        self._queue.put(None)
