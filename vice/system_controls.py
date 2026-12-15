"""Narrow, optional Windows controls. Every mutation is invoked only after policy approval."""

import re
import sys
import time


def parse_system_control_command(request):
    """Parse only explicit, bounded volume/brightness percentage commands."""
    text = str(request or "").strip().casefold()
    text = re.sub(r"^(?:hey\s+)?vice[\s,:-]+", "", text).strip()
    text = re.sub(r"^(?:bro|yo|okay|ok|please|pls)\s+", "", text).strip()
    text = re.sub(r"\s+(?:now|quickly|please|pls)$", "", text).strip().rstrip(".!?")
    volume = re.fullmatch(
        r"(?:set\s+)?(?:the\s+)?(?:(?:master|system)\s+)?volume\s+(?:(?:to|at)\s+)?(\d{1,3})\s*(?:%|percent)?",
        text, re.I,
    )
    if volume:
        level = int(volume.group(1))
        if level > 100:
            return None
        return {"operation": "system_volume", "target": str(level)}
    brightness = re.fullmatch(
        r"(?:set\s+)?(?:the\s+)?(?:(?:primary|screen|display)\s+)?brightness\s+(?:(?:to|at)\s+)?(\d{1,3})\s*(?:%|percent)?",
        text, re.I,
    )
    if brightness:
        level = int(brightness.group(1))
        if level > 100:
            return None
        return {"operation": "system_brightness", "target": str(level)}
    return None


def set_master_volume(percent):
    value = max(0, min(100, int(percent)))
    try:
        from pycaw.pycaw import AudioUtilities
        device = AudioUtilities.GetSpeakers()
        volume = device.EndpointVolume
        volume.SetMasterVolumeLevelScalar(value / 100.0, None)
        actual = volume.GetMasterVolumeLevelScalar()
        if not isinstance(actual, (int, float)) or not 0 <= actual <= 1:
            raise RuntimeError(
                "Windows accepted the volume request, but VICE could not read back a valid volume value."
            )
        actual_percent = round(actual * 100)
        if abs(actual_percent - value) > 1:
            raise RuntimeError(
                f"Windows volume read-back was {actual_percent}%, not the requested {value}%; VICE cannot confirm the requested level."
            )
        return f"Windows master volume set to {actual_percent}% and read back."
    except ImportError as exc:
        raise RuntimeError("Install optional system extras (system-requirements.txt) for volume control.") from exc


def set_brightness(percent):
    value = max(0, min(100, int(percent)))
    try:
        import screen_brightness_control as sbc
        sbc.set_brightness(value, display=0)
        actual = sbc.get_brightness(display=0)
        if isinstance(actual, list):
            actual = actual[0] if actual else None
        if not isinstance(actual, (int, float)) or not 0 <= actual <= 100:
            raise RuntimeError(
                "Windows accepted the brightness request, but VICE could not read back a valid brightness value."
            )
        if abs(float(actual) - value) > 1:
            raise RuntimeError(
                f"Primary display brightness read-back was {actual}%, not the requested {value}%; VICE cannot confirm the requested level."
            )
        return f"Primary display brightness set to {actual}% and read back."
    except ImportError as exc:
        raise RuntimeError("Install optional system extras (system-requirements.txt) for brightness control.") from exc


