"""Exclusive, no-overwrite writes for user-created export files."""
import os
from pathlib import Path


def write_new_file(destination, content):
    """Create a new file without replacing any existing filesystem entry."""
    path = Path(destination).expanduser().absolute()
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, str):
        payload = content.encode("utf-8")
    elif isinstance(content, bytes):
        payload = content
    else:
        raise TypeError("Export content must be text or bytes.")

    # xb maps to O_CREAT|O_EXCL: creation and the no-overwrite check are
    # one filesystem operation, including when two exports race.
    stream = path.open("xb")
    identity = None
    try:
        identity = os.fstat(stream.fileno())
        with stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        try:
            current = path.stat()
            if identity is not None and (current.st_dev, current.st_ino) == (
                identity.st_dev, identity.st_ino
            ):
                path.unlink()
        except OSError:
            pass
        raise
    return path
