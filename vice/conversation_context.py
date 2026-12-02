"""Bounded, chronology-preserving conversation context preparation."""
from __future__ import annotations


def trim_conversation_history(messages, max_chars: int = 24000, max_messages: int = 24):
    """Keep the newest complete messages within a conservative character budget.

    The function does not summarize or invent facts. It preserves message order and
    role metadata, and only truncates a single oversized newest message as a last resort.
    """
    try:
        budget = max(2000, min(int(max_chars), 100000))
    except (TypeError, ValueError):
        budget = 24000
    try:
        count = max(2, min(int(max_messages), 100))
    except (TypeError, ValueError):
        count = 24

    recent = list(messages or [])[-count:]
    selected = []
    used = 0
    for message in reversed(recent):
        if not isinstance(message, dict):
            continue
        content = str(message.get("content", ""))
        remaining = budget - used
        if remaining <= 0:
            break
        if len(content) > remaining:
            if not selected:
                content = content[:remaining]
            else:
                break
        item = dict(message)
        item["content"] = content
        selected.append(item)
        used += len(content)
    selected.reverse()
    return selected
