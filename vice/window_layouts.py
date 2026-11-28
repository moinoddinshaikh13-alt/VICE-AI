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
