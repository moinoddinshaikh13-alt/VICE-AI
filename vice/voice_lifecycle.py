"""Validated lifecycle state for VICE's local audio devices."""

from threading import RLock


class VoiceLifecycle:
    """Small fail-closed state machine for microphone and speech-output ownership."""

    STATES = frozenset({
        "OFF", "STARTING", "READY", "LISTENING", "SPEAKING",
        "INTERRUPTED", "ERROR", "STOPPING",
    })

    TRANSITIONS = {
        "OFF": {"STARTING", "READY", "SPEAKING", "STOPPING"},
        "STARTING": {"READY", "LISTENING", "INTERRUPTED", "ERROR", "OFF", "STOPPING"},
        "READY": {"STARTING", "LISTENING", "SPEAKING", "ERROR", "OFF", "STOPPING"},
        "LISTENING": {"READY", "ERROR", "INTERRUPTED", "STOPPING"},
        "SPEAKING": {"READY", "INTERRUPTED", "LISTENING", "ERROR", "STOPPING"},
        "INTERRUPTED": {"READY", "LISTENING", "STARTING", "ERROR", "STOPPING"},
        "ERROR": {"STARTING", "READY", "OFF", "STOPPING"},
        "STOPPING": {"OFF", "READY"},
    }

    def __init__(self, initial_state="READY"):
        state = str(initial_state or "").upper()
        if state not in self.STATES:
            raise ValueError("Unknown VICE voice lifecycle state.")
        self._state = state
        self._lock = RLock()

    @property
    def state(self):
        with self._lock:
            return self._state

    def transition(self, target):
        """Change state only when the transition is explicitly supported."""
        value = str(target or "").upper()
        if value not in self.STATES:
            return False
        with self._lock:
            if value == self._state:
                return True
            if value not in self.TRANSITIONS[self._state]:
                return False
            self._state = value
            return True
