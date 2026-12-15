"""Exclusive in-process ownership for VICE's Windows microphone capture.

Wake-word detection, Voice push-to-talk and Chat dictation all use the same
PortAudio/Core Audio input endpoint. This coordinator prevents overlapping
capture streams and makes waiting cancellable.
"""
from __future__ import annotations

import threading
import time


class MicrophoneCaptureCoordinator:
    def __init__(self):
        self._capture_lock = threading.Lock()
        self._state_lock = threading.RLock()
        self._owner: str | None = None

    @property
    def owner(self) -> str | None:
        with self._state_lock:
            return self._owner

    def acquire(
        self,
        owner: str,
        *,
        cancel_event: threading.Event | None = None,
        timeout_seconds: float | None = None,
    ) -> bool:
        name = str(owner or "").strip()
        if not name:
            raise ValueError("A microphone capture owner name is required.")
        deadline = None
        if timeout_seconds is not None:
            deadline = time.monotonic() + max(0.0, float(timeout_seconds))

        while True:
            if cancel_event is not None and cancel_event.is_set():
                return False
            wait = 0.1
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return False
                wait = min(wait, remaining)
            if self._capture_lock.acquire(timeout=wait):
                with self._state_lock:
                    if cancel_event is not None and cancel_event.is_set():
                        self._capture_lock.release()
                        return False
                    self._owner = name
                return True

    def release(self, owner: str) -> None:
        name = str(owner or "").strip()
        with self._state_lock:
            if self._owner != name:
                raise RuntimeError(
                    f"Microphone capture is owned by {self._owner!r}, not {name!r}."
                )
            self._owner = None
            self._capture_lock.release()


_microphone_capture = MicrophoneCaptureCoordinator()


def acquire_microphone_capture(
    owner: str,
    *,
    cancel_event: threading.Event | None = None,
    timeout_seconds: float | None = None,
) -> bool:
    return _microphone_capture.acquire(
        owner, cancel_event=cancel_event, timeout_seconds=timeout_seconds
    )


def release_microphone_capture(owner: str) -> None:
    _microphone_capture.release(owner)


def current_microphone_capture_owner() -> str | None:
    return _microphone_capture.owner
