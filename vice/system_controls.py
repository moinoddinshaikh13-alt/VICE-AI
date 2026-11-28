"""Narrow, optional Windows controls. Every mutation is invoked only after policy approval."""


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
            actual = actual[0] if actual else "unknown"
        return f"Primary display brightness set to {actual}% and read back."
    except ImportError as exc:
        raise RuntimeError("Install optional system extras (system-requirements.txt) for brightness control.") from exc


def window_action(action, title):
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
    if action == "minimize": window.minimize()
    elif action == "maximize": window.maximize()
    elif action == "restore": window.restore()
    else: window.activate()
    return f"Window action '{action}' requested for: {title}"
