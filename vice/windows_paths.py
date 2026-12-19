"""Windows known-folder helpers used for safe user-facing path resolution."""
from __future__ import annotations

import re
import sys
from pathlib import Path


_DESKTOP_TOKEN = re.compile(r"\bdesktop\b", re.I)
_KNOWN_FOLDER_IDS = {
    "desktop": ("B4BFCC3A-DB2C-424C-B029-7FE99A87C641", "Desktop"),
    "documents": ("FDD39AD0-238F-46AF-ADB4-6C85480369C7", "Documents"),
    "downloads": ("374DE290-123F-4565-9164-39C4925E467B", "Downloads"),
    "pictures": ("33E28130-4E1E-4676-835A-98395C3BC3BB", "Pictures"),
    "videos": ("18989B1D-99B5-455B-841C-AB7C74E4DDFC", "Videos"),
}


def get_known_folder_path(name: str) -> Path:
    """Resolve a Windows user-known folder, including OneDrive redirection."""
    key = str(name or "").strip().casefold()
    if key not in _KNOWN_FOLDER_IDS:
        raise ValueError(f"Unsupported Windows known folder: {name!r}")
    guid_text, fallback_name = _KNOWN_FOLDER_IDS[key]
    if sys.platform != "win32":
        return Path.home() / fallback_name

    import ctypes
    from ctypes import wintypes
    from uuid import UUID

    class GUID(ctypes.Structure):
        _fields_ = [
            ("Data1", wintypes.DWORD),
            ("Data2", wintypes.WORD),
            ("Data3", wintypes.WORD),
            ("Data4", ctypes.c_ubyte * 8),
        ]

    guid = GUID.from_buffer_copy(UUID(guid_text).bytes_le)
    pointer = ctypes.c_wchar_p()
    shell32 = ctypes.windll.shell32
    ole32 = ctypes.windll.ole32
    shell32.SHGetKnownFolderPath.argtypes = [
        ctypes.POINTER(GUID), wintypes.DWORD, wintypes.HANDLE,
        ctypes.POINTER(ctypes.c_wchar_p),
    ]
    shell32.SHGetKnownFolderPath.restype = ctypes.c_long
    ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    ole32.CoTaskMemFree.restype = None
    result = shell32.SHGetKnownFolderPath(
        ctypes.byref(guid), 0, None, ctypes.byref(pointer)
    )
    if result != 0 or not pointer.value:
        raise OSError(f"Windows could not resolve the {key} known folder (HRESULT {result}).")
    try:
        path = Path(pointer.value)
    finally:
        ole32.CoTaskMemFree(ctypes.cast(pointer, ctypes.c_void_p))
    if not path.is_dir():
        raise FileNotFoundError(f"The Windows {key} folder is not currently available.")
    return path


def get_desktop_path() -> Path:
    """Return the actual Windows Desktop known folder, including OneDrive redirection."""
    return get_known_folder_path("desktop")


def resolve_desktop_folder_target(target_text: str, request_text: str) -> str:
    """Resolve a model-proposed folder target to the real Desktop only when requested.

    Accepts a simple folder name, a Desktop-relative path, or a generated absolute
    path containing a Desktop component. It never remaps an unrelated absolute path.
    """
    raw = str(target_text or "").strip().strip('"').strip("'")
    if not raw or not _DESKTOP_TOKEN.search(str(request_text or "")):
        return str(target_text)

    desktop = get_desktop_path().resolve(strict=True)
    normalized = raw.replace("\\", "/")
    parts = [part for part in normalized.split("/") if part not in {"", "."}]
    desktop_positions = [
        index for index, part in enumerate(parts) if part.casefold() == "desktop"
    ]

    if desktop_positions:
        suffix = parts[desktop_positions[-1] + 1:]
    else:
        # A drive-qualified or UNC path without a Desktop component is not an alias.
        if re.match(r"^[a-zA-Z]:/", normalized) or normalized.startswith("//"):
            return str(target_text)
        suffix = parts

    if not suffix or any(part == ".." for part in suffix):
        raise ValueError("Specify a new folder name inside Desktop; parent traversal is not allowed.")

    candidate = desktop.joinpath(*suffix)
    resolved = candidate.resolve(strict=False)
    try:
        resolved.relative_to(desktop)
    except ValueError as exc:
        raise PermissionError("The requested folder would leave the Desktop directory.") from exc
    return str(candidate)
