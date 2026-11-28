"""Safe bounded ZIP archive creation, inspection and extraction."""
from __future__ import annotations

import os
import shutil
import stat
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

MAX_ENTRIES = 1000
MAX_FILE_BYTES = 100 * 1024 * 1024
MAX_TOTAL_BYTES = 500 * 1024 * 1024
MAX_RATIO = 1000


def _within_roots(path: Path, allowed_roots):
    resolved = path.resolve()
    for root_text in allowed_roots:
        try:
            root = Path(root_text).expanduser().resolve(strict=True)
            if resolved == root or root in resolved.parents:
                return True
        except OSError:
            continue
    return False


def _regular_directory(path_text, allowed_roots):
    raw = Path(path_text).expanduser()
    if raw.is_symlink():
        raise ValueError("Symbolic-link folders are not supported.")
    path = raw.resolve(strict=True)
    if not path.is_dir():
        raise ValueError("Choose an existing folder.")
    if not _within_roots(path, allowed_roots):
        raise PermissionError("Folder is outside VICE's configured search roots.")
    return path


def _safe_zip_name(name):
    if not isinstance(name, str) or not name or len(name) > 1024:
        raise ValueError("Archive contains an empty or overlong path.")
    if "\x00" in name or "\\" in name or name.startswith(("/", "//")):
        raise ValueError("Archive contains an unsafe path.")
    path = PurePosixPath(name)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise ValueError("Archive contains a path traversal entry.")
    if path.parts and (":" in path.parts[0] or path.parts[0].startswith("~")):
        raise ValueError("Archive contains an absolute or drive-qualified path.")
    return path


def _validate_infos(infos):
    if not infos or len(infos) > MAX_ENTRIES:
        raise ValueError(f"Archive must contain 1–{MAX_ENTRIES} entries.")
    seen = set()
    total = 0
    for info in infos:
        safe = _safe_zip_name(info.filename)
        key = safe.as_posix().casefold()
        if key in seen:
            raise ValueError("Archive contains duplicate or case-colliding paths.")
        seen.add(key)
        mode = (info.external_attr >> 16) & 0xFFFF
        if stat.S_ISLNK(mode):
            raise ValueError("Archive contains a symbolic link.")
        if info.file_size < 0 or info.file_size > MAX_FILE_BYTES:
            raise ValueError("Archive contains a file above the 100 MB per-file limit.")
        total += info.file_size
        if total > MAX_TOTAL_BYTES:
            raise ValueError("Archive exceeds the 500 MB total uncompressed size limit.")
        if info.file_size and info.compress_size == 0:
            raise ValueError("Archive contains an invalid zero-size compressed entry.")
        if info.compress_size and info.file_size / info.compress_size > MAX_RATIO:
            raise ValueError("Archive compression ratio exceeds the safe limit.")
    return total


def plan_zip_archive(source_folder, pattern, allowed_roots):
    source = _regular_directory(source_folder, allowed_roots)
    if not isinstance(pattern, str) or not pattern.strip() or len(pattern) > 100:
        raise ValueError("Enter a filename pattern such as * or *.pdf.")
    pattern = pattern.strip()
    if "/" in pattern or "\\" in pattern or "\x00" in pattern or ".." in pattern:
        raise ValueError("Archive pattern must be a filename pattern, not a path.")
    files = []
    total = 0
    for item in sorted(source.rglob(pattern), key=lambda p: p.as_posix().casefold()):
        if item.is_symlink() or not item.is_file():
            continue
        size = item.stat().st_size
        if size > MAX_FILE_BYTES:
            raise ValueError(f"{item.name} exceeds the 100 MB per-file limit.")
        total += size
        if total > MAX_TOTAL_BYTES:
            raise ValueError("Selected files exceed the 500 MB archive limit.")
        files.append({"path": str(item), "relative": item.relative_to(source).as_posix(), "size": size})
        if len(files) > MAX_ENTRIES:
            raise ValueError(f"Archive exceeds the {MAX_ENTRIES}-file limit.")
    if not files:
        raise FileNotFoundError("No matching regular files were found.")
    return {"source": str(source), "pattern": pattern, "files": files, "total_bytes": total}


