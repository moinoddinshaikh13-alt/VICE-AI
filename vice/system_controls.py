"""Narrow, optional Windows controls. Every mutation is invoked only after policy approval."""

import ntpath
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
    enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [enum_proc, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.EnumChildWindows.argtypes = [wintypes.HWND, enum_proc, wintypes.LPARAM]
    user32.EnumChildWindows.restype = wintypes.BOOL
    user32._vice_enum_proc = enum_proc
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetClassNameW.restype = ctypes.c_int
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
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetWindowRect.restype = wintypes.BOOL
    user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    user32.MonitorFromWindow.restype = wintypes.HANDLE
    return ctypes, wintypes, user32


def _process_image_path(process_id):
    """Read a process image path with query-only rights; never open it for mutation."""
    try:
        import ctypes
        from ctypes import wintypes
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        kernel32.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)
        ]
        kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
        handle = kernel32.OpenProcess(0x1000, False, int(process_id))
        if not handle:
            return None
        try:
            buffer = ctypes.create_unicode_buffer(32768)
            size = wintypes.DWORD(len(buffer))
            if not kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
                return None
            return str(buffer.value) or None
        finally:
            kernel32.CloseHandle(handle)
    except Exception:
        return None


def _process_application_user_model_id(process_id):
    """Read a packaged process AUMID with query-only rights when Windows exposes it."""
    try:
        import ctypes
        from ctypes import wintypes
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        getter = getattr(kernel32, "GetApplicationUserModelId", None)
        if getter is None:
            return None
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        getter.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.UINT), wintypes.LPWSTR]
        getter.restype = wintypes.LONG
        handle = kernel32.OpenProcess(0x1000, False, int(process_id))
        if not handle:
            return None
        try:
            length = wintypes.UINT(0)
            status = getter(handle, ctypes.byref(length), None)
            if status not in (122, 234) or not 1 <= int(length.value) <= 1024:
                return None
            buffer = ctypes.create_unicode_buffer(int(length.value))
            status = getter(handle, ctypes.byref(length), buffer)
            if status != 0:
                return None
            return str(buffer.value).strip() or None
        finally:
            kernel32.CloseHandle(handle)
    except Exception:
        return None


def _choose_child_process_identity(parent_pid, parent_path, parent_aumid, child_identities):
    """Prefer one unique packaged child process while preserving the top-level HWND."""
    unique = {}
    for item in child_identities or ():
        try:
            pid = int(item[0])
        except (TypeError, ValueError, IndexError):
            continue
        if pid and pid != int(parent_pid):
            unique[pid] = (pid, item[1], item[2])
    children = list(unique.values())
    packaged = [item for item in children if item[2]]
    if len(packaged) == 1:
        return packaged[0]
    if not parent_aumid and len(children) == 1:
        return children[0]
    return int(parent_pid), parent_path, parent_aumid


def _native_window_identity(hwnd, user32):
    """Return live title, HWND/PID and best-effort executable identity for a top-level window."""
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
    parent_pid = int(process_id.value)
    image_path = _process_image_path(parent_pid)
    app_user_model_id = _process_application_user_model_id(parent_pid)
    class_buffer = ctypes.create_unicode_buffer(256)
    try:
        user32.GetClassNameW(hwnd, class_buffer, len(class_buffer))
        class_name = str(class_buffer.value or "")
    except Exception:
        class_name = ""

    # UWP top-level frames are commonly owned by ApplicationFrameHost.exe.
    # Enumerate child HWNDs and prefer the actual packaged app process/AUMID;
    # keep the top-level HWND for later window actions.
    child_identities = []
    callback_type = getattr(
        user32, "_vice_enum_proc",
        ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM),
    )

    @callback_type
    def collect_child(child_hwnd, _):
        child_pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(child_hwnd, ctypes.byref(child_pid))
        child_value = int(child_pid.value)
        if child_value and child_value != parent_pid:
            child_path = _process_image_path(child_value)
            child_aumid = _process_application_user_model_id(child_value)
            if child_aumid or (
                child_path
                and ntpath.basename(child_path).casefold() != "applicationframehost.exe"
            ):
                child_identities.append((child_value, child_path, child_aumid))
        return True

    try:
        user32.EnumChildWindows(hwnd, collect_child, 0)
    except Exception:
        pass
    parent_pid, image_path, app_user_model_id = _choose_child_process_identity(
        parent_pid, image_path, app_user_model_id, child_identities,
    )

    return {
        "title": str(buffer.value), "hwnd": int(hwnd), "pid": int(parent_pid),
        "window_pid": int(process_id.value),
        "process_path": image_path,
        "process_name": ntpath.basename(image_path) if image_path else None,
        "app_user_model_id": app_user_model_id,
        "class_name": class_name,
    }


