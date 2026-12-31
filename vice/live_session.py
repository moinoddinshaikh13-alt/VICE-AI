"""Balanced Live Mode session policy and lifecycle coordinator.

This module deliberately does not own audio devices or execute actions. It
coordinates one live conversation over VICE's existing capture/ASR/backend/TTS
components. The caller remains responsible for microphone handoff and dispatch.
"""
from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass
from typing import Callable

LIVE_STATES = frozenset({
    "STANDBY", "ACTIVATING", "LISTENING", "TRANSCRIBING", "INTENT_CHECK",
    "THINKING", "SPEAKING", "INTERRUPTED", "SLEEPING", "ERROR",
})
_TRANSITIONS = {
    "STANDBY": {"ACTIVATING", "ERROR"},
    "ACTIVATING": {"LISTENING", "STANDBY", "ERROR"},
    "LISTENING": {"TRANSCRIBING", "SLEEPING", "ERROR"},
    "TRANSCRIBING": {"INTENT_CHECK", "LISTENING", "ERROR", "SLEEPING"},
    "INTENT_CHECK": {"THINKING", "LISTENING", "SLEEPING", "ERROR"},
    "THINKING": {"SPEAKING", "LISTENING", "INTERRUPTED", "SLEEPING", "ERROR"},
    "SPEAKING": {"LISTENING", "INTERRUPTED", "SLEEPING", "ERROR"},
    "INTERRUPTED": {"LISTENING", "SLEEPING", "ERROR"},
    "SLEEPING": {"STANDBY", "ERROR"},
    "ERROR": {"STANDBY", "ACTIVATING"},
}
_SLEEP_PATTERNS = (
    r"^(?:go to sleep|sleep|stop listening|end live mode|close live session)[,.! ]*(?:vice)?$",
    r"^(?:thanks|thank you),? (?:that's all|thats all)[,.! ]*(?:vice)?$",
)
_DIRECT_PREFIX = re.compile(
    r"^(?:hey\s+)?vice\b[\s,:-]*(.*)$", re.IGNORECASE
)
_DIRECT_VERBS = re.compile(
    r"^(?:please\s+)?(?:open|close|launch|start|stop|search|find|show|tell|explain|"
    r"summarize|calculate|check|set|switch|enable|disable|create|write|read|"
    r"play|pause|resume|send|save|delete|move|copy|install|uninstall|remind)\b",
    re.IGNORECASE,
)
_QUESTION_START = re.compile(
    r"^(?:what|why|how|when|where|who|which|can you|could you|would you|"
    r"do you|is there|are there|tell me)\b",
    re.IGNORECASE,
)
_FOLLOW_UP = re.compile(
    r"^(?:and\s+)?(?:then|also|what about|how about|why|when|where|"
    r"do that|do it|go ahead|yes|yeah|no|cancel it|close it|open it|"
    r"make it|change it|continue|next|the same)\b",
    re.IGNORECASE,
)
_CASUAL_SHORT_TURNS = frozenset({
    "hi", "hello", "hey", "thanks", "thank you", "okay", "ok", "wow",
    "nice", "cool", "great", "sure", "yep", "yeah", "yes", "no", "nope",
})


@dataclass(frozen=True)
class LiveIntent:
    kind: str
    text: str
    reason: str


def classify_live_intent(text: str, *, has_context: bool = False) -> LiveIntent:
    """Cheap fail-closed first stage; never returns executable action data."""
    value = " ".join(str(text or "").strip().split())
    if not value:
        return LiveIntent("UNCERTAIN", "", "empty")
    if len(value) < 2 or value.casefold() in {"um", "uh", "hmm", "noise"}:
        return LiveIntent("BACKGROUND", value, "empty/noise-like utterance")
    if any(re.fullmatch(pattern, value, re.IGNORECASE) for pattern in _SLEEP_PATTERNS):
        return LiveIntent("SLEEP", value, "explicit session close")
    addressed = _DIRECT_PREFIX.match(value)
    if addressed:
        remainder = addressed.group(1).strip()
        if not remainder:
            return LiveIntent("UNCERTAIN", value, "wake phrase without a request")
        return LiveIntent("DIRECT_REQUEST", remainder, "explicit VICE address")
    if _FOLLOW_UP.match(value):
        if has_context:
            return LiveIntent("FOLLOW_UP", value, "contextual follow-up")
        if value.casefold() in _CASUAL_SHORT_TURNS:
            return LiveIntent("CONVERSATION", value, "short social turn in active VICE session")
        # Pronoun-based commands such as "close it" have no safe target
        # without a live conversational referent. Do not promote them to
        # standalone commands merely because they begin with a verb.
        return LiveIntent("BACKGROUND", value, "follow-up without active context")
    if value.casefold() in _CASUAL_SHORT_TURNS:
        return LiveIntent("CONVERSATION", value, "short social turn in active VICE session")
    if _DIRECT_VERBS.match(value) or _QUESTION_START.match(value):
        return LiveIntent("DIRECT_REQUEST", value, "clear request or question")
    if value.endswith("?") and len(value.split()) >= 3:
        return LiveIntent("DIRECT_REQUEST", value, "direct question")
    # The wake word has already opened an explicit, bounded VICE conversation.
    # Treat substantive natural-language turns as conversation rather than
    # silently discarding every statement that is not an imperative/question.
    # This classification never authorizes a tool: the shared broker still
    # decides whether the utterance is an action request and PolicyBroker
    # remains the sole authorization boundary.
    if len(value.split()) >= 2:
        return LiveIntent("CONVERSATION", value, "substantive utterance in active VICE session")
    return LiveIntent("BACKGROUND", value, "too short to establish a conversational turn")


