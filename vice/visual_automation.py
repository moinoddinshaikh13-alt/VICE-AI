"""Explicitly approved, local OCR-assisted clicks inside one foreground window."""
from __future__ import annotations
import re
import sys

_MAX_TEXT_CHARS = 100
_MAX_CAPTURE_PIXELS = 16_000_000
_MIN_WORD_CONFIDENCE = 65
_OCR_TIMEOUT_SECONDS = 8


class VisualAutomationUnavailable(RuntimeError):
    """The local screenshot/OCR/input provider is unavailable."""


def active_window_client_rect(hwnd: int) -> tuple[int, int, int, int]:
    """Return the foreground window client rectangle in screen coordinates."""
    if sys.platform != "win32":
        raise VisualAutomationUnavailable("Visual desktop automation is available only on Windows.")
    import ctypes
    from ctypes import wintypes

    class RECT(ctypes.Structure):
        _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                    ("right", wintypes.LONG), ("bottom", wintypes.LONG)]

    class POINT(ctypes.Structure):
        _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetClientRect.argtypes = (wintypes.HWND, ctypes.POINTER(RECT))
    user32.GetClientRect.restype = wintypes.BOOL
    user32.ClientToScreen.argtypes = (wintypes.HWND, ctypes.POINTER(POINT))
    user32.ClientToScreen.restype = wintypes.BOOL
    handle = wintypes.HWND(int(hwnd))
    client = RECT()
    if not user32.GetClientRect(handle, ctypes.byref(client)):
        raise VisualAutomationUnavailable("The approved window client area is unavailable.")
    top_left, bottom_right = POINT(client.left, client.top), POINT(client.right, client.bottom)
    if (not user32.ClientToScreen(handle, ctypes.byref(top_left))
            or not user32.ClientToScreen(handle, ctypes.byref(bottom_right))):
        raise VisualAutomationUnavailable("The approved window client area could not be located.")
    width, height = int(bottom_right.x - top_left.x), int(bottom_right.y - top_left.y)
    if width <= 0 or height <= 0:
        raise VisualAutomationUnavailable("The approved window has no visible client area.")
    return int(top_left.x), int(top_left.y), width, height


def _capture_client_image(rect: tuple[int, int, int, int]):
    try:
        from .image_processing import capture_screen_region
        return capture_screen_region(rect)
    except Exception as exc:
        raise VisualAutomationUnavailable("The approved window could not be captured locally.") from exc


def _tesseract_binary_available(command: str = "tesseract") -> bool:
    import os
    import shutil
    return bool(shutil.which(str(command)) or os.path.isfile(str(command)))


def _ocr_words(image):
    if not _tesseract_binary_available():
        raise VisualAutomationUnavailable(
            "The Tesseract OCR engine is not installed or not on PATH. Install the free Tesseract engine; no click was sent."
        )
    try:
        from .image_processing import tesseract_tsv
        return tesseract_tsv(
            image, timeout_seconds=_OCR_TIMEOUT_SECONDS, page_segmentation_mode=6
        )
    except Exception as exc:
        raise VisualAutomationUnavailable("Local OCR did not complete safely.") from exc


