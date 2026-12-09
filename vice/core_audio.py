"""Windows Core Audio endpoint identity and device-change notifications.

The stable endpoint identifier is read-only and opaque. It is preferred on
Windows 11 24H2+ when the endpoint exposes it; IMMDevice endpoint IDs are the
compatibility fallback. PortAudio still opens the capture stream, so callers
must map the resolved Core Audio friendly name to one unambiguous WASAPI input.
"""
from __future__ import annotations

import os
from typing import Callable

_STABLE_ID_PROPERTY = "{1DA5D803-D492-4EDD-8C23-E0C0FFEE7F0E} 12"


class CoreAudioUnavailable(RuntimeError):
    """Raised when Windows Core Audio endpoint enumeration is unavailable."""


def enumerate_capture_endpoints() -> list[dict]:
    """Return active Windows capture endpoints and opaque identity selectors."""
    if os.name != "nt":
        return []
    comtypes = None
    initialized = False
    devices = []
    try:
        import comtypes
        comtypes.CoInitialize()
        initialized = True
        from pycaw.constants import DEVICE_STATE, EDataFlow
        from pycaw.pycaw import AudioUtilities

        devices = AudioUtilities.GetAllDevices(
            data_flow=EDataFlow.eCapture.value,
            device_state=DEVICE_STATE.ACTIVE.value,
        ) or []
        endpoints = []
        # Read COM-backed properties before leaving the initialized apartment.
        for device in devices:
            name = str(device.FriendlyName or "").strip()
            endpoint_id = str(device.id or "").strip()
            if not name or not endpoint_id:
                continue
            properties = getattr(device, "properties", {}) or {}
            stable_id = properties.get(_STABLE_ID_PROPERTY)
            if not stable_id:
                stable_id = next(
                    (
                        value for key, value in properties.items()
                        if str(key).strip().upper() == _STABLE_ID_PROPERTY
                    ),
                    None,
                )
            stable_id = str(stable_id).strip() if stable_id else ""
            identity_kind = "stable" if stable_id else "endpoint"
            identity_value = stable_id if stable_id else endpoint_id
            endpoints.append({
                "name": name,
                "endpoint_id": endpoint_id,
                "stable_id": stable_id or None,
                "identity_kind": identity_kind,
                "selector": f"coreaudio-{identity_kind}:{identity_value}",
            })
        return endpoints
    except Exception as exc:
        raise CoreAudioUnavailable(f"Windows Core Audio enumeration failed: {exc}") from exc
    finally:
        # Release pycaw's COM-backed device wrappers while the apartment is active.
        if "device" in locals():
            del device
        devices.clear()
        if initialized and comtypes is not None:
            comtypes.CoUninitialize()


def resolve_capture_endpoint(selector: str) -> dict:
    """Resolve a saved stable-ID or endpoint-ID selector without name guessing."""
    value = str(selector or "").strip()
    if value.startswith("coreaudio-stable:"):
        kind, identity = "stable_id", value.partition(":")[2]
    elif value.startswith("coreaudio-endpoint:"):
        kind, identity = "endpoint_id", value.partition(":")[2]
    else:
        raise CoreAudioUnavailable("Unsupported Core Audio microphone selector.")
    if not identity:
        raise CoreAudioUnavailable("The saved Core Audio microphone identity is empty.")

    endpoints = enumerate_capture_endpoints()
    for endpoint in endpoints:
        if endpoint.get(kind) == identity:
            return endpoint
    raise CoreAudioUnavailable(
        "The saved microphone endpoint is not currently available. Reconnect it "
        "or select another microphone in Voice Settings."
    )


class _CaptureDeviceMonitor:
    """Keep the COM notification callback alive for the registered enumerator."""

    def __init__(self, enumerator, callback, comtypes):
        self._enumerator = enumerator
        self._callback = callback
        self._comtypes = comtypes
        self._closed = False

    def close(self):
        if self._closed:
            return
        self._closed = True
        try:
            self._enumerator.UnregisterEndpointNotificationCallback(self._client)
        except Exception:
            pass
        self._callback = None
        self._client = None
        self._enumerator = None
        if self._comtypes is not None:
            try:
                self._comtypes.CoUninitialize()
            except Exception:
                pass
            self._comtypes = None


def register_capture_device_notifications(callback: Callable[[], None]):
    """Register Core Audio notifications; return None if unavailable.

    Callback delivery is intentionally reduced to a signal. The caller should
    reopen its PortAudio stream outside the COM callback.
    """
    if os.name != "nt":
        return None
    comtypes = None
    initialized = False
    try:
        import comtypes
        comtypes.CoInitialize()
        initialized = True
        from pycaw.callbacks import MMNotificationClient
        from pycaw.constants import EDataFlow
        from pycaw.pycaw import AudioUtilities

        class CaptureNotifications(MMNotificationClient):
            def on_default_device_changed(
                self, flow, flow_id, role, role_id, default_device_id
            ):
                if flow_id == EDataFlow.eCapture.value:
                    callback()

            def on_device_added(self, added_device_id):
                callback()

            def on_device_removed(self, removed_device_id):
                callback()

            def on_device_state_changed(self, device_id, new_state, new_state_id):
                callback()

        enumerator = AudioUtilities.GetDeviceEnumerator()
        client = CaptureNotifications()
        enumerator.RegisterEndpointNotificationCallback(client)
        monitor = _CaptureDeviceMonitor(enumerator, callback, comtypes)
        monitor._client = client
        return monitor
    except Exception:
        if initialized and comtypes is not None:
            try:
                comtypes.CoUninitialize()
            except Exception:
                pass
        return None