def list_visible_windows():
    """Return bounded visible top-level window identities for explicit disambiguation."""
    if sys.platform != "win32":
        raise RuntimeError("Visible-window discovery is available only on Windows.")
    ctypes, wintypes, user32 = _native_window_api()
    windows = []

    callback_type = getattr(
        user32, "_vice_enum_proc",
        ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM),
    )

    @callback_type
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
        return None


def _normalized_window_query(value):
    return " ".join(re.findall(r"[a-z0-9]+", str(value or "").casefold()))


def _window_matches_query(item, query):
    normalized = _normalized_window_query(query)
    if not normalized:
        return False
    title = _normalized_window_query(item.get("title"))
    process_value = item.get("process_name") or item.get("process_path") or ""
    process_name = _normalized_window_query(ntpath.splitext(ntpath.basename(str(process_value)))[0])
    query_tokens = set(normalized.split())
    return (
        normalized == title or normalized == process_name
        or query_tokens.issubset(set(title.split()))
        or query_tokens.issubset(set(process_name.split()))
    )


def _application_executable_match(
    item, executable_path=None, process_id=None, application_user_model_id=None,
    expected_application_name=None
):
    expected_aumid = str(application_user_model_id or "").strip()
    actual_aumid = str(item.get("app_user_model_id") or "").strip()
    if expected_aumid:
        # A packaged-app identity is stronger than the generic host process
        # (often ApplicationFrameHost.exe or explorer.exe).
        if actual_aumid and expected_aumid.casefold() == actual_aumid.casefold():
            return True
        # Windows Settings (windows.immersivecontrolpanel / ms-settings:) runs
        # inside SystemSettings.exe, which does not always expose a matching AUMID.
        if "immersivecontrolpanel" in expected_aumid.casefold():
            actual_path = str(item.get("process_path") or "").strip()
            if actual_path and ntpath.basename(actual_path).casefold() == "systemsettings.exe":
                return True
        return False
    expected_path = str(executable_path or "").strip()
    if expected_path:
        if expected_path.casefold().startswith("ms-settings:"):
            actual_path = str(item.get("process_path") or "").strip()
            return bool(actual_path and ntpath.basename(actual_path).casefold() == "systemsettings.exe")
        if ntpath.splitext(expected_path)[1].casefold() != ".exe":
            return False
        expected_name = ntpath.basename(expected_path).casefold()
        actual_path = str(item.get("process_path") or "").strip()
        if not actual_path:
            return False
        if (
            expected_name == "control.exe"
            and " ".join(re.findall(r"[a-z0-9]+", str(expected_application_name or "").casefold())) == "control panel"
        ):
            actual_name = ntpath.basename(actual_path).casefold()
            expected_root = ntpath.normcase(ntpath.dirname(ntpath.dirname(expected_path)))
            actual_normalized = ntpath.normcase(ntpath.normpath(actual_path))
            shell_host = actual_name in {"control.exe", "explorer.exe", "rundll32.exe"}
            under_windows_root = actual_normalized.startswith(expected_root.rstrip("\\") + "\\")
            title = " ".join(re.findall(r"[a-z0-9]+", str(item.get("title") or "").casefold()))
            if shell_host and under_windows_root and title == "control panel":
                return True
        # Explorer is a generic shell host for other apps; it cannot identify them.
        if expected_name == "explorer.exe":
            return False
        return (
            ntpath.normcase(ntpath.normpath(actual_path))
            == ntpath.normcase(ntpath.normpath(expected_path))
        )
    if process_id is not None:
        try:
            return int(item.get("pid", -1)) == int(process_id)
        except (TypeError, ValueError):
            return False
    return False