def _click_point(x: int, y: int) -> None:
    """Send one native Windows left-click after a PyAutoGUI-style corner failsafe."""
    if sys.platform != "win32":
        raise VisualAutomationUnavailable("Native mouse input is available only on Windows.")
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

    class INPUT_UNION(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT)]

    class INPUT(ctypes.Structure):
        _anonymous_ = ("payload",)
        _fields_ = [("type", wintypes.DWORD), ("payload", INPUT_UNION)]

    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.GetCursorPos.argtypes = (ctypes.POINTER(POINT),)
        user32.GetCursorPos.restype = wintypes.BOOL
        user32.GetSystemMetrics.argtypes = (ctypes.c_int,)
        user32.GetSystemMetrics.restype = ctypes.c_int
        user32.SetCursorPos.argtypes = (ctypes.c_int, ctypes.c_int)
        user32.SetCursorPos.restype = wintypes.BOOL
        user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
        user32.SendInput.restype = wintypes.UINT

        current = POINT()
        if not user32.GetCursorPos(ctypes.byref(current)):
            raise OSError(ctypes.get_last_error(), "GetCursorPos failed")
        left = user32.GetSystemMetrics(76)
        top = user32.GetSystemMetrics(77)
        width = user32.GetSystemMetrics(78)
        height = user32.GetSystemMetrics(79)
        corners = {
            (left, top), (left + width - 1, top),
            (left, top + height - 1), (left + width - 1, top + height - 1),
        }
        if (int(current.x), int(current.y)) in corners:
            raise VisualAutomationUnavailable(
                "Mouse fail-safe is active because the pointer is at a screen corner."
            )
        target_x, target_y = int(x), int(y)
        if not user32.SetCursorPos(target_x, target_y):
            raise OSError(ctypes.get_last_error(), "SetCursorPos failed")

        inputs = (INPUT * 2)()
        inputs[0].type = 0  # INPUT_MOUSE
        inputs[0].mi = MOUSEINPUT(0, 0, 0, 0x0002, 0, 0)  # LEFTDOWN
        inputs[1].type = 0
        inputs[1].mi = MOUSEINPUT(0, 0, 0, 0x0004, 0, 0)  # LEFTUP
        sent = int(user32.SendInput(2, inputs, ctypes.sizeof(INPUT)))
        if sent != 2:
            # Best-effort release if Windows accepted only the button-down event.
            user32.SendInput(1, ctypes.byref(inputs[1]), ctypes.sizeof(INPUT))
            error = VisualAutomationUnavailable(
                "Windows did not accept the complete mouse click. Inspect the application before retrying."
            )
            error.may_have_side_effect = sent > 0
            raise error
    except VisualAutomationUnavailable:
        raise
    except Exception as exc:
        error = VisualAutomationUnavailable("Native Windows mouse input could not be completed.")
        error.may_have_side_effect = True
        raise error from exc


def _exact_ocr_matches(data: dict, phrase: str) -> list[tuple[int, int, int, int]]:
    required = ("text", "conf", "left", "top", "width", "height", "block_num", "par_num", "line_num")
    if not isinstance(data, dict) or any(key not in data for key in required):
        raise VisualAutomationUnavailable("Local OCR returned incomplete word-boundary metadata.")
    count = len(data["text"])
    if count > 20_000 or any(not isinstance(data[key], (list, tuple)) or len(data[key]) != count for key in required):
        raise VisualAutomationUnavailable("Local OCR returned invalid or oversized word metadata.")
    tokens = [part.casefold() for part in re.split(r"\s+", str(phrase).strip()) if part]
    if not tokens:
        return []
    lines: dict[tuple, list[tuple[int, str, int, int, int, int]]] = {}
    for index in range(count):
        word = str(data["text"][index] or "").strip()
        if not word:
            continue
        try:
            confidence = float(data["conf"][index])
            left, top = int(data["left"][index]), int(data["top"][index])
            width, height = int(data["width"][index]), int(data["height"][index])
            key = (data["block_num"][index], data["par_num"][index], data["line_num"][index])
        except (TypeError, ValueError, OverflowError):
            continue
        if confidence < _MIN_WORD_CONFIDENCE or width <= 0 or height <= 0:
            continue
        lines.setdefault(key, []).append((index, word, left, top, width, height))
    matches = []
    for words in lines.values():
        words.sort(key=lambda item: item[0])
        for start in range(0, len(words) - len(tokens) + 1):
            if [item[1].casefold() for item in words[start:start + len(tokens)]] != tokens:
                continue
            selected = words[start:start + len(tokens)]
            x1, y1 = min(x[2] for x in selected), min(x[3] for x in selected)
            x2 = max(x[2] + x[4] for x in selected)
            y2 = max(x[3] + x[5] for x in selected)
            if x2 > x1 and y2 > y1:
                matches.append((x1, y1, x2, y2))
    return matches


