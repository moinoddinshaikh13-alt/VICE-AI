"""Bounded optional Windows desktop controls. No shell or arbitrary key sequences."""
import sys
import time

ALLOWED_HOTKEYS = {
    ("ctrl", "c"), ("ctrl", "v"), ("ctrl", "x"), ("ctrl", "a"),
    ("ctrl", "f"), ("ctrl", "s"), ("ctrl", "z"), ("ctrl", "y"),
    ("alt", "tab"), ("win", "d"), ("esc",), ("tab",), ("enter",), ("shift", "tab"),
}


class DesktopControlUnavailable(RuntimeError):
    pass


_MEDIA_VIRTUAL_KEYS = {
    "play_pause": 0xB3,
    "next_track": 0xB0,
    "previous_track": 0xB1,
    "stop_media": 0xB2,
    "volume_mute": 0xAD,
    "volume_down": 0xAE,
    "volume_up": 0xAF,
}


def _media_virtual_key(action):
    key = str(action or "").strip().lower()
    if key not in _MEDIA_VIRTUAL_KEYS:
        raise ValueError("Unsupported Windows media action.")
    return _MEDIA_VIRTUAL_KEYS[key]


def parse_media_command(message):
    """Recognize only explicit, bounded media-control phrases."""
    import re
    text = str(message or "").strip().lower()
    text = re.sub(r"^(?:hey\s+)?vice[\s,:-]+", "", text)
    patterns = (
        (r"(?:please\s+)?play\s*/\s*pause(?:\s+(?:the\s+)?(?:music|media|song|audio))?", "play_pause"),
        (r"(?:please\s+)?toggle\s+(?:the\s+)?(?:music|media|song|audio)", "play_pause"),
        (r"(?:please\s+)?(?:pause|resume|continue|play)(?:\s+(?:the\s+)?(?:music|media|song|audio))?", "play_pause"),
        (r"(?:please\s+)?next\s+(?:track|song)", "next_track"),
        (r"(?:please\s+)?previous\s+(?:track|song)", "previous_track"),
        (r"(?:please\s+)?stop(?:\s+(?:the\s+)?(?:music|media|song|audio))?", "stop_media"),
        (r"(?:please\s+)?volume\s+(up|down)", None),
        (r"(?:please\s+)?turn\s+(up|down)\s+(?:the\s+)?volume", None),
        (r"(?:please\s+)?turn\s+(?:the\s+)?volume\s+(up|down)", None),
        (r"(?:please\s+)?(?:increase|raise)\s+(?:the\s+)?volume", "volume_up"),
        (r"(?:please\s+)?(?:decrease|lower)\s+(?:the\s+)?volume", "volume_down"),
        (r"(?:please\s+)?mute(?:\s+(?:the\s+)?(?:system\s+)?(?:volume|audio))?", "volume_mute"),
        (r"(?:please\s+)?(?:thoda\s+)?(?:volume|awaaz|awaz)\s+(?:kam|ghatao|ghata\s+do)(?:\s+(?:karo|kar\s+do))?", "volume_down"),
        (r"(?:please\s+)?(?:thoda\s+)?(?:volume|awaaz|awaz)\s+(?:badhao|barhao|zyada\s+karo|bada\s+karo)", "volume_up"),
        (r"(?:please\s+)?(?:volume|awaaz|awaz)\s+(?:thoda\s+)?(?:kam|ghatao)\s+karo", "volume_down"),
    )
    for pattern, action in patterns:
        match = re.fullmatch(pattern, text, re.I)
        if match:
            return ("volume_" + match.group(1)) if action is None else action
    return None


def send_media_key(action):
    """Send one allowlisted Windows media virtual-key press/release pair."""
    if sys.platform != "win32":
        raise DesktopControlUnavailable("Windows media controls are supported only on Windows.")
    virtual_key = _media_virtual_key(action)
    import ctypes
    from ctypes import wintypes

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG), ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t),
        ]

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]

    class INPUT_UNION(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("union", INPUT_UNION)]

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
    user32.SendInput.restype = wintypes.UINT
    events = (INPUT * 2)()
    events[0].type = 1  # INPUT_KEYBOARD
    events[0].union.ki = KEYBDINPUT(virtual_key, 0, 0, 0, 0)
    events[1].type = 1
    events[1].union.ki = KEYBDINPUT(virtual_key, 0, 0x0002, 0, 0)  # KEYEVENTF_KEYUP
    sent = int(user32.SendInput(2, events, ctypes.sizeof(INPUT)))
    if sent != 2:
        error = ctypes.get_last_error()
        raise DesktopControlUnavailable(
            f"Windows accepted only {sent}/2 media-key events (Win32 error {error}). "
            "The foreground application may be running at a higher integrity level."
        )
    labels = {
        "play_pause": "play/pause", "next_track": "next track",
        "previous_track": "previous track", "stop_media": "stop media",
        "volume_mute": "mute toggle", "volume_down": "volume down", "volume_up": "volume up",
    }
    return f"Sent Windows media key: {labels[action]}. Playback state is not independently verifiable."


