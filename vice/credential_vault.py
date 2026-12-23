"""Current-user Windows Credential Manager storage for BYOK provider secrets.

This vault is deliberately separate from the DPAPI database master-key store.
It stores no metadata and has no file, config, SQLite, environment or plaintext
fallback. A caller must keep retrieved secrets scoped to one approved request.
"""
from __future__ import annotations

import ctypes
import os
import re
from ctypes import wintypes

MAX_SECRET_BYTES = 2048
CRED_TYPE_GENERIC = 1
CRED_PERSIST_LOCAL_MACHINE = 2
ERROR_NOT_FOUND = 1168

# IDs are identifiers only. Provider endpoints/adapters are separately reviewed.
SUPPORTED_PROVIDER_IDS = frozenset({"openai", "anthropic", "google", "freellmapi"})
_PROVIDER_ID = re.compile(r"^[a-z][a-z0-9-]{1,31}$")


class CredentialVaultError(RuntimeError):
    """A sanitized credential-vault operation failure."""


def _validate_provider_id(provider_id: str) -> str:
    value = str(provider_id or "").strip().casefold()
    if not _PROVIDER_ID.fullmatch(value) or value not in SUPPORTED_PROVIDER_IDS:
        raise ValueError("Unsupported BYOK provider identifier.")
    return value


def _validate_secret(secret: str) -> bytes:
    if not isinstance(secret, str) or not secret or "\x00" in secret:
        raise ValueError("The provider key must be a non-empty text value without NUL characters.")
    try:
        encoded = secret.encode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise ValueError("The provider key contains invalid text.") from exc
    if not encoded or len(encoded) > MAX_SECRET_BYTES:
        raise ValueError(f"The provider key must be no larger than {MAX_SECRET_BYTES} UTF-8 bytes.")
    return encoded


class _FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]


class _CREDENTIALW(ctypes.Structure):
    pass


_PCREDENTIAL_ATTRIBUTEW = ctypes.c_void_p
_CREDENTIALW._fields_ = [
    ("Flags", wintypes.DWORD),
    ("Type", wintypes.DWORD),
    ("TargetName", wintypes.LPWSTR),
    ("Comment", wintypes.LPWSTR),
    ("LastWritten", _FILETIME),
    ("CredentialBlobSize", wintypes.DWORD),
    ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
    ("Persist", wintypes.DWORD),
    ("AttributeCount", wintypes.DWORD),
    ("Attributes", _PCREDENTIAL_ATTRIBUTEW),
    ("TargetAlias", wintypes.LPWSTR),
    ("UserName", wintypes.LPWSTR),
]


class _WindowsCredentialManager:
    """Minimal audited wrapper around CredWriteW/CredReadW/CredDeleteW."""

    def __init__(self):
        if os.name != "nt":
            raise RuntimeError("BYOK credential storage requires Windows Credential Manager.")
        self._advapi32 = ctypes.WinDLL("Advapi32", use_last_error=True)
        self._kernel32 = ctypes.WinDLL("Kernel32", use_last_error=True)
        self._write = self._advapi32.CredWriteW
        self._write.argtypes = [ctypes.POINTER(_CREDENTIALW), wintypes.DWORD]
        self._write.restype = wintypes.BOOL
        self._read = self._advapi32.CredReadW
        self._read.argtypes = [
            wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
            ctypes.POINTER(ctypes.POINTER(_CREDENTIALW)),
        ]
        self._read.restype = wintypes.BOOL
        self._delete = self._advapi32.CredDeleteW
        self._delete.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        self._delete.restype = wintypes.BOOL
        self._free = self._advapi32.CredFree
        self._free.argtypes = [ctypes.c_void_p]
        self._free.restype = None

    @staticmethod
    def _raise_last_error(operation: str):
        code = ctypes.get_last_error()
        if code == ERROR_NOT_FOUND:
            raise KeyError("No credential is stored for this provider.")
        raise CredentialVaultError(f"Windows Credential Manager could not {operation} the provider key (error {code}).")

    def write(self, target: str, secret: bytes):
        blob = ctypes.create_string_buffer(secret)
        credential = _CREDENTIALW()
        credential.Flags = 0
        credential.Type = CRED_TYPE_GENERIC
        credential.TargetName = target
        credential.Comment = "VICE AI BYOK provider credential"
        credential.CredentialBlobSize = len(secret)
        credential.CredentialBlob = ctypes.cast(blob, ctypes.POINTER(ctypes.c_ubyte))
        credential.Persist = CRED_PERSIST_LOCAL_MACHINE
        credential.AttributeCount = 0
        credential.Attributes = None
        credential.TargetAlias = None
        credential.UserName = "VICE AI"
        if not self._write(ctypes.byref(credential), 0):
            self._raise_last_error("save")

    def read(self, target: str) -> bytes:
        pointer = ctypes.POINTER(_CREDENTIALW)()
        if not self._read(target, CRED_TYPE_GENERIC, 0, ctypes.byref(pointer)):
            self._raise_last_error("read")
        try:
            item = pointer.contents
            size = int(item.CredentialBlobSize)
            if size <= 0 or size > MAX_SECRET_BYTES or not item.CredentialBlob:
                raise CredentialVaultError("The stored provider credential is malformed.")
            return ctypes.string_at(item.CredentialBlob, size)
        finally:
            self._free(pointer)

    def contains(self, target: str) -> bool:
        pointer = ctypes.POINTER(_CREDENTIALW)()
        if not self._read(target, CRED_TYPE_GENERIC, 0, ctypes.byref(pointer)):
            code = ctypes.get_last_error()
            if code == ERROR_NOT_FOUND:
                return False
            raise CredentialVaultError(
                f"Windows Credential Manager could not inspect the provider key (error {code})."
            )
        try:
            return True
        finally:
            self._free(pointer)

    def delete(self, target: str) -> bool:
        if self._delete(target, CRED_TYPE_GENERIC, 0):
            return True
        code = ctypes.get_last_error()
        if code == ERROR_NOT_FOUND:
            return False
        raise CredentialVaultError(f"Windows Credential Manager could not delete the provider key (error {code}).")


