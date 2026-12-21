"""Safe incremental filtering for model-internal reasoning in streamed replies.

Ollama can return reasoning in either message.thinking or inline <think> tags.
The separate field is intentionally never forwarded by the chat adapter; this
filter handles inline tags even when their delimiters cross token boundaries.
"""
from __future__ import annotations


class ThinkStreamFilter:
    """Remove inline <think>...</think> regions without leaking partial tags."""

    _OPEN = "<think>"
    _CLOSE = "</think>"

    def __init__(self):
        self._pending = ""
        self._inside = False

    @staticmethod
    def _prefix_suffix_length(value: str, marker: str) -> int:
        """Length of the longest suffix that could be the start of marker."""
        limit = min(len(value), len(marker) - 1)
        for size in range(limit, 0, -1):
            if value[-size:].casefold() == marker[:size]:
                return size
        return 0

    def push(self, chunk: str) -> str:
        """Return only user-facing text that is safe to render immediately."""
        if not isinstance(chunk, str) or not chunk:
            return ""
        self._pending += chunk
        visible = []

        while self._pending:
            marker = self._CLOSE if self._inside else self._OPEN
            folded = self._pending.casefold()
            position = folded.find(marker)

            if position >= 0:
                if not self._inside:
                    visible.append(self._pending[:position])
                self._pending = self._pending[position + len(marker):]
                self._inside = not self._inside
                continue

            keep = self._prefix_suffix_length(self._pending, marker)
            safe_length = len(self._pending) - keep
            if safe_length:
                if not self._inside:
                    visible.append(self._pending[:safe_length])
                self._pending = self._pending[safe_length:]
            break

        return "".join(visible)

    def flush(self) -> str:
        """Flush safe trailing text; discard an unterminated reasoning region."""
        if self._inside:
            self._pending = ""
            return ""
        result = self._pending
        self._pending = ""
        return result


def strip_internal_thinking(value: str) -> str:
    """Remove complete and unterminated inline reasoning from a non-streamed reply."""
    filter_ = ThinkStreamFilter()
    visible = filter_.push(str(value or ""))
    return (visible + filter_.flush()).strip()