def _assert_mouse_failsafe_inactive(user32, point_type):
    """Preserve PyAutoGUI's screen-corner emergency stop for native keyboard input."""
    import ctypes
    from ctypes import wintypes

    point = point_type()
    if not user32.GetCursorPos(ctypes.byref(point)):
        raise DesktopControlUnavailable("VICE could not inspect the mouse pointer; keyboard input was not sent.")
    left, top = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)
    width, height = user32.GetSystemMetrics(78), user32.GetSystemMetrics(79)
    corners = {
        (left, top), (left + width - 1, top),
        (left, top + height - 1), (left + width - 1, top + height - 1),
    }
    if (int(point.x), int(point.y)) in corners:
        raise DesktopControlUnavailable("Keyboard fail-safe is active because the pointer is at a screen corner.")


def _send_virtual_keys(keys):
    """Send only already-allowlisted virtual-key chords through native SendInput."""
    if sys.platform != "win32":
        raise DesktopControlUnavailable("Desktop keyboard control is supported only on Windows.")
    import ctypes
    from ctypes import wintypes

    virtual_keys = {
        "ctrl": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B,
        "esc": 0x1B, "tab": 0x09, "enter": 0x0D,
        "c": 0x43, "v": 0x56, "x": 0x58, "a": 0x41,
        "f": 0x46, "s": 0x53, "z": 0x5A, "y": 0x59,
    }
    if not keys or any(key not in virtual_keys for key in keys):
        raise PermissionError("Keyboard shortcut contains a key outside VICE's native allowlist.")

    class POINT(ctypes.Structure):
        _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG), ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t),
        ]

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]

    class INPUT_UNION(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("union", INPUT_UNION)]

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
    user32.GetCursorPos.restype = wintypes.BOOL
    user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    user32.GetSystemMetrics.restype = ctypes.c_int
    user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
    user32.SendInput.restype = wintypes.UINT
    _assert_mouse_failsafe_inactive(user32, POINT)

    ordered = [virtual_keys[key] for key in keys]
    events = (INPUT * (len(ordered) * 2))()
    event_index = 0
    for virtual_key in ordered:
        events[event_index].type = 1
        events[event_index].union.ki = KEYBDINPUT(virtual_key, 0, 0, 0, 0)
        event_index += 1
    for virtual_key in reversed(ordered):
        events[event_index].type = 1
        events[event_index].union.ki = KEYBDINPUT(virtual_key, 0, 0x0002, 0, 0)
        event_index += 1

    expected = len(events)
    sent = int(user32.SendInput(expected, events, ctypes.sizeof(INPUT)))
    if sent != expected:
        # Best-effort release every key which may have been pressed before a
        # partial SendInput failure. The outcome is reported as ambiguous.
        releases = (INPUT * len(ordered))()
        for index, virtual_key in enumerate(reversed(ordered)):
            releases[index].type = 1
            releases[index].union.ki = KEYBDINPUT(virtual_key, 0, 0x0002, 0, 0)
        user32.SendInput(len(releases), releases, ctypes.sizeof(INPUT))
        error = DesktopControlUnavailable(
            f"Windows accepted only {sent}/{expected} keyboard events. Inspect the target before retrying."
        )
        error.may_have_side_effect = sent > 0
        raise error


