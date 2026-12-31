"""Safe incremental filtering for model-internal reasoning in streamed replies.

Ollama can return reasoning in either message.thinking or inline <think> tags.
The separate field is intentionally never forwarded by the chat adapter; this
filter handles inline tags even when their delimiters cross token boundaries.
"""
from __future__ import annotations

import re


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
                else:
                    # A closing tag outside a block is stray template markup.
                    visible.append(self._take(self._pending[:position]))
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


class EchoFilter:
    """Suppress copied VICE tool-protocol lines without hiding ordinary prose."""

    _STARTS = ("[called ", "Tool use: ", "Tool result: ")
    _LINE = re.compile(
        r"^[ \t]*(?:\[called [\w.-]+(?: [^\n]*)?\]|Tool (?:use|result): [^\n]*)[ \t]*$"
    )

    def __init__(self):
        self._buffer = ""
        self._held_prefix = False
        self._line_has_visible_text = False

    @classmethod
    def _echo_at(cls, line: str, open_line: bool) -> int:
        called = line.find("[called ")
        if called >= 0:
            return called
        stripped = line.lstrip(" \t")
        leading = len(line) - len(stripped)
        if any(stripped.startswith(start) for start in cls._STARTS[1:]):
            return leading
        if open_line:
            for start in cls._STARTS:
                for size in range(min(len(start) - 1, len(line)), 0, -1):
                    tail = line[-size:]
                    if start.startswith(tail):
                        position = len(line) - size
                        if start == "[called " or not line[:position].strip():
                            return position
        return -1

    def push(self, text: str) -> str:
        """Filter complete or potentially echoed protocol lines incrementally."""
        if not isinstance(text, str) or not text:
            return ""
        self._buffer += text
        output = []
        while True:
            newline = self._buffer.find("\n")
            line = self._buffer if newline < 0 else self._buffer[:newline]
            at = self._echo_at(line, newline < 0)
            if at < 0 and newline < 0:
                self._held_prefix = False
                at = len(line.rstrip(" \t"))
            if at < 0:
                self._held_prefix = False
                output.append(line + "\n")
                self._line_has_visible_text = False
                self._buffer = self._buffer[newline + 1:]
                continue

            prefix_end = len(line[:at].rstrip(" \t"))
            output.append(line[:prefix_end])
            if prefix_end and line[:prefix_end].strip():
                self._line_has_visible_text = True
            if newline < 0:
                self._held_prefix = self._held_prefix or bool(prefix_end)
                self._buffer = line[prefix_end:]
                return "".join(output)

            held = line[prefix_end:]
            echo_offset = max(0, at - prefix_end)
            if not self._LINE.fullmatch(held[echo_offset:]):
                output.append(held + "\n")
            elif prefix_end or self._held_prefix or self._line_has_visible_text:
                output.append("\n")
            self._held_prefix = False
            self._line_has_visible_text = False
            self._buffer = self._buffer[newline + 1:]

            if not self._buffer:
                return "".join(output)

    def flush(self) -> str:
        """Release pending ordinary text, but drop a complete echoed protocol line."""
        held = self._buffer
        self._buffer = ""
        self._held_prefix = False
        self._line_has_visible_text = False
        return "" if self._LINE.fullmatch(held) else held


def strip_internal_thinking(value: str) -> str:
    """Remove complete and unterminated inline reasoning from a non-streamed reply."""
    filter_ = ThinkStreamFilter()
    visible = filter_.push(str(value or ""))
    return (visible + filter_.flush()).strip()

def sanitize_response_text(value: str) -> str:
    """Apply the same thinking and tool-transcript filters to a complete reply."""
    think = ThinkStreamFilter()
    echo = EchoFilter()
    visible = echo.push(think.push(str(value or "")))
    visible += echo.push(think.flush())
    visible += echo.flush()
    return visible.strip()

