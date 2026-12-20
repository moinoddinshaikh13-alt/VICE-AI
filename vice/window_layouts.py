"""Exact-title window tiling across Windows monitors."""
from __future__ import annotations

import ctypes
import sys


class WindowLayoutUnavailable(RuntimeError):
    pass


def _windows_api():
    if sys.platform != "win32":
        raise WindowLayoutUnavailable("Window layout management is supported only on Windows.")
    try:
        import pygetwindow
    except ImportError as exc:
        raise WindowLayoutUnavailable("Install optional desktop controls with install_desktop.bat.") from exc
    return pygetwindow


def _monitor_work_areas():
    if sys.platform != "win32":
        raise WindowLayoutUnavailable("Monitor enumeration is supported only on Windows.")
    from ctypes import wintypes

    class RECT(ctypes.Structure):
        _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                    ("right", wintypes.LONG), ("bottom", wintypes.LONG)]

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", RECT),
                    ("rcWork", RECT), ("dwFlags", wintypes.DWORD)]

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    monitors = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HANDLE, wintypes.HDC, ctypes.POINTER(RECT), wintypes.LPARAM)
    def callback(handle, hdc, rect, data):
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if user32.GetMonitorInfoW(handle, ctypes.byref(info)):
            area = info.rcWork
            width = int(area.right - area.left)
            height = int(area.bottom - area.top)
            if width > 0 and height > 0:
                monitors.append({
                    "left": int(area.left), "top": int(area.top),
                    "width": width, "height": height,
                    "primary": bool(info.dwFlags & 1),
                })
        return True

    if not user32.EnumDisplayMonitors(None, None, callback, 0):
        raise WindowLayoutUnavailable("Windows could not enumerate display monitors.")
    if not monitors:
        raise WindowLayoutUnavailable("Windows did not report any usable monitor work areas.")
    return monitors[:16]


def list_monitors():
    monitors = _monitor_work_areas()
    lines = ["WINDOWS MONITORS (work areas; taskbar excluded)"]
    for index, item in enumerate(monitors, 1):
        primary = " [primary]" if item["primary"] else ""
        lines.append(
            f"{index}. {item['width']}×{item['height']} at ({item['left']},{item['top']}){primary}"
        )
    return "\n".join(lines)


def list_layout_windows():
    api = _windows_api()
    rows = []
    for window in api.getAllWindows():
        title = str(getattr(window, "title", "") or "").strip()
        width = int(getattr(window, "width", 0) or 0)
        height = int(getattr(window, "height", 0) or 0)
        if title and width > 0 and height > 0:
            rows.append({
                "title": title[:180],
                "left": int(getattr(window, "left", 0)),
                "top": int(getattr(window, "top", 0)),
                "width": width, "height": height,
            })
    return rows[:100]


