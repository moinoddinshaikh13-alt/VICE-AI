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


def active_window_title():
    if sys.platform != "win32":
        return "Unsupported platform"
    try:
        import pygetwindow
        window = pygetwindow.getActiveWindow()
        return (window.title if window else "")[:300]
    except ImportError:
        return "Active window title unavailable (install optional pygetwindow)."
    except Exception:
        return "Active window title unavailable."


def _require_active_window(expected_title, timeout_seconds=15, cancel_event=None):
    if expected_title == "Unsupported platform":
        raise DesktopControlUnavailable("Desktop keyboard control is supported only on Windows.")
    deadline = time.monotonic() + max(0, min(float(timeout_seconds), 20))
    while True:
        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("Desktop action cancelled before input was sent.")
        current = active_window_title()
        if not current or current.startswith("Active window title unavailable"):
            raise DesktopControlUnavailable("VICE cannot verify the active window. Install optional desktop controls and retry.")
        if current == expected_title:
            return current
        if time.monotonic() >= deadline:
            raise PermissionError(
                "The approved application did not become the active window within 15 seconds. "
                "No keyboard input was sent."
            )
        if cancel_event is not None:
            cancel_event.wait(0.25)
        else:
            time.sleep(0.25)


def type_text(text, expected_title, cancel_event=None):
    value = str(text)
    if not value or len(value) > 500:
        raise ValueError("Desktop text must contain 1–500 characters.")
    if not value.isascii():
        raise ValueError("This keyboard adapter currently supports ASCII text only; non-ASCII text was not typed.")
    _require_active_window(expected_title, cancel_event=cancel_event)
    gui = _pyautogui()
    _require_active_window(expected_title, cancel_event=cancel_event)
    if cancel_event is not None and cancel_event.is_set():
        raise InterruptedError("Desktop action cancelled before input was sent.")
    gui.write(value, interval=0.015)
    return f"Typed {len(value)} characters into the currently focused window. No Enter key was sent."


def press_hotkey(keys, expected_title, cancel_event=None):
    normalized = tuple(str(key).lower().strip() for key in keys)
    if normalized not in ALLOWED_HOTKEYS:
        raise PermissionError("That keyboard shortcut is not in VICE's safe shortcut allowlist.")
    _require_active_window(expected_title, cancel_event=cancel_event)
    gui = _pyautogui()
    _require_active_window(expected_title, cancel_event=cancel_event)
    if cancel_event is not None and cancel_event.is_set():
        raise InterruptedError("Desktop action cancelled before input was sent.")
    if len(normalized) == 1:
        gui.press(normalized[0])
    else:
        gui.hotkey(*normalized)
    return "Sent approved keyboard shortcut: " + "+".join(normalized)
