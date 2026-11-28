"""Safe file metadata preview helper."""
from pathlib import Path
from datetime import datetime


def preview_metadata(path_text):
    raw_path = Path(path_text).expanduser()
    if raw_path.is_symlink():
        raise ValueError("Symbolic links cannot be previewed.")
    path = raw_path.resolve(strict=True)
    if not path.is_file():
        raise ValueError("Choose an existing regular file, not a folder or symbolic link.")
    stat = path.stat()
    if stat.st_size > 100 * 1024 * 1024:
        raise ValueError("File metadata preview is limited to files up to 100 MB.")
    modified = datetime.fromtimestamp(stat.st_mtime).astimezone().isoformat(timespec="seconds")
    return {
        "name": path.name,
        "path": str(path),
        "extension": path.suffix.lower() or "(none)",
        "size_bytes": stat.st_size,
        "modified": modified,
    }