def active_window_identity():
    """Return the foreground window's title, HWND and PID for target-bound approvals."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        user32.GetForegroundWindow.restype = wintypes.HWND
        user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
        user32.GetWindowTextLengthW.restype = ctypes.c_int
        user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user32.GetWindowTextW.restype = ctypes.c_int
        user32.GetWindowThreadProcessId.argtypes = [
            wintypes.HWND, ctypes.POINTER(wintypes.DWORD)
        ]
        user32.GetWindowThreadProcessId.restype = wintypes.DWORD

        handle = user32.GetForegroundWindow()
        if not handle:
            return None
        length = max(0, min(user32.GetWindowTextLengthW(handle), 1024))
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(handle, buffer, len(buffer))
        process_id = wintypes.DWORD()
        user32.GetWindowThreadProcessId(handle, ctypes.byref(process_id))
        title = str(buffer.value or "")[:300]
        if not title or not int(process_id.value):
            return None
        return {"title": title, "hwnd": int(handle), "pid": int(process_id.value)}
    except Exception:
        return None


def active_window_title():
    if sys.platform != "win32":
        return "Unsupported platform"
    identity = active_window_identity()
    if identity:
        return identity["title"]
    return "Active window title unavailable."


def _require_active_window(
    expected_title, timeout_seconds=15, cancel_event=None, *,
    expected_hwnd=None, expected_pid=None
):
    """Wait for the exact approved foreground window identity, not just its title."""
    if expected_title == "Unsupported platform":
        raise DesktopControlUnavailable("Desktop keyboard control is supported only on Windows.")
    if (expected_hwnd is None) != (expected_pid is None):
        raise ValueError("Both approved window handle and process ID are required.")
    try:
        expected_hwnd = int(expected_hwnd) if expected_hwnd is not None else None
        expected_pid = int(expected_pid) if expected_pid is not None else None
    except (TypeError, ValueError) as exc:
        raise ValueError("Approved window identity is invalid.") from exc
    deadline = time.monotonic() + max(0, min(float(timeout_seconds), 20))
    while True:
        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("Desktop action cancelled before input was sent.")
        if expected_hwnd is not None:
            identity = active_window_identity()
            if identity is None:
                raise DesktopControlUnavailable(
                    "VICE cannot verify the foreground window identity. No input was sent."
                )
            matches = (
                identity["title"] == expected_title
                and identity["hwnd"] == expected_hwnd
                and identity["pid"] == expected_pid
            )
            current = identity["title"]
        else:
            current = active_window_title()
            if not current or current.startswith("Active window title unavailable"):
                raise DesktopControlUnavailable(
                    "VICE cannot verify the active window. Install optional desktop controls and retry."
                )
            matches = current == expected_title
        if matches:
            return current
        if time.monotonic() >= deadline:
            raise PermissionError(
                "The exact approved application window is no longer in the foreground. "
                "No keyboard input was sent."
            )
        if cancel_event is not None:
            cancel_event.wait(0.25)
        else:
            time.sleep(0.25)


def _send_unicode_text(value):
    """Send literal Unicode code points through Win32 Unicode keyboard events without touching the clipboard."""
    import ctypes
    from ctypes import wintypes

    class POINT(ctypes.Structure):
        _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG), ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t),
        ]

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]

    class INPUT_UNION(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("union", INPUT_UNION)]

    encoded = value.encode("utf-16-le")
    units = [int.from_bytes(encoded[index:index + 2], "little") for index in range(0, len(encoded), 2)]
    events = (INPUT * (len(units) * 2))()
    for index, unit in enumerate(units):
        events[index * 2].type = 1
        events[index * 2].union.ki = KEYBDINPUT(0, unit, 0x0004, 0, 0)  # KEYEVENTF_UNICODE
        events[index * 2 + 1].type = 1
        events[index * 2 + 1].union.ki = KEYBDINPUT(0, unit, 0x0006, 0, 0)  # UNICODE | KEYUP

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
    user32.GetCursorPos.restype = wintypes.BOOL
    user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    user32.GetSystemMetrics.restype = ctypes.c_int
    user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
    user32.SendInput.restype = wintypes.UINT
    _assert_mouse_failsafe_inactive(user32, POINT)
    sent = int(user32.SendInput(len(events), events, ctypes.sizeof(INPUT)))
    if sent != len(events):
        error = ctypes.get_last_error()
        raise DesktopControlUnavailable(
            f"Windows accepted only {sent}/{len(events)} Unicode keyboard events (Win32 error {error}); "
            "some text may have been entered. Inspect the target before retrying."
        )


def type_text(text, expected_title, cancel_event=None, *, expected_hwnd=None, expected_pid=None):
    if sys.platform != "win32":
        raise DesktopControlUnavailable("Desktop keyboard control is supported only on Windows.")
    value = str(text)
    if not value or len(value) > 500:
        raise ValueError("Desktop text must contain 1–500 characters.")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError("Desktop text cannot contain Enter, Tab or other control characters.")
    _require_active_window(
        expected_title, cancel_event=cancel_event,
        expected_hwnd=expected_hwnd, expected_pid=expected_pid
    )
    _require_active_window(
        expected_title, cancel_event=cancel_event,
        expected_hwnd=expected_hwnd, expected_pid=expected_pid
    )
    if cancel_event is not None and cancel_event.is_set():
        raise InterruptedError("Desktop action cancelled before input was sent.")
    _send_unicode_text(value)
    return f"Typed {len(value)} characters into the currently focused window. No Enter key was sent."


def press_hotkey(keys, expected_title, cancel_event=None, *, expected_hwnd=None, expected_pid=None):
    normalized = tuple(str(key).lower().strip() for key in keys)
    if normalized not in ALLOWED_HOTKEYS:
        raise PermissionError("That keyboard shortcut is not in VICE's safe shortcut allowlist.")
    _require_active_window(
        expected_title, cancel_event=cancel_event,
        expected_hwnd=expected_hwnd, expected_pid=expected_pid
    )
    _require_active_window(
        expected_title, cancel_event=cancel_event,
        expected_hwnd=expected_hwnd, expected_pid=expected_pid
    )
    if cancel_event is not None and cancel_event.is_set():
        raise InterruptedError("Desktop action cancelled before input was sent.")
    _send_virtual_keys(normalized)
    return "Sent approved keyboard shortcut: " + "+".join(normalized)