def wait_for_new_application_window(
    before, app_name, timeout_seconds=6.0, *, executable_path=None, process_id=None,
    application_user_model_id=None, expected_application_name=None
):
    """Detect a new app window, or a verified existing-window handoff by executable identity."""
    if before is None:
        return None
    expected = {
        token for token in re.findall(r"[a-z0-9]+", str(app_name or "").casefold())
        if len(token) >= 3 and token not in {"the", "app", "application"}
    }
    deadline = time.monotonic() + max(0.0, min(float(timeout_seconds), 60.0))
    while True:
        try:
            current = list_visible_windows()
        except Exception as exc:
            raise RuntimeError(
                f"VICE could not inspect visible windows while verifying the launch of {app_name}; "
                "the result is unknown, not a confirmed absence of a window."
            ) from exc
        new_matches, existing_matches = [], []
        for item in current:
            identity = (int(item["hwnd"]), int(item["pid"]), str(item["title"]))
            executable_match = _application_executable_match(
                item, executable_path=executable_path, process_id=process_id,
                application_user_model_id=application_user_model_id,
                expected_application_name=expected_application_name or app_name,
            )
            title_tokens = set(re.findall(r"[a-z0-9]+", identity[2].casefold()))
            # Require every meaningful app-name token in the title. A single
            # shared word (for example "Control" in an unrelated dialog) is
            # not enough evidence to associate a window with this launch.
            expected_aumid = str(application_user_model_id or "").strip()
            actual_aumid = str(item.get("app_user_model_id") or "").strip()
            aumid_conflict = bool(
                expected_aumid and actual_aumid
                and expected_aumid.casefold() != actual_aumid.casefold()
            )
            unresolved_shortcut = bool(
                executable_path
                and ntpath.splitext(str(executable_path))[1].casefold() == ".lnk"
                and not expected_aumid
                and process_id is None
            )
            has_strong_identity = bool(
                (expected_aumid or executable_path or process_id is not None)
                and not unresolved_shortcut
            )
            shell_host_title_match = bool(
                executable_path
                and ntpath.basename(str(executable_path)).casefold() in {"explorer.exe", "explorer"}
                and not expected_aumid
                and expected
                and expected.issubset(title_tokens)
            )
            title_match = bool(
                (not has_strong_identity or shell_host_title_match)
                and expected
                and expected.issubset(title_tokens)
                and not aumid_conflict
            )
            if shell_host_title_match and title_match and not unresolved_shortcut:
                # Packaged apps launched through Explorer may expose neither
                # their AUMID nor a distinct process path. A full app-title
                # match is therefore the available identity even when the
                # caller's pre-launch snapshot is empty or unavailable.
                existing_matches.append(item)
                continue
            if identity in before:
                # Reusing an already-running app is common for packaged apps
                # and shell handoffs. For unresolved .lnk shortcuts, only match
                # a BRAND-NEW window appearing after launch (never pre-existing
                # title matches) to avoid false positives.
                if executable_match or (title_match and not unresolved_shortcut):
                    existing_matches.append(item)
                continue
            if executable_match or title_match:
                new_matches.append(item)
        if len(new_matches) == 1:
            return new_matches[0]
        if len(new_matches) > 1:
            return {"ambiguous": True, "matches": new_matches[:5]}
        if time.monotonic() >= deadline:
            if len(existing_matches) == 1:
                return {**existing_matches[0], "already_open": True}
            if len(existing_matches) > 1:
                return {"ambiguous": True, "existing": True, "matches": existing_matches[:5]}
            return None
        time.sleep(0.15)


def resolve_visible_window(query, preferred_identity=None):
    """Resolve one live window, optionally using a previously verified exact identity."""
    value = str(query or "").strip()
    if not value:
        raise ValueError("A visible application name or window title is required.")
    windows = list_visible_windows()
    if isinstance(preferred_identity, dict):
        try:
            expected_hwnd = int(preferred_identity["hwnd"])
            expected_pid = int(preferred_identity["pid"])
        except (KeyError, TypeError, ValueError):
            raise RuntimeError("The saved recent-window identity is incomplete; ask the user to choose a window.")
        matches = [
            item for item in windows
            if int(item.get("hwnd", -1)) == expected_hwnd
            and int(item.get("pid", -1)) == expected_pid
            and str(item.get("title") or "").casefold()
            == str(preferred_identity.get("title") or "").casefold()
        ]
        if len(matches) != 1:
            raise RuntimeError("The saved recent window is no longer available; ask the user to choose a window.")
        live = matches[0]
        expected_path = str(preferred_identity.get("process_path") or "").strip()
        expected_aumid = str(preferred_identity.get("app_user_model_id") or "").strip()
        live_path = str(live.get("process_path") or "").strip()
        if expected_path and (
            not live_path
            or ntpath.normcase(ntpath.normpath(live_path))
            != ntpath.normcase(ntpath.normpath(expected_path))
        ):
            raise RuntimeError("The recent window now belongs to a different executable; no action was prepared.")
        live_aumid = str(live.get("app_user_model_id") or "").strip()
        if expected_aumid and (
            not live_aumid or live_aumid.casefold() != expected_aumid.casefold()
        ):
            raise RuntimeError("The recent window now belongs to a different packaged app; no action was prepared.")
        return live
    exact = [item for item in windows if str(item.get("title") or "").casefold() == value.casefold()]
    matches = exact if exact else [item for item in windows if _window_matches_query(item, value)]
    if not matches:
        raise RuntimeError(f"No visible window currently matches app or title '{value}'.")
    if len(matches) > 1:
        choices = "; ".join(
            f"{item['title']} (PID {item['pid']}, HWND {item['hwnd']})"
            for item in matches[:5]
        )
        raise RuntimeError(
            f"More than one visible window matches '{value}'. Ask the user to choose: {choices}"
        )
    return matches[0]