def _layout_rect(layout: str, monitor: dict):
    left, top = monitor["left"], monitor["top"]
    width, height = monitor["width"], monitor["height"]
    gap = 8
    half_w = max(200, (width - gap * 3) // 2)
    half_h = max(160, (height - gap * 3) // 2)
    layout = layout.strip().lower()
    if layout == "left":
        return left + gap, top + gap, max(200, width // 2 - gap * 2), height - gap * 2
    if layout == "right":
        return left + width // 2 + gap, top + gap, max(200, width // 2 - gap * 2), height - gap * 2
    if layout == "top-left":
        return left + gap, top + gap, half_w, half_h
    if layout == "top-right":
        return left + width // 2 + gap, top + gap, half_w, half_h
    if layout == "bottom-left":
        return left + gap, top + height // 2 + gap, half_w, half_h
    if layout == "bottom-right":
        return left + width // 2 + gap, top + height // 2 + gap, half_w, half_h
    if layout == "center":
        target_w = max(400, int(width * 0.7))
        target_h = max(300, int(height * 0.7))
        return left + (width - target_w) // 2, top + (height - target_h) // 2, target_w, target_h
    raise ValueError("Layout must be left, right, top-left, top-right, bottom-left, bottom-right or center.")


def apply_window_layout(exact_title: str, layout: str, monitor_number: int = 1):
    """Apply a bounded preset to exactly one currently visible titled window."""
    if not isinstance(exact_title, str) or not exact_title.strip() or len(exact_title) > 180:
        raise ValueError("Provide the exact window title (1–180 characters).")
    if any(ord(ch) < 32 for ch in exact_title):
        raise ValueError("Window title contains unsupported control characters.")
    if layout.strip().lower() not in {
        "left", "right", "top-left", "top-right", "bottom-left", "bottom-right", "center"
    }:
        raise ValueError("Unsupported window layout.")
    monitors = _monitor_work_areas()
    if isinstance(monitor_number, bool) or not isinstance(monitor_number, int) or not 1 <= monitor_number <= len(monitors):
        raise ValueError(f"Monitor number must be between 1 and {len(monitors)}.")
    api = _windows_api()
    matches = [
        window for window in api.getAllWindows()
        if str(getattr(window, "title", "") or "").strip() == exact_title.strip()
        and int(getattr(window, "width", 0) or 0) > 0
        and int(getattr(window, "height", 0) or 0) > 0
    ]
    if len(matches) != 1:
        if not matches:
            raise LookupError("No visible window has that exact title.")
        raise LookupError("More than one visible window has that exact title. Rename/close duplicates and retry.")
    window = matches[0]
    x, y, width, height = _layout_rect(layout, monitors[monitor_number - 1])
    try:
        if getattr(window, "isMinimized", False):
            window.restore()
        if getattr(window, "isMaximized", False):
            window.restore()
        window.moveTo(x, y)
        window.resizeTo(width, height)
    except Exception as exc:
        raise WindowLayoutUnavailable(f"Windows could not apply the requested layout: {type(exc).__name__}: {exc}") from exc
    return (
        f"Window layout requested: {layout} on monitor {monitor_number}.\n"
        f"Target: {exact_title}\n"
        f"Position: ({x},{y}); size: {width}×{height}.\n"
        "Check the window visually; some applications enforce their own minimum sizes."
    )


_WORK_TITLE_MATCHES = {
    "chatgpt": "chatgpt",
    "vscode": "visual studio code",
}


def _matching_windows(api, marker):
    needle = _WORK_TITLE_MATCHES[marker]
    return [
        window for window in api.getAllWindows()
        if needle in str(getattr(window, "title", "") or "").strip().casefold()
        and int(getattr(window, "width", 0) or 0) > 0
        and int(getattr(window, "height", 0) or 0) > 0
    ]


def _window_process_id(window):
    """Return the current PID for a PyGetWindow HWND, or None when unavailable."""
    handle = int(getattr(window, "_hWnd", 0) or 0)
    if not handle or sys.platform != "win32":
        return None
    try:
        from ctypes import wintypes
        process_id = wintypes.DWORD()
        ctypes.windll.user32.GetWindowThreadProcessId(
            wintypes.HWND(handle), ctypes.byref(process_id)
        )
        return int(process_id.value) or None
    except Exception:
        return None


def _window_state(window):
    handle = int(getattr(window, "_hWnd", 0) or 0)
    return {
        "title": str(getattr(window, "title", "") or "").strip(),
        "hwnd": handle or None,
        "pid": _window_process_id(window),
        "left": int(getattr(window, "left", 0)),
        "top": int(getattr(window, "top", 0)),
        "width": int(getattr(window, "width", 0)),
        "height": int(getattr(window, "height", 0)),
        "minimized": bool(getattr(window, "isMinimized", False)),
        "maximized": bool(getattr(window, "isMaximized", False)),
    }


def capture_work_mode_layout():
    """Capture only already-open ChatGPT/VS Code windows before Work Mode moves them."""
    api = _windows_api()
    snapshots = []
    seen = set()
    for marker in ("chatgpt", "vscode"):
        for window in _matching_windows(api, marker):
            state = _window_state(window)
            identity = (state["title"], state["left"], state["top"], state["width"], state["height"])
            if state["title"] and identity not in seen:
                seen.add(identity)
                snapshots.append(state)
    return {"windows": snapshots}


def _restore_window_state(window, state):
    if bool(getattr(window, "isMinimized", False)) or bool(getattr(window, "isMaximized", False)):
        window.restore()
    window.moveTo(int(state["left"]), int(state["top"]))
    window.resizeTo(int(state["width"]), int(state["height"]))
    if state.get("maximized") and hasattr(window, "maximize"):
        window.maximize()
    elif state.get("minimized") and hasattr(window, "minimize"):
        window.minimize()


def restore_work_mode_layout(snapshot):
    """Restore prior geometry only for a still-visible, uniquely titled exact window."""
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get("windows"), list):
        return "No saved Work Mode window layout was available to restore."
    if not snapshot["windows"]:
        return "No previously open ChatGPT or VS Code windows needed restoration."
    api = _windows_api()
    restored, skipped = 0, 0
    for state in snapshot["windows"][:20]:
        if not isinstance(state, dict):
            skipped += 1
            continue
        title = str(state.get("title") or "").strip()
        if not title or len(title) > 180:
            skipped += 1
            continue
        saved_handle = state.get("hwnd")
        saved_pid = state.get("pid")
        if saved_handle and saved_pid:
            matches = [
                window for window in api.getAllWindows()
                if int(getattr(window, "_hWnd", 0) or 0) == int(saved_handle)
                and _window_process_id(window) == int(saved_pid)
                and int(getattr(window, "width", 0) or 0) > 0
                and int(getattr(window, "height", 0) or 0) > 0
            ]
        else:
            matches = [
                window for window in api.getAllWindows()
                if str(getattr(window, "title", "") or "").strip() == title
                and int(getattr(window, "width", 0) or 0) > 0
                and int(getattr(window, "height", 0) or 0) > 0
            ]
        if len(matches) != 1:
            skipped += 1
            continue
        try:
            _restore_window_state(matches[0], state)
            restored += 1
        except Exception:
            skipped += 1
    if restored and not skipped:
        return f"Restored the previous position of {restored} Work Mode window(s)."
    if restored:
        return f"Restored {restored} Work Mode window(s); {skipped} missing or ambiguous window(s) were left unchanged."
    return "No prior Work Mode windows could be safely identified for restoration."


def _apply_work_geometry(window, rect):
    x, y, width, height = rect
    if bool(getattr(window, "isMinimized", False)) or bool(getattr(window, "isMaximized", False)):
        window.restore()
    window.moveTo(x, y)
    window.resizeTo(width, height)
    actual = (
        int(getattr(window, "left", 0)), int(getattr(window, "top", 0)),
        int(getattr(window, "width", 0)), int(getattr(window, "height", 0)),
    )
    if any(abs(actual[index] - rect[index]) > 2 for index in range(4)):
        raise WindowLayoutUnavailable("Windows did not confirm the requested window geometry.")


def arrange_work_mode_windows(monitor_number=1):
    """Arrange one uniquely identified ChatGPT and VS Code window side by side."""
    monitors = _monitor_work_areas()
    if isinstance(monitor_number, bool) or not isinstance(monitor_number, int) or not 1 <= monitor_number <= len(monitors):
        raise ValueError(f"Monitor number must be between 1 and {len(monitors)}.")
    api = _windows_api()
    browser_matches = _matching_windows(api, "chatgpt")
    vscode_matches = _matching_windows(api, "vscode")
    if len(browser_matches) != 1:
        if not browser_matches:
            raise LookupError("The ChatGPT browser window is not visible yet.")
        raise LookupError("More than one ChatGPT browser window is visible; close duplicates and retry.")
    if len(vscode_matches) != 1:
        if not vscode_matches:
            raise LookupError("The Visual Studio Code window is not visible yet.")
        raise LookupError("More than one Visual Studio Code window is visible; close duplicates and retry.")
    browser, vscode = browser_matches[0], vscode_matches[0]
    if browser is vscode:
        raise LookupError("ChatGPT and VS Code must be separate windows.")
    before = (_window_state(browser), _window_state(vscode))
    monitor = monitors[monitor_number - 1]
    targets = (_layout_rect("left", monitor), _layout_rect("right", monitor))
    try:
        _apply_work_geometry(browser, targets[0])
        _apply_work_geometry(vscode, targets[1])
    except Exception as exc:
        for window, state in ((browser, before[0]), (vscode, before[1])):
            try:
                _restore_window_state(window, state)
            except Exception:
                pass
        if isinstance(exc, WindowLayoutUnavailable):
            raise
        raise WindowLayoutUnavailable(
            f"Work Mode could not arrange both windows safely ({type(exc).__name__})."
        ) from exc
    return (
        f"Work Mode arranged and verified ChatGPT on the left and VS Code on the right "
        f"of monitor {monitor_number} ({monitor['width']}×{monitor['height']} work area)."
    )