def _native_window_api():
    """Load the small Win32 API surface needed for reliable window control."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.EnumWindows.argtypes = [ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM), wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindow.restype = wintypes.BOOL
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.PostMessageW.restype = wintypes.BOOL
    user32.IsWindow.argtypes = [wintypes.HWND]
    user32.IsWindow.restype = wintypes.BOOL
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.IsIconic.restype = wintypes.BOOL
    user32.IsZoomed.argtypes = [wintypes.HWND]
    user32.IsZoomed.restype = wintypes.BOOL
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.restype = wintypes.BOOL
    user32.GetForegroundWindow.restype = wintypes.HWND
    return ctypes, wintypes, user32


def _native_window_identity(hwnd, user32):
    """Return the live title and owning PID for a top-level window handle."""
    import ctypes
    from ctypes import wintypes
    if not user32.IsWindow(hwnd) or not user32.IsWindowVisible(hwnd):
        return None
    length = min(max(0, user32.GetWindowTextLengthW(hwnd)), 1024)
    if not length:
        return None
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, len(buffer))
    process_id = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process_id))
    if not buffer.value or not int(process_id.value):
        return None
    return {"title": str(buffer.value), "hwnd": int(hwnd), "pid": int(process_id.value)}


def list_visible_windows():
    """Return bounded visible top-level window identities for explicit disambiguation."""
    if sys.platform != "win32":
        raise RuntimeError("Visible-window discovery is available only on Windows.")
    ctypes, wintypes, user32 = _native_window_api()
    windows = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def collect(hwnd, _):
        item = _native_window_identity(hwnd, user32)
        if item and len(windows) < 500:
            windows.append(item)
        return True

    if not user32.EnumWindows(collect, 0):
        raise RuntimeError("Windows could not enumerate visible top-level windows.")
    return windows


def snapshot_visible_windows():
    """Capture a bounded set of live HWND/PID/title tuples before a launch."""
    try:
        return {
            (int(item["hwnd"]), int(item["pid"]), str(item["title"]))
            for item in list_visible_windows()
        }
    except Exception:
        return set()


def wait_for_new_application_window(before, app_name, timeout_seconds=6.0):
    """Wait briefly for a newly created visible window whose title identifies the app."""
    import re
    expected = {
        token for token in re.findall(r"[a-z0-9]+", str(app_name or "").casefold())
        if len(token) >= 3 and token not in {"the", "app", "application"}
    }
    if not expected:
        return None
    deadline = time.monotonic() + max(0.0, min(float(timeout_seconds), 10.0))
    while True:
        try:
            current = list_visible_windows()
        except Exception:
            return None
        matches = []
        for item in current:
            identity = (int(item["hwnd"]), int(item["pid"]), str(item["title"]))
            if identity in before:
                continue
            title_tokens = set(re.findall(r"[a-z0-9]+", identity[2].casefold()))
            if expected.intersection(title_tokens):
                matches.append(item)
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            return {"ambiguous": True, "matches": matches[:5]}
        if time.monotonic() >= deadline:
            return None
        time.sleep(0.15)


def resolve_visible_window(title):
    """Resolve an exact title to one live HWND/PID; refuse ambiguous matches."""
    value = str(title or "").strip()
    if not value:
        raise ValueError("A visible window title is required.")
    matches = [item for item in list_visible_windows() if item["title"] == value]
    if not matches:
        raise RuntimeError(f"No visible window currently matches '{value}'.")
    if len(matches) > 1:
        choices = "; ".join(
            f"{item['title']} (PID {item['pid']}, HWND {item['hwnd']})"
            for item in matches[:5]
        )
        raise RuntimeError(
            f"More than one visible window matches '{value}'. Ask the user to choose: {choices}"
        )
    return matches[0]


def _native_window_action(action, title, verification_timeout=2.0, expected_hwnd=None, expected_pid=None):
    """Control a uniquely titled visible window using native Win32 APIs.

    This avoids making a third-party pygetwindow installation a hard
    prerequisite for Settings, Explorer and other shell-owned windows.
    """
    if sys.platform != "win32":
        raise RuntimeError("Native Windows window control is available only on Windows.")
    ctypes, wintypes, user32 = _native_window_api()
    matches = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def collect(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = min(max(0, user32.GetWindowTextLengthW(hwnd)), 1024)
        if not length:
            return True
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, len(buffer))
        if buffer.value == title:
            matches.append(hwnd)
        return True

    if not user32.EnumWindows(collect, 0):
        raise RuntimeError("Windows could not enumerate top-level windows.")
    if len(matches) != 1:
        raise RuntimeError("The exact approved visible window is not uniquely available.")
    hwnd = matches[0]
    live_identity = _native_window_identity(hwnd, user32)
    if expected_hwnd is not None or expected_pid is not None:
        try:
            expected_hwnd = int(expected_hwnd)
            expected_pid = int(expected_pid)
        except (TypeError, ValueError) as exc:
            raise PermissionError("Approved window identity is invalid.") from exc
        if (live_identity is None or int(hwnd) != expected_hwnd
                or live_identity["pid"] != expected_pid
                or live_identity["title"] != title):
            raise PermissionError(
                "The approved window identity changed or became stale. No window action was sent."
            )
    if action == "close":
        # WM_CLOSE asks the target application to close normally. It allows
        # unsaved-document prompts and never terminates the owning process.
        if not user32.PostMessageW(hwnd, 0x0010, 0, 0):
            raise RuntimeError("Windows refused the normal close request.")
    else:
        commands = {"minimize": 6, "maximize": 3, "restore": 1, "activate": 9}
        user32.ShowWindow(hwnd, commands[action])
        if action == "activate":
            user32.SetForegroundWindow(hwnd)

    deadline = time.monotonic() + max(0.0, min(float(verification_timeout), 5.0))
    while True:
        if action == "close":
            verified = not bool(user32.IsWindow(hwnd))
        elif action == "minimize":
            verified = bool(user32.IsIconic(hwnd))
        elif action == "maximize":
            verified = bool(user32.IsZoomed(hwnd))
        elif action == "restore":
            verified = not user32.IsIconic(hwnd) and not user32.IsZoomed(hwnd)
        else:
            verified = user32.GetForegroundWindow() == hwnd
        if verified:
            if action == "close":
                return f"Window close verified for: {title}"
            return f"Window action '{action}' verified for: {title}"
        if time.monotonic() >= deadline:
            raise RuntimeError(
                f"Windows accepted the '{action}' request for '{title}', "
                "but VICE could not verify the resulting window state."
            )
        time.sleep(0.1)


def _window_action_matches(window, action, pygetwindow):
    if action == "minimize":
        return bool(getattr(window, "isMinimized", False))
    if action == "maximize":
        return bool(getattr(window, "isMaximized", False))
    if action == "restore":
        return (
            not bool(getattr(window, "isMinimized", False))
            and not bool(getattr(window, "isMaximized", False))
        )
    if action == "activate":
        active = pygetwindow.getActiveWindow()
        if active is None:
            return False
        handle = getattr(window, "_hWnd", None)
        active_handle = getattr(active, "_hWnd", None)
        return active is window if handle is None or active_handle is None else handle == active_handle
    return False


def _wait_for_window_action(window, action, pygetwindow, timeout_seconds=2.0):
    deadline = time.monotonic() + max(0.0, min(float(timeout_seconds), 5.0))
    while True:
        if _window_action_matches(window, action, pygetwindow):
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.1)


def window_action(action, title, verification_timeout=2.0, expected_hwnd=None, expected_pid=None):
    allowed = {"minimize", "maximize", "restore", "activate", "close"}
    if action not in allowed:
        raise ValueError("Only close, minimize, maximize, restore and activate are supported.")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("An exact non-empty window title is required.")
    if sys.platform == "win32":
        if expected_hwnd is None and expected_pid is None:
            return _native_window_action(action, title, verification_timeout)
        return _native_window_action(
            action, title, verification_timeout,
            expected_hwnd=expected_hwnd, expected_pid=expected_pid,
        )

    # Keep the adapter for non-Windows development and existing test doubles.
    try:
        import pygetwindow
    except ImportError as exc:
        raise RuntimeError("Window management requires Windows UI Automation or pygetwindow on this platform.") from exc
    matches = [w for w in pygetwindow.getAllWindows() if (w.title or "") == title]
    if len(matches) != 1:
        raise RuntimeError("The exact approved window is not uniquely available.")
    window = matches[0]
    if action == "close":
        window.close()
        deadline = time.monotonic() + max(0.0, min(float(verification_timeout), 5.0))
        while True:
            remaining = [w for w in pygetwindow.getAllWindows() if getattr(w, "_hWnd", None) == getattr(window, "_hWnd", None)]
            if not remaining:
                return f"Window close verified for: {title}"
            if time.monotonic() >= deadline:
                raise RuntimeError(
                    f"VICE sent a normal close request to '{title}', but the window remains open. "
                    "The application may be waiting for a save/discard confirmation."
                )
            time.sleep(0.1)
    elif action == "minimize":
        window.minimize()
    elif action == "maximize":
        window.maximize()
    elif action == "restore":
        window.restore()
    else:
        window.activate()
    if not _wait_for_window_action(window, action, pygetwindow, verification_timeout):
        raise RuntimeError(
            f"Windows accepted the '{action}' request for '{title}', "
            "but VICE could not verify the resulting window state."
        )
    return f"Window action '{action}' verified for: {title}"
