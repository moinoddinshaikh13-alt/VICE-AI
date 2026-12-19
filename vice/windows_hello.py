"""Fail-closed Windows Hello user-consent verification for sensitive VICE actions.

Uses the documented desktop IUserConsentVerifierInterop API. A successful
result means Windows verified the currently signed-in user; it is not a
persistent credential and is never cached by VICE.
"""
from __future__ import annotations

import ctypes
import os
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Any

_WINDOWS_BUILD_MINIMUM = 22000
_USER_CONSENT_VERIFIER_RUNTIME_CLASS = (
    "Windows.Security.Credentials.UI.UserConsentVerifier"
)
_IID_USER_CONSENT_VERIFIER_INTEROP = "39e050c3-4e74-441a-8dc0-b81104df949c"
_IID_ASYNC_OPERATION_RESULT = "fd596ffd-2318-558f-9dbe-d21df43764a5"
_IID_ASYNC_COMPLETED_HANDLER = "0cffc6c9-4c2b-5cd4-b38c-7b8df3ff5afb"

# Only operations with a material privacy, destructive, security or external
# consequence require device re-authentication in addition to normal approval.
# Ordinary app/window controls and harmless local reads never reach this gate.
WINDOWS_HELLO_REQUIRED_OPERATIONS = frozenset({
    "recycle_file",
    "capture_screenshot",
    "ocr_image",
    "browser_allow_domain",
    "browser_session_persistence",
    "browser_session_clear",
    "browser_join_meeting",
    "enable_camera",
    "enable_microphone",
    "share_screen",
    "send_email",
    "send_message",
    "submit_form",
    "make_payment",
    "install_software",
    "delete_file",
    "browser_download",
    "browser_upload",
})


@dataclass(frozen=True)
class WindowsHelloResult:
    verified: bool
    status: str
    message: str


def requires_windows_hello(operation: str) -> bool:
    """Return whether this operation needs Windows Hello in addition to approval."""
    return str(operation or "").strip().lower() in WINDOWS_HELLO_REQUIRED_OPERATIONS


def _activation_failure_result(hresult: int) -> WindowsHelloResult:
    """Explain desktop-factory incompatibility without weakening the auth gate."""
    if int(hresult) == -2147467262:  # E_NOINTERFACE
        return WindowsHelloResult(
            False, "interface_unavailable",
            "Windows did not expose the documented desktop Windows Hello interface to VICE. "
            "The sensitive action was blocked; no fallback authentication was attempted.",
        )
    return WindowsHelloResult(
        False, "unavailable",
        "Windows Hello desktop verification is unavailable on this device. The sensitive action was blocked.",
    )


def _result_message(result_code: int) -> tuple[bool, str]:
    messages = {
        0: (True, "Windows Hello verified your identity."),
        1: (False, "No Windows Hello verification device is available."),
        2: (False, "Windows Hello is not configured for this Windows account."),
        3: (False, "Windows policy currently disables user verification."),
        4: (False, "The Windows Hello device is busy. Try again."),
        5: (False, "Windows Hello reported too many failed attempts."),
        6: (False, "Windows Hello verification was cancelled."),
    }
    return messages.get(
        int(result_code),
        (False, "Windows Hello returned an unsupported verification result."),
    )


def _guid_type(ctypes_module: Any):
    class GUID(ctypes_module.Structure):
        _fields_ = [
            ("Data1", ctypes_module.c_uint32),
            ("Data2", ctypes_module.c_uint16),
            ("Data3", ctypes_module.c_uint16),
            ("Data4", ctypes_module.c_ubyte * 8),
        ]

    def make_guid(value: str):
        parsed = uuid.UUID(value)
        return GUID.from_buffer_copy(parsed.bytes_le)

    return GUID, make_guid


def _com_method(ctypes_module: Any, pointer: Any, index: int, restype: Any, argtypes: list[Any]):
    vtable = ctypes_module.cast(
        pointer, ctypes_module.POINTER(ctypes_module.POINTER(ctypes_module.c_void_p))
    ).contents
    address = vtable[index]
    if not address:
        raise OSError("Windows Hello returned an incomplete COM interface.")
    convention = getattr(ctypes_module, "WINFUNCTYPE", ctypes_module.CFUNCTYPE)
    return convention(restype, ctypes_module.c_void_p, *argtypes)(address)


def _release_com(ctypes_module: Any, pointer: Any) -> None:
    if pointer:
        try:
            _com_method(ctypes_module, pointer, 2, ctypes_module.c_uint32, [])(pointer)
        except Exception:
            pass