class CredentialVault:
    """Store BYOK keys in the current user's Windows Credential Manager profile.

    The optional backend exists solely for deterministic unit tests. Production
    construction always uses Windows Credential Manager and fails closed.
    """

    def __init__(self, backend=None):
        self._backend = backend if backend is not None else _WindowsCredentialManager()

    @staticmethod
    def _target(provider_id: str) -> str:
        provider = _validate_provider_id(provider_id)
        return f"VICE-AI/Provider/{provider}/default"

    def store(self, provider_id: str, secret: str) -> None:
        target = self._target(provider_id)
        encoded = _validate_secret(secret)
        self._backend.write(target, encoded)

    def read(self, provider_id: str) -> str:
        target = self._target(provider_id)
        raw = self._backend.read(target)
        if not isinstance(raw, bytes) or not raw or len(raw) > MAX_SECRET_BYTES:
            raise CredentialVaultError("The stored provider credential is malformed.")
        try:
            return raw.decode("utf-8", errors="strict")
        except UnicodeError as exc:
            raise CredentialVaultError("The stored provider credential is not valid UTF-8.") from exc

    def delete(self, provider_id: str) -> bool:
        return bool(self._backend.delete(self._target(provider_id)))

    def contains(self, provider_id: str) -> bool:
        target = self._target(provider_id)
        contains = getattr(self._backend, "contains", None)
        if callable(contains):
            return bool(contains(target))
        try:
            self._backend.read(target)
            return True
        except KeyError:
            return False



# Non-BYOK service credentials are intentionally kept separate from the
# provider allowlist and the desktop BYOK settings surface.
SUPPORTED_SERVICE_IDS = frozenset({"picovoice"})


def _validate_service_id(service_id: str) -> str:
    value = str(service_id or "").strip().casefold()
    if value not in SUPPORTED_SERVICE_IDS:
        raise ValueError("Unsupported VICE service credential identifier.")
    return value


class ServiceCredentialVault:
    """Store narrowly allowlisted local-service keys in Windows Credential Manager.

    This is separate from BYOK provider credentials: it does not enable cloud
    inference, appear in the BYOK provider picker, or permit arbitrary targets.
    """

    def __init__(self, backend=None):
        self._backend = backend if backend is not None else _WindowsCredentialManager()

    @staticmethod
    def _target(service_id: str) -> str:
        service = _validate_service_id(service_id)
        return f"VICE-AI/Service/{service}/wake-word"

    def store(self, service_id: str, secret: str) -> None:
        target = self._target(service_id)
        self._backend.write(target, _validate_secret(secret))

    def read(self, service_id: str) -> str:
        target = self._target(service_id)
        raw = self._backend.read(target)
        if not isinstance(raw, bytes) or not raw or len(raw) > MAX_SECRET_BYTES:
            raise CredentialVaultError("The stored service credential is malformed.")
        try:
            return raw.decode("utf-8", errors="strict")
        except UnicodeError as exc:
            raise CredentialVaultError("The stored service credential is not valid UTF-8.") from exc

    def delete(self, service_id: str) -> bool:
        return bool(self._backend.delete(self._target(service_id)))

    def contains(self, service_id: str) -> bool:
        target = self._target(service_id)
        contains = getattr(self._backend, "contains", None)
        if callable(contains):
            return bool(contains(target))
        try:
            self._backend.read(target)
            return True
        except KeyError:
            return False
