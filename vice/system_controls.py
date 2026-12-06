"""Narrow, optional Windows controls. Every mutation is invoked only after policy approval."""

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


def window_action(action, title, verification_timeout=2.0):
    allowed = {"minimize", "maximize", "restore", "activate"}
    if action not in allowed:
        raise ValueError("Only minimize, maximize, restore and activate are supported.")
    try:
        import pygetwindow
    except ImportError as exc:
        raise RuntimeError("Install optional desktop extras (install_desktop.bat) for window management.") from exc
    matches = [w for w in pygetwindow.getAllWindows() if (w.title or "") == title]
    if len(matches) != 1:
        raise RuntimeError("The exact approved window is no longer uniquely available.")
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