def click_exact_text_in_foreground_window(
    title: str, hwnd: int, pid: int, phrase: str, *,
    expected_text: str = "", approved: bool = False, cancel_event=None,
) -> dict[str, str]:
    """Click one unique exact OCR phrase and optionally verify a new visible phrase.

    Only the target client area is captured, locally and in memory. No screenshot
    or OCR transcript is saved. Verification is limited to a distinct exact
    phrase that was absent before the click and appears uniquely afterward.
    """
    if not approved:
        raise PermissionError("Visual desktop interaction requires explicit approval.")
    if sys.platform != "win32":
        raise VisualAutomationUnavailable("Visual desktop automation is available only on Windows.")
    target_title = str(title or "").strip()
    needle = " ".join(str(phrase or "").split())
    expected = " ".join(str(expected_text or "").split())
    if not target_title or len(target_title) > 180:
        raise ValueError("A valid approved window title is required.")
    if not needle or len(needle) > _MAX_TEXT_CHARS or any(ord(ch) < 32 or ord(ch) == 127 for ch in needle):
        raise ValueError("Visible text must contain 1–100 printable characters.")
    if expected:
        if len(expected) > _MAX_TEXT_CHARS or any(ord(ch) < 32 or ord(ch) == 127 for ch in expected):
            raise ValueError("Expected visible text must contain 1–100 printable characters.")
        if expected.casefold() == needle.casefold():
            raise ValueError("Expected visible text must differ from the clicked text.")
    if cancel_event is not None and cancel_event.is_set():
        raise InterruptedError("Visual click was cancelled before screen capture.")

    from .windows_control import active_window_identity
    try:
        target_hwnd, target_pid = int(hwnd), int(pid)
    except (TypeError, ValueError) as exc:
        raise ValueError("A valid window handle and process ID are required.") from exc

    def same_window() -> bool:
        try:
            identity = active_window_identity()
            return bool(
                identity
                and str(identity.get("title") or "") == target_title
                and int(identity.get("hwnd", 0)) == target_hwnd
                and int(identity.get("pid", 0)) == target_pid
                and active_window_client_rect(target_hwnd) == rect
            )
        except Exception:
            return False

    identity = active_window_identity()
    if (not identity or str(identity.get("title") or "") != target_title
            or int(identity.get("hwnd", 0)) != target_hwnd
            or int(identity.get("pid", 0)) != target_pid):
        raise PermissionError("The approved application is no longer the foreground window.")
    rect = active_window_client_rect(target_hwnd)
    left, top, width, height = rect
    if left < 0 or top < 0 or width <= 0 or height <= 0 or width * height > _MAX_CAPTURE_PIXELS:
        raise VisualAutomationUnavailable("The approved window client area is outside safe capture bounds.")

    def capture_words():
        image = _capture_client_image(rect)
        try:
            if tuple(getattr(image, "size", ())) != (width, height):
                raise VisualAutomationUnavailable("Captured client-area dimensions did not match the approved window.")
            return _ocr_words(image)
        finally:
            close = getattr(image, "close", None)
            if callable(close):
                close()

    words_before = capture_words()
    if cancel_event is not None and cancel_event.is_set():
        raise InterruptedError("Visual click was cancelled before mouse input.")
    matches = _exact_ocr_matches(words_before, needle)
    if not matches:
        raise PermissionError("The exact requested text was not found in the approved window; no click was sent.")
    if len(matches) != 1:
        raise PermissionError("The requested text appears more than once; no click was sent.")
    expected_before = _exact_ocr_matches(words_before, expected) if expected else []
    if not same_window():
        raise PermissionError("The approved window changed during visual inspection; no click was sent.")

    x1, y1, x2, y2 = matches[0]
    x, y = left + (x1 + x2) // 2, top + (y1 + y2) // 2
    if not (left <= x < left + width and top <= y < top + height):
        raise PermissionError("The OCR target was outside the approved window client area.")
    if cancel_event is not None and cancel_event.is_set():
        raise InterruptedError("Visual click was cancelled before mouse input.")
    marker = getattr(cancel_event, "mark_side_effect_started", None)
    if callable(marker):
        marker()
    try:
        _click_point(x, y)
    except Exception as exc:
        error = VisualAutomationUnavailable("Mouse input could not be confirmed; inspect the application before retrying.")
        error.may_have_side_effect = True
        raise error from exc
    if cancel_event is not None and cancel_event.is_set():
        error = InterruptedError("Emergency Stop was requested during visual input; the click outcome may have changed.")
        error.may_have_side_effect = True
        raise error

    if expected and not expected_before and same_window():
        try:
            words_after = capture_words()
            if cancel_event is not None and cancel_event.is_set():
                error = InterruptedError("Emergency Stop was requested during visual verification; the click may have changed state.")
                error.may_have_side_effect = True
                raise error
            if same_window():
                expected_after = _exact_ocr_matches(words_after, expected)
                if len(expected_after) == 1:
                    return {
                        "status": "completed_verified",
                        "message": (
                            f"Clicked the unique visible text {needle!r}; the new visible text "
                            f"{expected!r} appeared and the visual postcondition was verified."
                        ),
                    }
        except InterruptedError:
            raise
        except Exception:
            # The click has already happened; verification failure must not trigger a retry.
            pass

    return {
        "status": "accepted_unverified",
        "message": (
            f"Clicked the unique visible text {needle!r}; "
            + (f"the expected text {expected!r} was not verified." if expected else "the application outcome remains unverified.")
        ),
    }
