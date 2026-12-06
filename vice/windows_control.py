"""Bounded optional Windows desktop controls. No shell or arbitrary key sequences."""
import sys
import time

ALLOWED_HOTKEYS = {
    ("ctrl", "c"), ("ctrl", "v"), ("ctrl", "x"), ("ctrl", "a"),
    ("ctrl", "f"), ("ctrl", "s"), ("ctrl", "z"), ("ctrl", "y"),
    ("alt", "tab"), ("win", "d"), ("esc",), ("tab",), ("shift", "tab"),
}


class DesktopControlUnavailable(RuntimeError):
    pass


def _pyautogui():
    if sys.platform != "win32":
        raise DesktopControlUnavailable("Desktop keyboard control is supported only on Windows.")
    try:
        import pyautogui
    except ImportError as exc:
        raise DesktopControlUnavailable(
            "Optional desktop controls are not installed. Run install_desktop.bat."
        ) from exc
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0.15
    return pyautogui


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


def type_text(text, expected_title, cancel_event=None, *, expected_hwnd=None, expected_pid=None):
    value = str(text)
    if not value or len(value) > 500:
        raise ValueError("Desktop text must contain 1–500 characters.")
    if not value.isascii():
        raise ValueError("This keyboard adapter currently supports ASCII text only; non-ASCII text was not typed.")
    _require_active_window(
        expected_title, cancel_event=cancel_event,
        expected_hwnd=expected_hwnd, expected_pid=expected_pid
    )
    gui = _pyautogui()
    _require_active_window(
        expected_title, cancel_event=cancel_event,
        expected_hwnd=expected_hwnd, expected_pid=expected_pid
    )
    if cancel_event is not None and cancel_event.is_set():
        raise InterruptedError("Desktop action cancelled before input was sent.")
    gui.write(value, interval=0.015)
    return f"Typed {len(value)} characters into the currently focused window. No Enter key was sent."


def press_hotkey(keys, expected_title, cancel_event=None, *, expected_hwnd=None, expected_pid=None):
    normalized = tuple(str(key).lower().strip() for key in keys)
    if normalized not in ALLOWED_HOTKEYS:
        raise PermissionError("That keyboard shortcut is not in VICE's safe shortcut allowlist.")
    _require_active_window(
        expected_title, cancel_event=cancel_event,
        expected_hwnd=expected_hwnd, expected_pid=expected_pid
    )
    gui = _pyautogui()
    _require_active_window(
        expected_title, cancel_event=cancel_event,
        expected_hwnd=expected_hwnd, expected_pid=expected_pid
    )
    if cancel_event is not None and cancel_event.is_set():
        raise InterruptedError("Desktop action cancelled before input was sent.")
    if len(normalized) == 1:
        gui.press(normalized[0])
    else:
        gui.hotkey(*normalized)
    return "Sent approved keyboard shortcut: " + "+".join(normalized)