def _matches_approved_window_identity(
    live_identity, hwnd, title, expected_hwnd, expected_pid,
    expected_process_path=None, expected_app_user_model_id=None,
):
    """Fail closed if a reused HWND/PID no longer belongs to the approved app."""
    if live_identity is None:
        return False
    try:
        if (
            int(hwnd) != int(expected_hwnd)
            or int(live_identity.get("pid", -1)) != int(expected_pid)
            or str(live_identity.get("title") or "") != str(title)
        ):
            return False
    except (TypeError, ValueError):
        return False
    expected_path = str(expected_process_path or "").strip()
    expected_aumid = str(expected_app_user_model_id or "").strip()
    live_path = str(live_identity.get("process_path") or "").strip()
    live_aumid = str(live_identity.get("app_user_model_id") or "").strip()
    if expected_path:
        if not live_path or ntpath.normcase(ntpath.normpath(expected_path)) != ntpath.normcase(ntpath.normpath(live_path)):
            return False
    if expected_aumid:
        if not live_aumid or expected_aumid.casefold() != live_aumid.casefold():
            return False
    return True


def _select_exact_window_handle(matches, expected_hwnd=None):
    candidates = list(matches or ())
    if expected_hwnd is not None:
        try:
            candidates = [item for item in candidates if int(item) == int(expected_hwnd)]
        except (TypeError, ValueError):
            candidates = []
    if len(candidates) != 1:
        raise RuntimeError("The exact approved visible window is not uniquely available.")
    return candidates[0]


def _is_close_confirmation_window(item):
    if not isinstance(item, dict):
        return False
    if str(item.get("class_name") or "") == "#32770":
        return True
    return bool(re.search(
        r"\b(save|confirm|discard|unsaved|changes|overwrite)\b",
        str(item.get("title") or ""), re.I,
    ))


def _window_rect_matches_monitor(window_rect, monitor_rect):
    """Return whether a window exactly covers its monitor, not just its work area."""
    try:
        return all(
            int(getattr(window_rect, field)) == int(getattr(monitor_rect, field))
            for field in ("left", "top", "right", "bottom")
        )
    except (AttributeError, TypeError, ValueError):
        return False


def _window_is_fullscreen(hwnd, user32, ctypes, wintypes):
    """Verify borderless monitor coverage using the actual monitor bounds."""
    class MonitorInfo(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", wintypes.RECT),
            ("rcWork", wintypes.RECT),
            ("dwFlags", wintypes.DWORD),
        ]
    window_rect = wintypes.RECT()
    monitor_info = MonitorInfo()
    monitor_info.cbSize = ctypes.sizeof(MonitorInfo)
    monitor = user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
    if not monitor:
        return False
    user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MonitorInfo)]
    user32.GetMonitorInfoW.restype = wintypes.BOOL
    if not user32.GetWindowRect(hwnd, ctypes.byref(window_rect)):
        return False
    if not user32.GetMonitorInfoW(monitor, ctypes.byref(monitor_info)):
        return False
    return _window_rect_matches_monitor(window_rect, monitor_info.rcMonitor)


