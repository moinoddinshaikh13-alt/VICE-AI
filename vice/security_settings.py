"""Persist VICE's explicit database-encryption mode."""
from __future__ import annotations
import json
import os
from .config import CONFIG_PATH


def set_database_encryption_enabled(enabled: bool):
    if not isinstance(enabled, bool):
        raise ValueError("Database encryption setting must be true or false.")
    path = CONFIG_PATH
    if path.is_symlink() or not path.is_file():
        raise ValueError("VICE configuration file is missing or is a symbolic link.")
    if path.stat().st_size > 1_000_000:
        raise ValueError("VICE configuration file exceeds the supported size limit.")
    config = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        raise ValueError("VICE configuration must be a JSON object.")
    config["database_encryption_enabled"] = enabled
    temp = path.with_name(path.name + ".database-encryption.tmp")
    if temp.exists():
        raise FileExistsError("A configuration staging file exists; resolve it before changing encryption settings.")
    try:
        with temp.open("x", encoding="utf-8") as stream:
            json.dump(config, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return enabled
