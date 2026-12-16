"""Narrow, optional Windows controls. Every mutation is invoked only after policy approval."""

import sys
import time


def set_master_volume(percent):
    value = max(0, min(100, int(percent)))
    try:
        from pycaw.pycaw import AudioUtilities
        device = AudioUtilities.GetSpeakers()
        volume = device.EndpointVolume
        volume.SetMasterVolumeLevelScalar(value / 100.0, None)
        actual = round(volume.GetMasterVolumeLevelScalar() * 100)
        return f"Windows master volume set to {actual}% and read back."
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
        return f"Primary display brightness request {value}%; device read-back is {actual}%."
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
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindow.restype = wintypes.BOOL
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.IsIconic.restype = wintypes.BOOL
    user32.IsZoomed.argtypes = [wintypes.HWND]
    user32.IsZoomed.restype = wintypes.BOOL
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.restype = wintypes.BOOL
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.IsWindow.argtypes = [wintypes.HWND]
    user32.IsWindow.restype = wintypes.BOOL
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.PostMessageW.restype = wintypes.BOOL
    return ctypes, wintypes, user32


def _native_window_action(action, title, verification_timeout=2.0):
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
    commands = {"minimize": 6, "maximize": 3, "restore": 1, "activate": 9}
    user32.ShowWindow(hwnd, commands[action])
    if action == "activate":
        user32.SetForegroundWindow(hwnd)

    deadline = time.monotonic() + max(0.0, min(float(verification_timeout), 5.0))
    while True:
        if action == "minimize":
            verified = bool(user32.IsIconic(hwnd))
        elif action == "maximize":
            verified = bool(user32.IsZoomed(hwnd))
        elif action == "restore":
            verified = not user32.IsIconic(hwnd) and not user32.IsZoomed(hwnd)
        else:
            verified = user32.GetForegroundWindow() == hwnd
        if verified:
            return f"Window action '{action}' verified for: {title}"
        if time.monotonic() >= deadline:
            raise RuntimeError(
                f"Windows accepted the '{action}' request for '{title}', "
                "but VICE could not verify the resulting window state."
            )
        time.sleep(0.1)


def _native_close_window(title, verification_timeout=3.0):
    """Send WM_CLOSE to one exact visible window; never terminate its process."""
    if sys.platform != "win32":
        raise RuntimeError("Graceful application close is available only on Windows.")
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
    if not user32.PostMessageW(hwnd, 0x0010, 0, 0):  # WM_CLOSE
        raise OSError(ctypes.get_last_error(), "Windows rejected the graceful close request.")
    deadline = time.monotonic() + max(0.0, min(float(verification_timeout), 10.0))
    while user32.IsWindow(hwnd):
        if time.monotonic() >= deadline:
            raise RuntimeError(
                f"Close was requested for '{title}', but its window is still open. "
                "The application may be waiting for an unsaved-work decision; VICE did not force-close it."
            )
        time.sleep(0.1)
    return f"Application window closed and verified: {title}"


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


def close_window(title, verification_timeout=3.0):
    """Gracefully close one uniquely titled visible application window."""
    if not isinstance(title, str) or not title.strip() or len(title) > 180:
        raise ValueError("An exact non-empty window title is required.")
    return _native_close_window(title.strip(), verification_timeout)


def window_action(action, title, verification_timeout=2.0):
    allowed = {"minimize", "maximize", "restore", "activate"}
    if action not in allowed:
        raise ValueError("Only minimize, maximize, restore and activate are supported.")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("An exact non-empty window title is required.")
    if sys.platform == "win32":
        return _native_window_action(action, title, verification_timeout)

    # Keep the adapter for non-Windows development and existing test doubles.
    try:
        import pygetwindow
    except ImportError as exc:
        raise RuntimeError("Window management requires Windows UI Automation or pygetwindow on this platform.") from exc
    matches = [w for w in pygetwindow.getAllWindows() if (w.title or "") == title]
    if len(matches) != 1:
        raise RuntimeError("The exact approved window is not uniquely available.")
    window = matches[0]
    if action == "minimize":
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
