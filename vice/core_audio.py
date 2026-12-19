"""Windows Core Audio endpoint identity and device-change notifications.

The stable endpoint identifier is read-only and opaque. It is preferred on
Windows 11 24H2+ when the endpoint exposes it; IMMDevice endpoint IDs are the
compatibility fallback. PortAudio still opens the capture stream, so callers
must map the resolved Core Audio friendly name to one unambiguous WASAPI input.
"""
from __future__ import annotations

import os
import threading
import weakref
from typing import Callable

_STABLE_ID_PROPERTY = "{1DA5D803-D492-4EDD-8C23-E0C0FFEE7F0E} 12"
_ACTIVE_CAPTURE_MONITORS = weakref.WeakSet()
_ACTIVE_CAPTURE_MONITORS_LOCK = threading.RLock()


class CoreAudioUnavailable(RuntimeError):
    """Raised when Windows Core Audio endpoint enumeration is unavailable."""


def _endpoint_record(device) -> dict | None:
    """Copy endpoint identity and display properties while its COM apartment is active."""
    name = str(device.FriendlyName or "").strip()
    endpoint_id = str(device.id or "").strip()
    if not name or not endpoint_id:
        return None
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
    return {
        "name": name,
        "endpoint_id": endpoint_id,
        "stable_id": stable_id or None,
        "identity_kind": identity_kind,
        "selector": f"coreaudio-{identity_kind}:{identity_value}",
    }


def get_default_capture_endpoint() -> dict | None:
    """Resolve Windows' actual default capture endpoint through IMMDeviceEnumerator.

    Voice commands use eConsole first. eCommunications is the fallback role.
    eMultimedia is deliberately not used for WASAPI stream routing.
    Returns None only when Core Audio support is unavailable or not on Windows.
    """
    if os.name != "nt":
        return None
    try:
        import comtypes
        from pycaw.constants import EDataFlow, ERole
        from pycaw.pycaw import AudioUtilities
    except ImportError:
        # Pycaw/comtypes are optional; callers may retain the PortAudio default.
        return None

    initialized = False
    enumerator = None
    raw_endpoint = None
    wrapped_device = None
    errors = []
    try:
        comtypes.CoInitialize()
        initialized = True
        enumerator = AudioUtilities.GetDeviceEnumerator()
        roles = (
            ("eConsole", ERole.eConsole.value),
            ("eCommunications", ERole.eCommunications.value),
        )
        for role_name, role_value in roles:
            try:
                raw_endpoint = enumerator.GetDefaultAudioEndpoint(
                    EDataFlow.eCapture.value, role_value
                )
                if raw_endpoint is None:
                    continue
                wrapped_device = AudioUtilities.CreateDevice(raw_endpoint)
                record = _endpoint_record(wrapped_device) if wrapped_device else None
                if record is not None:
                    record["default_role"] = role_name
                    return record
            except Exception as exc:
                errors.append(f"{role_name}: {exc}")
            finally:
                # Release each IMMDevice wrapper before trying another role.
                wrapped_device = None
                raw_endpoint = None
        detail = "; ".join(errors) if errors else "Windows returned no default capture endpoint."
        raise CoreAudioUnavailable(f"Could not resolve the Windows default microphone: {detail}")
    except CoreAudioUnavailable:
        raise
    except Exception as exc:
        raise CoreAudioUnavailable(
            f"Windows default capture endpoint lookup failed: {exc}"
        ) from exc
    finally:
        wrapped_device = None
        raw_endpoint = None
        enumerator = None
        if initialized:
            comtypes.CoUninitialize()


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
        # Read COM-backed properties before leaving the initialized apartment.
        return [
            record
            for device in devices
            if (record := _endpoint_record(device)) is not None
        ]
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


def get_wasapi_capture_endpoint_id(sd, device_index: int) -> str | None:
    """Read the IMMDevice endpoint ID behind one PortAudio WASAPI device.

    PortAudio's PaWasapi_GetIMMDevice returns a borrowed COM pointer owned by
    PortAudio. Take one temporary AddRef before wrapping it, then Release only
    that temporary reference. If the PortAudio build does not export the
    extension, return None so callers can use the guarded unique-name fallback.
    """
    if os.name != "nt":
        return None
    library = getattr(sd, "_lib", None)
    function = getattr(library, "PaWasapi_GetIMMDevice", None)
    if function is None:
        return None

    try:
        from ctypes import POINTER, byref, c_int, c_void_p, cast
        import comtypes
        from pycaw.api.mmdeviceapi import IMMDevice
    except ImportError:
        return None

    pointer = c_void_p()
    com_initialized = False
    device = None
    added_reference = False
    try:
        function.argtypes = [c_int, POINTER(c_void_p)]
        function.restype = c_int
        result = int(function(int(device_index), byref(pointer)))
        if result != 0 or not pointer.value:
            raise CoreAudioUnavailable(
                f"PortAudio could not expose WASAPI device {device_index} (error {result})."
            )
        comtypes.CoInitialize()
        com_initialized = True
        device = cast(pointer, POINTER(IMMDevice))
        device.AddRef()
        added_reference = True
        endpoint_id = str(device.GetId() or "").strip()
        if not endpoint_id:
            raise CoreAudioUnavailable(
                f"PortAudio WASAPI device {device_index} returned an empty endpoint ID."
            )
        return endpoint_id
    except CoreAudioUnavailable:
        raise
    except Exception as exc:
        raise CoreAudioUnavailable(
            f"Could not read the IMMDevice ID for WASAPI device {device_index}: {exc}"
        ) from exc
    finally:
        # Balance only the temporary AddRef; PortAudio retains its own reference.
        if added_reference and device is not None:
            try:
                device.Release()
            except Exception:
                pass
        if com_initialized:
            comtypes.CoUninitialize()


class _CaptureDeviceMonitor:
    """Keep the COM notification callback alive for the registered enumerator."""

    def __init__(self, enumerator, callback, comtypes):
        self._enumerator = enumerator
        self._callback = callback
        self._comtypes = comtypes
        self._closed = False

    def notify(self):
        """Signal this capture owner to close and reopen its stream."""
        if self._closed:
            return False
        callback = self._callback
        if not callable(callback):
            return False
        try:
            callback()
            return True
        except Exception:
            return False

    def close(self):
        if self._closed:
            return
        self._closed = True
        with _ACTIVE_CAPTURE_MONITORS_LOCK:
            _ACTIVE_CAPTURE_MONITORS.discard(self)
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


def notify_capture_device_change() -> int:
    """Ask every active capture stream to reopen after resume or device topology changes.

    The callbacks only set thread-safe Events; they do not call COM or manipulate
    PortAudio streams from the GUI/native-event thread.
    """
    with _ACTIVE_CAPTURE_MONITORS_LOCK:
        monitors = tuple(_ACTIVE_CAPTURE_MONITORS)
    notified = 0
    for monitor in monitors:
        if monitor.notify():
            notified += 1
    return notified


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
        from pycaw.constants import EDataFlow, ERole
        from pycaw.pycaw import AudioUtilities

        class CaptureNotifications(MMNotificationClient):
            def on_default_device_changed(
                self, flow, flow_id, role, role_id, default_device_id
            ):
                if (
                    flow_id == EDataFlow.eCapture.value
                    and role_id in {ERole.eConsole.value, ERole.eCommunications.value}
                ):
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
        with _ACTIVE_CAPTURE_MONITORS_LOCK:
            _ACTIVE_CAPTURE_MONITORS.add(monitor)
        return monitor
    except Exception:
        if initialized and comtypes is not None:
            try:
                comtypes.CoUninitialize()
            except Exception:
                pass
        return None
