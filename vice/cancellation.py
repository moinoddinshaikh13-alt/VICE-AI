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


class ExecutionCancellationToken:
    """Cancellation view that atomically gates the start of external side effects."""

    def __init__(self, coordinator: "EmergencyStopCoordinator", snapshot: CancellationSnapshot):
        self._coordinator = coordinator
        self._snapshot = snapshot

    def is_set(self) -> bool:
        return self._coordinator.is_cancelled(self._snapshot)

    def mark_side_effect_started(self) -> None:
        """Linearize action start against Emergency Stop; raise if stop won the race."""
        self._coordinator.mark_side_effect_started(self._snapshot)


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

    def execution_token(
        self, generation: int | None = None
    ) -> ExecutionCancellationToken:
        """Create a token bound to the generation that authorized the operation.

        A stop followed by resume must not revive a proposal from an older
        generation, even if the token is created after the resume.
        """
        with self._lock:
            authorized_generation = self._generation if generation is None else int(generation)
            snapshot = CancellationSnapshot(authorized_generation, self._event)
        return ExecutionCancellationToken(self, snapshot)

    def mark_side_effect_started(self, snapshot: CancellationSnapshot) -> None:
        """Atomically authorize the side-effect start only while this generation runs."""
        with self._lock:
            if (
                self._stopped
                or snapshot.generation != self._generation
                or snapshot.event.is_set()
            ):
                raise InterruptedError("Action cancelled by VICE Emergency Stop.")

    def require_running(self, snapshot: CancellationSnapshot | None = None):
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