def create_zip_archive(source_folder, destination_zip, pattern, allowed_roots):
    source = _regular_directory(source_folder, allowed_roots)
    if not isinstance(pattern, str) or not pattern.strip() or len(pattern) > 100:
        raise ValueError("Enter a filename pattern such as * or *.pdf.")
    if "/" in pattern or "\\" in pattern or "\x00" in pattern or ".." in pattern:
        raise ValueError("Archive pattern must be a filename pattern, not a path.")
    target_raw = Path(destination_zip).expanduser()
    if target_raw.suffix.lower() != ".zip":
        raise ValueError("Archive destination must end in .zip.")
    target = target_raw.resolve()
    if target.exists():
        raise FileExistsError("Archive destination already exists; VICE will not overwrite it.")
    if not target.parent.is_dir() or not _within_roots(target.parent, allowed_roots):
        raise PermissionError("Archive destination folder must already exist inside configured search roots.")
    if target == source or source in target.parents:
        raise ValueError("Archive destination must be outside the source folder.")
    files = []
    total = 0
    for item in sorted(source.rglob(pattern), key=lambda p: p.as_posix().casefold()):
        if item.is_symlink() or not item.is_file():
            continue
        size = item.stat().st_size
        if size > MAX_FILE_BYTES:
            raise ValueError(f"{item.name} exceeds the 100 MB per-file limit.")
        total += size
        if total > MAX_TOTAL_BYTES:
            raise ValueError("Selected files exceed the 500 MB archive limit.")
        files.append(item)
        if len(files) > MAX_ENTRIES:
            raise ValueError(f"Archive exceeds the {MAX_ENTRIES}-file limit.")
    if not files:
        raise FileNotFoundError("No matching regular files were found.")
    try:
        with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for item in files:
                archive.write(item, item.relative_to(source).as_posix())
        # Re-open and validate our own output before reporting success.
        with zipfile.ZipFile(target, "r") as archive:
            _validate_infos(archive.infolist())
            bad = archive.testzip()
            if bad:
                raise IOError(f"Created archive failed CRC validation: {bad}")
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return {"path": str(target), "files": len(files), "uncompressed_bytes": total}


def inspect_zip_archive(path_text, allowed_roots):
    raw = Path(path_text).expanduser()
    if raw.is_symlink():
        raise ValueError("Symbolic-link archive files are not supported.")
    path = raw.resolve(strict=True)
    if not path.is_file() or path.suffix.lower() != ".zip":
        raise ValueError("Choose an existing ZIP archive.")
    if not _within_roots(path, allowed_roots):
        raise PermissionError("Archive is outside VICE's configured search roots.")
    if path.stat().st_size > MAX_TOTAL_BYTES:
        raise ValueError("Compressed archive exceeds the 500 MB input limit.")
    try:
        with zipfile.ZipFile(path, "r") as archive:
            infos = archive.infolist()
            total = _validate_infos(infos)
            bad = archive.testzip()
            if bad:
                raise ValueError(f"Archive CRC validation failed for: {bad}")
    except zipfile.BadZipFile as exc:
        raise ValueError("File is not a valid ZIP archive.") from exc
    return {
        "path": str(path),
        "entries": [
            {"name": info.filename, "size": info.file_size, "compressed": info.compress_size}
            for info in infos
        ],
        "total_bytes": total,
    }


def extract_zip_archive(path_text, destination_folder, allowed_roots):
    inspected = inspect_zip_archive(path_text, allowed_roots)
    archive_path = Path(inspected["path"])
    destination_raw = Path(destination_folder).expanduser()
    if destination_raw.exists() or destination_raw.is_symlink():
        raise FileExistsError("Extraction destination already exists. VICE will not merge or overwrite folders.")
    parent = destination_raw.parent.resolve(strict=True)
    if not parent.is_dir():
        raise ValueError("Extraction parent must be an existing folder.")
    if not _within_roots(parent, allowed_roots):
        raise PermissionError("Extraction destination must be inside VICE's configured search roots.")
    target = parent / destination_raw.name
    if target.name in {"", ".", ".."}:
        raise ValueError("Invalid extraction folder name.")
    staging = Path(tempfile.mkdtemp(prefix=".vice-extract-", dir=parent))
    try:
        with zipfile.ZipFile(archive_path, "r") as archive:
            infos = archive.infolist()
            _validate_infos(infos)
            for info in infos:
                relative = _safe_zip_name(info.filename)
                output = staging.joinpath(*relative.parts)
                resolved = output.resolve()
                if staging.resolve() not in resolved.parents and resolved != staging.resolve():
                    raise ValueError("Archive entry escaped the staging folder.")
                if info.is_dir():
                    output.mkdir(parents=True, exist_ok=True)
                    continue
                output.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info, "r") as src, output.open("xb") as dst:
                    copied = 0
                    while True:
                        chunk = src.read(1024 * 1024)
                        if not chunk:
                            break
                        copied += len(chunk)
                        if copied > info.file_size or copied > MAX_FILE_BYTES:
                            raise ValueError("Archive entry expanded beyond its declared safe size.")
                        dst.write(chunk)
                    if copied != info.file_size:
                        raise ValueError("Archive entry size did not match its declaration.")
                    dst.flush()
                    os.fsync(dst.fileno())
        # Destination is required not to exist; rename is the final publication step.
        if target.exists():
            raise FileExistsError("Extraction destination appeared during operation; no merge was attempted.")
        os.rename(staging, target)
        return {"path": str(target), "files": sum(not x["name"].endswith("/") for x in inspected["entries"]),
                "uncompressed_bytes": inspected["total_bytes"]}
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
