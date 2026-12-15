"""Shared, generation-based cancellation state for VICE desktop work.

A stop invalidates every operation snapshot and sets its event. Resume creates
a new generation/event; it never clears an event held by an older operation.
"""
from __future__ import annotations

from dataclasses import dataclass
import threading


@dataclass(frozen=True)
class CancellationSnapshot:
    generation: int
    event: threading.Event


class EmergencyStopCoordinator:
    """Thread-safe process-local Emergency Stop boundary shared by VICE services."""

    def __init__(self):
        self._lock = threading.RLock()
        self._generation = 0
        self._stopped = False
        self._event = threading.Event()

    @property
    def stopped(self) -> bool:
        with self._lock:
            return self._stopped

    @property
    def generation(self) -> int:
        with self._lock:
            return self._generation

    def snapshot(self) -> CancellationSnapshot:
        with self._lock:
            return CancellationSnapshot(self._generation, self._event)

    def is_cancelled(self, snapshot: CancellationSnapshot) -> bool:
        if snapshot is None:
            return self.stopped
        with self._lock:
            return (
                self._stopped
                or snapshot.generation != self._generation
                or snapshot.event.is_set()
            )

    def require_running(self, snapshot: CancellationSnapshot | None = None) -> None:
        if self.stopped or (snapshot is not None and self.is_cancelled(snapshot)):
            raise PermissionError("VICE Emergency Stop is active; this operation is cancelled.")

    def stop(self) -> int:
        with self._lock:
            if not self._stopped:
                self._stopped = True
                self._generation += 1
                self._event.set()
            return self._generation

    def resume(self) -> int:
        with self._lock:
            if self._stopped:
                self._stopped = False
                self._generation += 1
                self._event = threading.Event()
            return self._generation


_default_coordinator = EmergencyStopCoordinator()


def get_default_emergency_stop_coordinator() -> EmergencyStopCoordinator:
    """Return the process default for services created outside the supplied UI."""
    return _default_coordinator
