"""Protected VICE master-key storage.

Windows uses the current user's DPAPI profile. The raw key is never written to
disk by this module. Non-Windows callers must inject a protector explicitly;
there is deliberately no plaintext or password-derived fallback.
"""
from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import Callable
from .windows_acl import secure_current_user_acl

_KEY_BYTES = 32
_ENTROPY = b"VICE-AI master-key storage v1"


def default_key_path() -> Path:
    """Return a per-user key location outside the application/source directory."""
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        raise RuntimeError("LOCALAPPDATA is unavailable; VICE cannot locate protected key storage.")
    return Path(base) / "ViceAI" / "security" / "master-key.dpapi"


def _windows_dpapi_protect(data: bytes) -> bytes:
    if os.name != "nt":
        raise RuntimeError("Windows DPAPI is available only on Windows.")
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    protect = crypt32.CryptProtectData
    protect.argtypes = [
        ctypes.POINTER(DATA_BLOB), wintypes.LPCWSTR, ctypes.POINTER(DATA_BLOB),
        ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(DATA_BLOB)
    ]
    protect.restype = wintypes.BOOL
    free = kernel32.LocalFree
    free.argtypes = [ctypes.c_void_p]
    free.restype = ctypes.c_void_p

    data_buf = ctypes.create_string_buffer(data)
    entropy_buf = ctypes.create_string_buffer(_ENTROPY)
    source = DATA_BLOB(len(data), ctypes.cast(data_buf, ctypes.POINTER(ctypes.c_byte)))
    entropy = DATA_BLOB(len(_ENTROPY), ctypes.cast(entropy_buf, ctypes.POINTER(ctypes.c_byte)))
    output = DATA_BLOB()
    if not protect(ctypes.byref(source), "VICE AI master key", ctypes.byref(entropy),
                   None, None, 0x1, ctypes.byref(output)):  # CRYPTPROTECT_UI_FORBIDDEN
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(output.pbData, output.cbData)
    finally:
        free(output.pbData)


def _windows_dpapi_unprotect(blob: bytes) -> bytes:
    if os.name != "nt":
        raise RuntimeError("Windows DPAPI is available only on Windows.")
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    unprotect = crypt32.CryptUnprotectData
    unprotect.argtypes = [
        ctypes.POINTER(DATA_BLOB), ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(DATA_BLOB), ctypes.c_void_p, ctypes.c_void_p,
        wintypes.DWORD, ctypes.POINTER(DATA_BLOB)
    ]
    unprotect.restype = wintypes.BOOL
    free = kernel32.LocalFree
    free.argtypes = [ctypes.c_void_p]
    free.restype = ctypes.c_void_p

    blob_buf = ctypes.create_string_buffer(blob)
    entropy_buf = ctypes.create_string_buffer(_ENTROPY)
    source = DATA_BLOB(len(blob), ctypes.cast(blob_buf, ctypes.POINTER(ctypes.c_byte)))
    entropy = DATA_BLOB(len(_ENTROPY), ctypes.cast(entropy_buf, ctypes.POINTER(ctypes.c_byte)))
    output = DATA_BLOB()
    if not unprotect(ctypes.byref(source), None, ctypes.byref(entropy),
                     None, None, 0x1, ctypes.byref(output)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(output.pbData, output.cbData)
    finally:
        free(output.pbData)


def _default_protector():
    if os.name != "nt":
        raise RuntimeError(
            "Protected master-key storage is currently supported on Windows only. "
            "No plaintext fallback is permitted."
        )
    return _windows_dpapi_protect, _windows_dpapi_unprotect


def load_or_create_master_key(
    path: str | os.PathLike | None = None,
    protector: tuple[Callable[[bytes], bytes], Callable[[bytes], bytes]] | None = None,
) -> bytes:
    """Load the DPAPI-protected 256-bit key, or create it atomically.

    `protector` is dependency injection for tests and future platform backends.
    The production default is Windows DPAPI and fails closed elsewhere.
    """
    protect, unprotect = protector or _default_protector()
    key_path = Path(path) if path is not None else default_key_path()
    key_path = key_path.expanduser()
    key_path.parent.mkdir(parents=True, exist_ok=True)
    secure_current_user_acl(key_path.parent, is_directory=True)

    if key_path.exists():
        secure_current_user_acl(key_path, is_directory=False)
        protected = key_path.read_bytes()
        if not protected or len(protected) > 64 * 1024:
            raise ValueError("Protected VICE master-key file is empty or has an invalid size.")
        key = unprotect(protected)
        if not isinstance(key, bytes) or len(key) != _KEY_BYTES:
            raise ValueError("Protected VICE master-key could not be validated.")
        return key

    key = secrets.token_bytes(_KEY_BYTES)
    protected = protect(key)
    if not isinstance(protected, bytes) or not protected or len(protected) > 64 * 1024:
        raise ValueError("Key protection backend returned an invalid protected key.")

    # Exclusive create avoids replacing a key created concurrently by another process.
    try:
        fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        secure_current_user_acl(key_path, is_directory=False)
        existing = key_path.read_bytes()
        loaded = unprotect(existing)
        if not isinstance(loaded, bytes) or len(loaded) != _KEY_BYTES:
            raise ValueError("Concurrent protected key creation produced an invalid key file.")
        return loaded
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(protected)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        # A partial file is not silently replaced on the next launch; fail closed.
        raise
    secure_current_user_acl(key_path, is_directory=False)
    return key


def store_master_key(
    key: bytes,
    path: str | os.PathLike | None = None,
    protector: tuple[Callable[[bytes], bytes], Callable[[bytes], bytes]] | None = None,
):
    """Install a recovered master key only when no protected key file exists."""
    if not isinstance(key, bytes) or len(key) != _KEY_BYTES:
        raise ValueError("VICE master key must be exactly 32 bytes.")
    protect, _unprotect = protector or _default_protector()
    key_path = Path(path) if path is not None else default_key_path()
    key_path = key_path.expanduser()
    key_path.parent.mkdir(parents=True, exist_ok=True)
    secure_current_user_acl(key_path.parent, is_directory=True)
    if key_path.exists() or key_path.is_symlink():
        raise FileExistsError("A protected VICE master key already exists; recovery import will not overwrite it.")
    protected = protect(key)
    if not isinstance(protected, bytes) or not protected or len(protected) > 64 * 1024:
        raise ValueError("Key protection backend returned an invalid protected key.")
    fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(protected)
        stream.flush()
        os.fsync(stream.fileno())
    secure_current_user_acl(key_path, is_directory=False)
    return key_path


def load_existing_master_key(path: str | os.PathLike | None = None) -> bytes:
    """Load an existing protected key without ever creating a replacement."""
    key_path = Path(path) if path is not None else default_key_path()
    key_path = key_path.expanduser()
    if key_path.is_symlink() or not key_path.is_file():
        raise FileNotFoundError(
            "VICE master key is missing. Restore the protected key with /importkey; "
            "VICE will not generate a replacement for an encrypted database."
        )
    return load_or_create_master_key(key_path)
