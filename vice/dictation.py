"""Safe local dictation output helpers.

Dictation is copied to the Windows clipboard only after an explicit user action.
VICE does not inject keystrokes into whichever application happens to be active.
"""
MAX_DICTATION_CHARS = 80_000


def copy_text_to_clipboard(root, text: str) -> int:
    value = str(text or "")
    if not value.strip():
        raise ValueError("There is no recognized dictation text to copy.")
    if len(value) > MAX_DICTATION_CHARS:
        raise ValueError(f"Dictation exceeds the {MAX_DICTATION_CHARS:,}-character safety limit.")
    root.clipboard_clear()
    root.clipboard_append(value)
    root.update_idletasks()
    return len(value)