class BalancedLiveSession:
    """Thread-safe state and generation guard for one bounded live session.

    No timers, audio streams, Qt objects or network calls are created here.
    A UI/controller drives transitions and schedules the idle deadline. This
    keeps tests deterministic and preserves existing component ownership.
    """

    def __init__(self, *, idle_timeout_seconds: float = 25.0,
                 clock: Callable[[], float] = time.monotonic):
        timeout = float(idle_timeout_seconds)
        if not 5.0 <= timeout <= 300.0:
            raise ValueError("Live session idle timeout must be between 5 and 300 seconds.")
        self.idle_timeout_seconds = timeout
        self._clock = clock
        self._lock = threading.RLock()
        self._state = "STANDBY"
        self._generation = 0
        self._last_activity = None
        self._has_context = False
        self._last_intent = None
        self._cancel = threading.Event()

    @property
    def state(self):
        with self._lock:
            return self._state

    @property
    def generation(self):
        with self._lock:
            return self._generation

    @property
    def cancel_event(self):
        return self._cancel

    @property
    def has_context(self):
        with self._lock:
            return self._has_context

    def transition(self, target: str) -> bool:
        value = str(target or "").upper()
        with self._lock:
            if value not in LIVE_STATES:
                return False
            if value == self._state:
                return True
            if value not in _TRANSITIONS[self._state]:
                return False
            self._state = value
            return True

    def activate(self) -> int:
        with self._lock:
            if self._state not in {"STANDBY", "ERROR"}:
                raise RuntimeError(f"Cannot activate Live Mode from {self._state}.")
            self._generation += 1
            self._cancel = threading.Event()
            self._has_context = False
            self._last_intent = None
            self._last_activity = self._clock()
            self._state = "ACTIVATING"
            return self._generation

    def listening(self, generation: int) -> bool:
        with self._lock:
            if generation != self._generation or self._cancel.is_set():
                return False
            if self._state not in {"ACTIVATING", "TRANSCRIBING", "INTENT_CHECK",
                                   "THINKING", "SPEAKING", "INTERRUPTED"}:
                return False
            self._state = "LISTENING"
            self._last_activity = self._clock()
            return True

    def begin_transcription(self, generation: int) -> bool:
        return self._set_for_generation(generation, "LISTENING", "TRANSCRIBING")

    def classify(self, generation: int, transcript: str) -> LiveIntent:
        with self._lock:
            if generation != self._generation or self._cancel.is_set():
                return LiveIntent("UNCERTAIN", "", "stale or cancelled session")
            if self._state != "TRANSCRIBING":
                return LiveIntent("UNCERTAIN", "", "unexpected session state")
            self._state = "INTENT_CHECK"
            intent = classify_live_intent(transcript, has_context=self._has_context)
            self._last_intent = intent
            self._last_activity = self._clock()
            if intent.kind == "SLEEP":
                self._state = "SLEEPING"
                self._cancel.set()
            elif intent.kind in {"BACKGROUND", "UNCERTAIN"}:
                self._state = "LISTENING"
            return intent

    def begin_response(self, generation: int, intent: LiveIntent) -> bool:
        if intent.kind not in {"DIRECT_REQUEST", "FOLLOW_UP", "CONVERSATION"}:
            return False
        with self._lock:
            if generation != self._generation or self._cancel.is_set():
                return False
            if self._state != "INTENT_CHECK" or intent is not self._last_intent:
                return False
            self._state = "THINKING"
            self._has_context = True
            self._last_activity = self._clock()
            return True

    def speaking(self, generation: int) -> bool:
        return self._set_for_generation(generation, "THINKING", "SPEAKING")

    def interrupt(self, generation: int) -> int | None:
        with self._lock:
            if generation != self._generation or self._state not in {"THINKING", "SPEAKING"}:
                return None
            self._cancel.set()
            self._generation += 1
            self._cancel = threading.Event()
            self._state = "INTERRUPTED"
            self._last_activity = self._clock()
            return self._generation

    def touch(self, generation: int) -> bool:
        with self._lock:
            if generation != self._generation or self._cancel.is_set():
                return False
            self._last_activity = self._clock()
            return True

    def idle_expired(self, generation: int) -> bool:
        with self._lock:
            return bool(
                generation == self._generation
                and self._state not in {"STANDBY", "SLEEPING", "ERROR"}
                and self._last_activity is not None
                and self._clock() - self._last_activity >= self.idle_timeout_seconds
            )

    def sleep(self, generation: int | None = None) -> bool:
        with self._lock:
            if generation is not None and generation != self._generation:
                return False
            if self._state in {"STANDBY", "SLEEPING"}:
                return True
            self._cancel.set()
            self._generation += 1
            self._state = "SLEEPING"
            return True

    def standby(self, generation: int | None = None) -> bool:
        with self._lock:
            if generation is not None and generation != self._generation:
                return False
            if self._state not in {"SLEEPING", "ERROR", "ACTIVATING"}:
                return False
            self._state = "STANDBY"
            self._has_context = False
            self._last_intent = None
            self._last_activity = None
            return True

    def fail(self, generation: int) -> bool:
        with self._lock:
            if generation != self._generation:
                return False
            self._cancel.set()
            self._generation += 1
            self._state = "ERROR"
            self._has_context = False
            return True

    def is_current(self, generation: int) -> bool:
        with self._lock:
            return generation == self._generation and not self._cancel.is_set()

    def _set_for_generation(self, generation: int, expected: str, target: str) -> bool:
        with self._lock:
            if generation != self._generation or self._cancel.is_set() or self._state != expected:
                return False
            self._state = target
            self._last_activity = self._clock()
            return True
