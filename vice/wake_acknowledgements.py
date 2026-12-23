"""Short, varied spoken acknowledgements for the VICE wake-word handoff."""

from __future__ import annotations

import random


INITIAL_GREETING = "Hello sir, I'm VICE. How can I help you today?"

WAKE_ACKNOWLEDGEMENTS = (
    "Yes boss, I'm here.",
    "Yes sir, what can I do for you?",
    "I'm listening, boss.",
    "At your service. What do you need?",
    "Hello boss. Tell me what you need.",
    "Yes sir, go ahead.",
    "I'm here. How can I help?",
    "Ready when you are, boss.",
    "Hello sir. What's on your mind?",
    "Hello boss, how's your day going?",
    "How are you doing today, sir?",
    "Yes boss. I'm listening.",
)


class WakeAcknowledgementPicker:
    """Use one startup greeting, then rotate without repeating the last response."""

    def __init__(self, chooser=None):
        self._chooser = chooser or random.choice
        self._welcomed = False
        self._last = None

    def next(self) -> str:
        if not self._welcomed:
            self._welcomed = True
            self._last = INITIAL_GREETING
            return INITIAL_GREETING
        choices = tuple(value for value in WAKE_ACKNOWLEDGEMENTS if value != self._last)
        selected = self._chooser(choices)
        self._last = selected
        return selected
