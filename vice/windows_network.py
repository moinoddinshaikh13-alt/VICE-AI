"""Native Windows network-topology change detection for safe VICE resynchronization.

The IP Helper callbacks do no network I/O and never touch Qt widgets. They
only emit a Qt signal; the GUI thread debounces it and refreshes local service
state without replaying interrupted external actions.
"""
from __future__ import annotations

import ctypes
import logging
import os
from typing import Any

from PySide6.QtCore import QObject, Signal

logger = logging.getLogger(__name__)
_AF_UNSPEC = 0
_NO_ERROR = 0


class WindowsNetworkChangeMonitor(QObject):
    """Observe interface, unicast-address and route changes using IP Helper."""

    network_changed = Signal()

    def __init__(self, parent=None, *, iphlpapi=None, ctypes_module=ctypes):
        super().__init__(parent)
        if os.name != "nt":
            raise OSError("Windows network notifications are available only on Windows.")
        self._ctypes = ctypes_module
        self._iphlpapi = iphlpapi or ctypes_module.WinDLL("iphlpapi.dll")
        self._handles: list[Any] = []
        self._closed = False
        convention = getattr(ctypes_module, "WINFUNCTYPE", ctypes_module.CFUNCTYPE)
        callback_type = convention(
            None, ctypes_module.c_void_p, ctypes_module.c_void_p, ctypes_module.c_int
        )

        def on_native_change(_context, _row, _notification_type):
            # IP Helper invokes this callback on a native thread. Do not call
            # COM, PortAudio, Playwright, sockets or widget methods here.
            if not self._closed:
                self.network_changed.emit()

        self._native_callback = callback_type(on_native_change)
        cancel = self._iphlpapi.CancelMibChangeNotify2
        cancel.argtypes = [ctypes_module.c_void_p]
        cancel.restype = ctypes_module.c_uint32

        registrations = (
            "NotifyIpInterfaceChange",
            "NotifyUnicastIpAddressChange",
            "NotifyRouteChange2",
        )
        try:
            for name in registrations:
                notify = getattr(self._iphlpapi, name)
                notify.argtypes = [
                    ctypes_module.c_ushort,
                    callback_type,
                    ctypes_module.c_void_p,
                    ctypes_module.c_ubyte,
                    ctypes_module.POINTER(ctypes_module.c_void_p),
                ]
                notify.restype = ctypes_module.c_uint32
                handle = ctypes_module.c_void_p()
                status = int(notify(
                    _AF_UNSPEC, self._native_callback, None, 0,
                    ctypes_module.byref(handle),
                ))
                if status != _NO_ERROR or not handle.value:
                    raise OSError(
                        f"{name} registration failed with Windows status {status}."
                    )
                self._handles.append(handle)
        except Exception:
            self.close()
            raise

    def close(self):
        """Cancel every native notification handle; safe to call more than once."""
        if self._closed:
            return
        self._closed = True
        cancel = self._iphlpapi.CancelMibChangeNotify2
        for handle in tuple(self._handles):
            try:
                status = int(cancel(handle))
                if status != _NO_ERROR:
                    logger.warning(
                        "Windows network notification cancellation returned status %d.",
                        status,
                    )
            except Exception:
                logger.warning("Could not cancel a Windows network notification handle.")
        self._handles.clear()


def install_windows_network_monitor(application=None):
    """Install native network notifications on Windows; degrade safely elsewhere."""
    if os.name != "nt":
        return None
    try:
        monitor = WindowsNetworkChangeMonitor(application)
        if application is not None:
            application.aboutToQuit.connect(monitor.close)
        return monitor
    except Exception as exc:
        logger.warning(
            "Windows network-change monitoring is unavailable (%s); VICE will continue without it.",
            type(exc).__name__,
        )
        return None