def _native_verify(
    hwnd: int,
    message: str,
    *,
    timeout_seconds: float,
    cancel_event: threading.Event | None,
) -> WindowsHelloResult:
    if os.name != "nt":
        return WindowsHelloResult(False, "unsupported_platform", "Windows Hello is available only on Windows.")
    if not isinstance(hwnd, int) or hwnd <= 0:
        return WindowsHelloResult(False, "invalid_window", "VICE could not identify its active desktop window.")
    if not isinstance(message, str) or not message.strip() or len(message) > 300:
        return WindowsHelloResult(False, "invalid_message", "The Windows Hello request message is invalid.")
    if not 1 <= float(timeout_seconds) <= 180:
        return WindowsHelloResult(False, "invalid_timeout", "The Windows Hello timeout is outside the supported range.")

    try:
        build = int(__import__("sys").getwindowsversion().build)
    except Exception:
        build = 0
    if build < _WINDOWS_BUILD_MINIMUM:
        return WindowsHelloResult(
            False, "unsupported_windows_build",
            "Windows Hello desktop verification requires Windows 11 build 22000 or newer.",
        )

    ctypes_module = ctypes
    try:
        combase = ctypes_module.WinDLL("combase.dll")
        user32 = ctypes_module.WinDLL("user32.dll")
        user32.IsWindow.argtypes = [ctypes_module.c_void_p]
        user32.IsWindow.restype = ctypes_module.c_int
        if not user32.IsWindow(ctypes_module.c_void_p(hwnd)):
            return WindowsHelloResult(False, "invalid_window", "VICE's desktop window is no longer available.")

        GUID, make_guid = _guid_type(ctypes_module)
        hstring_type = ctypes_module.c_void_p
        HRESULT = ctypes_module.c_long
        ULONG = ctypes_module.c_uint32
        convention = getattr(ctypes_module, "WINFUNCTYPE", ctypes_module.CFUNCTYPE)

        combase.RoInitialize.argtypes = [ctypes_module.c_uint32]
        combase.RoInitialize.restype = HRESULT
        combase.RoUninitialize.argtypes = []
        combase.RoUninitialize.restype = None
        combase.WindowsCreateString.argtypes = [
            ctypes_module.c_wchar_p, ctypes_module.c_uint32,
            ctypes_module.POINTER(hstring_type),
        ]
        combase.WindowsCreateString.restype = HRESULT
        combase.WindowsDeleteString.argtypes = [hstring_type]
        combase.WindowsDeleteString.restype = HRESULT
        combase.RoGetActivationFactory.argtypes = [
            hstring_type, ctypes_module.POINTER(GUID),
            ctypes_module.POINTER(ctypes_module.c_void_p),
        ]
        combase.RoGetActivationFactory.restype = HRESULT

        initialized = False
        class_hstring = hstring_type()
        message_hstring = hstring_type()
        factory = ctypes_module.c_void_p()
        operation = ctypes_module.c_void_p()
        handler_object = None
        try:
            init_result = int(combase.RoInitialize(1))  # RO_INIT_MULTITHREADED
            if init_result in (0, 1):
                initialized = True
            elif init_result != -2147417850:  # RPC_E_CHANGED_MODE
                return WindowsHelloResult(False, "initialization_failed", "Windows Hello could not initialize the Windows Runtime.")

            class_name = _USER_CONSENT_VERIFIER_RUNTIME_CLASS
            hr = int(combase.WindowsCreateString(class_name, len(class_name.encode("utf-16-le")) // 2, ctypes_module.byref(class_hstring)))
            if hr < 0:
                return WindowsHelloResult(False, "initialization_failed", "Windows Hello could not prepare its runtime class.")
            hr = int(combase.WindowsCreateString(message, len(message.encode("utf-16-le")) // 2, ctypes_module.byref(message_hstring)))
            if hr < 0:
                return WindowsHelloResult(False, "initialization_failed", "Windows Hello could not prepare the verification message.")

            interop_iid = make_guid(_IID_USER_CONSENT_VERIFIER_INTEROP)
            hr = int(combase.RoGetActivationFactory(
                class_hstring, ctypes_module.byref(interop_iid), ctypes_module.byref(factory)
            ))
            if hr < 0 or not factory.value:
                return _activation_failure_result(hr)

            async_iid = make_guid(_IID_ASYNC_OPERATION_RESULT)
            request = _com_method(
                ctypes_module, factory, 6, HRESULT,
                [ctypes_module.c_void_p, hstring_type, ctypes_module.POINTER(GUID),
                 ctypes_module.POINTER(ctypes_module.c_void_p)],
            )
            hr = int(request(
                factory, ctypes_module.c_void_p(hwnd), message_hstring,
                ctypes_module.byref(async_iid), ctypes_module.byref(operation),
            ))
            if hr < 0 or not operation.value:
                return WindowsHelloResult(False, "request_failed", "Windows Hello could not start identity verification.")

            completed = threading.Event()
            callback_state = {"async_status": None}
            handler_iid_bytes = make_guid(_IID_ASYNC_COMPLETED_HANDLER)
            iid_unknown = uuid.UUID("00000000-0000-0000-c000-000000000046").bytes_le

            class Handler(ctypes_module.Structure):
                _fields_ = [("lpVtbl", ctypes_module.POINTER(ctypes_module.c_void_p))]

            ref_count = {"value": 1}

            def query_interface(this, riid, output):
                if not riid or not output:
                    return HRESULT(-2147467261).value  # E_POINTER
                requested = ctypes_module.string_at(riid, 16)
                if requested not in (iid_unknown, bytes(handler_iid_bytes)):
                    output[0] = None
                    return HRESULT(-2147467262).value  # E_NOINTERFACE
                output[0] = this
                ref_count["value"] += 1
                return 0

            def add_ref(_this):
                ref_count["value"] += 1
                return ULONG(ref_count["value"]).value

            def release(_this):
                ref_count["value"] = max(0, ref_count["value"] - 1)
                return ULONG(ref_count["value"]).value

            def invoke(_this, _async_operation, async_status):
                callback_state["async_status"] = int(async_status)
                completed.set()
                return 0

            qi_type = convention(HRESULT, ctypes_module.c_void_p,
                                 ctypes_module.POINTER(GUID),
                                 ctypes_module.POINTER(ctypes_module.c_void_p))
            ref_type = convention(ULONG, ctypes_module.c_void_p)
            invoke_type = convention(HRESULT, ctypes_module.c_void_p,
                                     ctypes_module.c_void_p, ctypes_module.c_int32)
            callback_functions = (
                qi_type(query_interface), ref_type(add_ref), ref_type(release),
                invoke_type(invoke),
            )
            vtable = (ctypes_module.c_void_p * 4)(
                *(ctypes_module.cast(fn, ctypes_module.c_void_p).value for fn in callback_functions)
            )
            handler_object = Handler(ctypes_module.cast(vtable, ctypes_module.POINTER(ctypes_module.c_void_p)))
            handler_pointer = ctypes_module.cast(ctypes_module.byref(handler_object), ctypes_module.c_void_p)

            # IAsyncOperation<T> inherits IAsyncInfo (6 + 5 vtable entries);
            # put_Completed is therefore slot 11 and GetResults is slot 13.
            set_completed = _com_method(
                ctypes_module, operation, 11, HRESULT, [ctypes_module.c_void_p]
            )
            hr = int(set_completed(operation, handler_pointer))
            if hr < 0:
                return WindowsHelloResult(False, "callback_failed", "Windows Hello could not monitor the verification result.")

            deadline = time.monotonic() + float(timeout_seconds)
            while not completed.wait(0.1):
                if cancel_event is not None and cancel_event.is_set():
                    cancel = _com_method(ctypes_module, operation, 9, HRESULT, [])
                    cancel(operation)
                    return WindowsHelloResult(False, "cancelled", "Windows Hello verification was cancelled because VICE was stopped.")
                if time.monotonic() >= deadline:
                    cancel = _com_method(ctypes_module, operation, 9, HRESULT, [])
                    cancel(operation)
                    return WindowsHelloResult(False, "timeout", "Windows Hello verification timed out. The action was blocked.")

            async_status = callback_state["async_status"]
            if async_status != 1:  # AsyncStatus.Completed
                return WindowsHelloResult(False, "operation_incomplete", "Windows Hello verification did not complete successfully.")

            get_results = _com_method(
                ctypes_module, operation, 13, HRESULT, [ctypes_module.POINTER(ctypes_module.c_int32)]
            )
            result_code = ctypes_module.c_int32()
            hr = int(get_results(operation, ctypes_module.byref(result_code)))
            if hr < 0:
                return WindowsHelloResult(False, "result_failed", "Windows Hello could not verify the result.")
            verified, detail = _result_message(result_code.value)
            return WindowsHelloResult(verified, "verified" if verified else "rejected", detail)
        finally:
            if operation.value:
                try:
                    close = _com_method(ctypes_module, operation, 10, HRESULT, [])
                    close(operation)
                except Exception:
                    pass
            _release_com(ctypes_module, operation)
            _release_com(ctypes_module, factory)
            if message_hstring:
                combase.WindowsDeleteString(message_hstring)
            if class_hstring:
                combase.WindowsDeleteString(class_hstring)
            if initialized:
                combase.RoUninitialize()
    except Exception:
        return WindowsHelloResult(False, "native_error", "Windows Hello could not complete verification. The sensitive action was blocked.")


def verify_windows_user_consent(
    hwnd: int,
    message: str,
    *,
    timeout_seconds: float = 120.0,
    cancel_event: threading.Event | None = None,
) -> WindowsHelloResult:
    """Verify the signed-in user through the owning desktop window; fail closed."""
    return _native_verify(
        hwnd, message, timeout_seconds=timeout_seconds, cancel_event=cancel_event
    )
