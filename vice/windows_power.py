"""Windows suspend/resume notifications for resilient microphone capture."""
from __future__ import annotations

import ctypes
import logging
import os

from .core_audio import notify_capture_device_change

logger = logging.getLogger(__name__)

WM_POWERBROADCAST = 0x0218
PBT_APMSUSPEND = 0x0004
PBT_APMRESUMECRITICAL = 0x0006
PBT_APMRESUMESUSPEND = 0x0007
PBT_APMRESUMEAUTOMATIC = 0x0012
_RESUME_EVENTS = {
    PBT_APMRESUMECRITICAL,
    PBT_APMRESUMESUSPEND,
    PBT_APMRESUMEAUTOMATIC,
}

try:
    from PySide6.QtCore import QAbstractNativeEventFilter, QTimer
    _QT_NATIVE_FILTER_AVAILABLE = True
except ImportError:
    QAbstractNativeEventFilter = object
    QTimer = None
    _QT_NATIVE_FILTER_AVAILABLE = False


def classify_power_broadcast(message: int, power_event: int) -> str | None:
    """Return a normalized suspend/resume event for a WM_POWERBROADCAST message."""
    if int(message) != WM_POWERBROADCAST:
        return None
    event = int(power_event)
    if event == PBT_APMSUSPEND:
        return "suspend"
    if event in _RESUME_EVENTS:
        return "resume"
    return None


class WindowsPowerEventFilter(QAbstractNativeEventFilter):
    """Debounce Windows resume notifications and resignal active capture streams."""

    def __init__(self):
        super().__init__()
        self._resume_pending = False
        self._suspended = False

    def nativeEventFilter(self, event_type, message):
        if os.name != "nt":
            return False, 0
        try:
            from ctypes.wintypes import MSG
            pointer = ctypes.c_void_p(int(message))
            native_message = ctypes.cast(pointer, ctypes.POINTER(MSG)).contents
            event = classify_power_broadcast(native_message.message, native_message.wParam)
        except Exception:
            logger.debug("Could not inspect Windows power notification.", exc_info=True)
            return False, 0

        if event == "suspend":
            self._suspended = True
            logger.info("Windows suspend notification received; capture streams will resynchronize after resume.")
        elif event == "resume":
            self._suspended = False
            if not self._resume_pending:
                self._resume_pending = True
                # Windows may report several resume variants while audio endpoints
                # and network interfaces are still becoming available.
                QTimer.singleShot(1500, self._resynchronize_capture)
        return False, 0

    def _resynchronize_capture(self):
        self._resume_pending = False
        notified = notify_capture_device_change()
        logger.info(
            "Windows resume capture resynchronization signalled %d active capture stream(s).",
            notified,
        )


def install_windows_power_monitor(application):
    """Install the native power-event filter only on supported Windows Qt sessions."""
    if os.name != "nt" or not _QT_NATIVE_FILTER_AVAILABLE:
        return None
    monitor = WindowsPowerEventFilter()
    application.installNativeEventFilter(monitor)
    application.aboutToQuit.connect(
        lambda: application.removeNativeEventFilter(monitor)
    )
    return monitor