def _process_exit_state(pid):
    """Return True when a process exited, False when it remains, or None if unknown."""
    try:
        import psutil
        process = psutil.Process(int(pid))
        if not process.is_running():
            return True
        return process.status() == psutil.STATUS_ZOMBIE
    except (ValueError, TypeError):
        return None
    except Exception as exc:
        try:
            import psutil
            if isinstance(exc, psutil.NoSuchProcess):
                return True
            if isinstance(exc, psutil.AccessDenied):
                return None
        except Exception:
            pass
        return None


def _native_window_action(
    action, title, verification_timeout=2.0, expected_hwnd=None, expected_pid=None,
    expected_process_path=None, expected_app_user_model_id=None,
):
    """Control a uniquely titled visible window using native Win32 APIs.

    This avoids making a third-party pygetwindow installation a hard
    prerequisite for Settings, Explorer and other shell-owned windows.
    """
    if sys.platform != "win32":
        raise RuntimeError("Native Windows window control is available only on Windows.")
    ctypes, wintypes, user32 = _native_window_api()
    matches = []

    callback_type = getattr(
        user32, "_vice_enum_proc",
        ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM),
    )

    @callback_type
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
    # Identical titles are common (for example, two untitled Notepad windows).
    # When an approval includes HWND, select that exact handle rather than
    # rejecting or guessing among otherwise identical titles.
    hwnd = _select_exact_window_handle(matches, expected_hwnd)
    live_identity = _native_window_identity(hwnd, user32)
    if expected_hwnd is not None or expected_pid is not None:
        try:
            expected_hwnd = int(expected_hwnd)
            expected_pid = int(expected_pid)
        except (TypeError, ValueError) as exc:
            raise PermissionError("Approved window identity is invalid.") from exc
        if not _matches_approved_window_identity(
            live_identity, hwnd, title, expected_hwnd, expected_pid,
            expected_process_path=expected_process_path,
            expected_app_user_model_id=expected_app_user_model_id,
        ):
            raise PermissionError(
                "The approved window identity changed or became stale. No window action was sent."
            )
    if action in {"new_tab", "close_tab", "fullscreen"}:
        process_name = ntpath.basename(str(live_identity.get("process_path") or "")).casefold()
        browsers = {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe", "vivaldi.exe"}
        if action in {"new_tab", "close_tab"} and process_name not in browsers:
            raise PermissionError("Tab actions are supported only for a verified browser window.")
        if not hasattr(user32, "keybd_event"):
            raise RuntimeError("Windows keyboard input is unavailable for this window action.")
        if not user32.SetForegroundWindow(hwnd) and user32.GetForegroundWindow() != hwnd:
            raise PermissionError("Windows would not foreground the exact approved browser/window; no shortcut was sent.")
        time.sleep(0.1)
        if user32.GetForegroundWindow() != hwnd:
            raise PermissionError("The foreground window changed before the approved shortcut; no keystrokes were sent.")
        if action == "fullscreen":
            if _window_is_fullscreen(hwnd, user32, ctypes, wintypes):
                return (True, f"Fullscreen is already active for '{title}'.")
            user32.keybd_event(0x7A, 0, 0, 0)
            user32.keybd_event(0x7A, 0, 0x0002, 0)
            fullscreen_deadline = time.monotonic() + max(0.5, min(float(verification_timeout), 5.0))
            while time.monotonic() < fullscreen_deadline:
                if _window_is_fullscreen(hwnd, user32, ctypes, wintypes):
                    return (True, f"Fullscreen state verified for '{title}'.")
                time.sleep(0.1)
            return (False, f"Fullscreen shortcut was sent to '{title}', but monitor-sized fullscreen state was not observed.")
        shortcut = (0x11, 0x54 if action == "new_tab" else 0x57)
        for key in shortcut:
            user32.keybd_event(key, 0, 0, 0)
        for key in reversed(shortcut):
            user32.keybd_event(key, 0, 0x0002, 0)
        return (False, f"Browser {action.replace('_', ' ')} shortcut was sent to '{title}', but VICE cannot independently verify the tab count.")

    if action == "terminate":
        if not expected_pid:
            raise PermissionError("Process termination requires an approved exact PID.")
        try:
            import psutil
            process = psutil.Process(int(expected_pid))
            live_path = str(process.exe() or "")
            if expected_process_path:
                if not live_path or ntpath.normcase(ntpath.normpath(live_path)) != ntpath.normcase(ntpath.normpath(str(expected_process_path))):
                    raise PermissionError("The approved process path no longer matches. No process was terminated.")
            elif expected_app_user_model_id:
                if _process_application_user_model_id(int(expected_pid)).casefold() != str(expected_app_user_model_id).casefold():
                    raise PermissionError("The approved packaged-app identity no longer matches.")
            else:
                raise PermissionError("Process termination requires a verified executable path or AUMID.")
            process.terminate()
            process.wait(timeout=max(0.5, min(float(verification_timeout), 10.0)))
            if process.is_running():
                raise RuntimeError("Windows accepted termination, but the approved process is still running.")
            return f"Process termination verified for '{title}' (PID {expected_pid})."
        except psutil.TimeoutExpired as exc:
            raise RuntimeError("The approved process did not exit before the verification deadline.") from exc
        except psutil.AccessDenied as exc:
            raise PermissionError(
                "Windows denied access to the approved process. It may be running elevated; "
                "VICE did not bypass Windows permissions or terminate it."
            ) from exc

    if action == "close":
        # WM_CLOSE asks the target application to close normally. It allows
        # unsaved-document prompts and never terminates the owning process.
        if not user32.PostMessageW(hwnd, 0x0010, 0, 0):
            error = ctypes.get_last_error()
            if error == 5:
                raise PermissionError(
                    "Windows denied the close request, possibly because the application is elevated. "
                    "VICE did not bypass the Windows integrity boundary."
                )
            raise RuntimeError("Windows refused the normal close request.")
    else:
        commands = {"minimize": 6, "maximize": 3, "restore": 1, "activate": 9}
        user32.ShowWindow(hwnd, commands[action])
        if action == "activate":
            foregrounded = bool(user32.SetForegroundWindow(hwnd))
            if not foregrounded and user32.GetForegroundWindow() != hwnd:
                raise PermissionError(
                    "Windows refused to foreground the exact approved window. "
                    "It may be elevated or subject to foreground restrictions; VICE did not bypass them."
                )

    close_process_state = None
    deadline = time.monotonic() + max(0.0, min(float(verification_timeout), 5.0))
    while True:
        if action == "close":
            verified = not bool(user32.IsWindow(hwnd))
            if verified:
                # Some applications replace the document window with a modal
                # save/confirmation dialog. Do not report a clean close while
                # a newly visible confirmation owned by the same process waits.
                try:
                    remaining = [
                        item for item in list_visible_windows()
                        if int(item.get("pid", -1)) == int(expected_pid or live_identity["pid"])
                        and int(item.get("hwnd", -1)) != int(hwnd)
                    ]
                except Exception:
                    remaining = []
                prompts = [item for item in remaining if _is_close_confirmation_window(item)]
                if prompts:
                    prompt = str(prompts[0].get("title") or "a confirmation dialog")[:160]
                    raise RuntimeError(
                        f"'{title}' is waiting for {prompt}. VICE did not force-close the application; "
                        "resolve the prompt and ask again."
                    )
                if not remaining:
                    close_process_state = _process_exit_state(
                        expected_pid if expected_pid is not None else live_identity.get("pid")
                    )
                    verified = close_process_state is True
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
            if action == "close" and close_process_state is False:
                raise RuntimeError(
                    f"The window '{title}' disappeared, but its process is still running. "
                    "It may have closed to the system tray; VICE cannot confirm that the application exited."
                )
            if action == "close" and close_process_state is None:
                raise PermissionError(
                    f"The window '{title}' disappeared, but Windows did not allow VICE to verify process exit. "
                    "The application may still be running in the background or system tray."
                )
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


def window_action(
    action, title, verification_timeout=2.0, expected_hwnd=None, expected_pid=None,
    expected_process_path=None, expected_app_user_model_id=None,
):
    allowed = {"minimize", "maximize", "restore", "activate", "close", "new_tab", "close_tab", "fullscreen", "terminate"}
    if action not in allowed:
        raise ValueError("Unsupported application/window action.")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("An exact non-empty window title is required.")
    if sys.platform == "win32":
        if expected_hwnd is None and expected_pid is None:
            return _native_window_action(action, title, verification_timeout)
        return _native_window_action(
            action, title, verification_timeout,
            expected_hwnd=expected_hwnd, expected_pid=expected_pid,
            expected_process_path=expected_process_path,
            expected_app_user_model_id=expected_app_user_model_id,
        )

    if action in {"new_tab", "close_tab", "fullscreen", "terminate"}:
        raise RuntimeError("This operation requires the verified native Windows window/process adapter.")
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
