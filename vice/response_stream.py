"""Safe incremental filtering for model-internal reasoning in streamed replies.

Ollama can return reasoning in either message.thinking or inline <think> tags.
The separate field is intentionally never forwarded by the chat adapter; this
filter handles inline tags even when their delimiters cross token boundaries.
"""
from __future__ import annotations


class ThinkStreamFilter:
    """Remove inline <think>...</think> regions without leaking partial tags."""

    _THINKS = ("think", "thinking", "thought")
    _OPEN_TAGS = tuple(f"<{name}>" for name in _THINKS)
    _CLOSE_TAGS = tuple(f"</{name}>" for name in _THINKS)
    _ALL_TAGS = tuple(sorted(_OPEN_TAGS + _CLOSE_TAGS, key=len, reverse=True))

    def __init__(self):
        self._pending = ""
        self._inside = False
        self._trim_after_thinking = False

    @staticmethod
    def _prefix_suffix_length(value: str, markers: tuple[str, ...]) -> int:
        """Length of the longest suffix that could begin any marker."""
        limit = min(len(value), max((len(marker) for marker in markers), default=1) - 1)
        for size in range(limit, 0, -1):
            suffix = value[-size:].casefold()
            if any(marker.startswith(suffix) for marker in markers):
                return size
        return 0

    def push(self, chunk: str) -> str:
        """Return only user-facing text that is safe to render immediately."""
        if not isinstance(chunk, str) or not chunk:
            return ""
        self._pending += chunk
        visible = []

        while self._pending:
            folded = self._pending.casefold()
            markers = self._CLOSE_TAGS if self._inside else self._ALL_TAGS
            matches = [
                (folded.find(marker), marker)
                for marker in markers
                if folded.find(marker) >= 0
            ]
            if matches:
                position, marker = min(matches, key=lambda item: item[0])
                if not self._inside and marker in self._OPEN_TAGS:
                    visible.append(self._take(self._pending[:position]))
                    self._inside = True
                elif self._inside:
                    self._inside = False
                    self._trim_after_thinking = True
                # A closing tag outside a block is a stray template delimiter;
                # drop it rather than exposing model-control markup.
                self._pending = self._pending[position + len(marker):]
                continue

            keep = self._prefix_suffix_length(self._pending, markers)
            safe_length = len(self._pending) - keep
            if safe_length:
                visible.append(self._take(self._pending[:safe_length]))
                self._pending = self._pending[safe_length:]
            break

        return "".join(visible)

    def _take(self, text: str) -> str:
        if self._inside:
            return ""
        if self._trim_after_thinking:
            text = text.lstrip()
            if text:
                self._trim_after_thinking = False
        return text

    def flush(self) -> str:
        """Flush safe trailing text; discard an unterminated reasoning region."""
        result = self._take(self._pending)
        self._pending = ""
        self._inside = False
        self._trim_after_thinking = False
        return result


def strip_internal_thinking(value: str) -> str:
    """Remove complete and unterminated inline reasoning from a non-streamed reply."""
    filter_ = ThinkStreamFilter()
    visible = filter_.push(str(value or ""))
    return (visible + filter_.flush()).strip()
