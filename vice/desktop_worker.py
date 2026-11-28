"""Cancellable worker for approved Windows desktop keyboard actions."""
import threading
from concurrent.futures import ThreadPoolExecutor


class DesktopActionWorker:
    """Runs one approved desktop action off the Tk UI thread.

    Cancellation interrupts focus waiting, but cannot retract keystrokes already
    delivered to Windows.
    """
    def __init__(self, max_workers=1):
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="vice-desktop")
        self._lock = threading.RLock()
        self._cancel_event = threading.Event()
        self._closed = False
        self._future = None

    @property
    def cancel_event(self):
        return self._cancel_event

    def submit(self, fn, *args, **kwargs):
        with self._lock:
            if self._closed:
                raise RuntimeError("Desktop action worker is shutting down.")
            if self._future is not None and not self._future.done():
                raise RuntimeError("A desktop keyboard action is already running.")
            self._cancel_event.clear()
            self._future = self._executor.submit(fn, *args, cancel_event=self._cancel_event, **kwargs)
            return self._future

    def cancel(self):
        self._cancel_event.set()
        with self._lock:
            if self._future is not None:
                self._future.cancel()

    def shutdown(self):
        with self._lock:
            self._closed = True
        self.cancel()
        self._executor.shutdown(wait=False, cancel_futures=True)
