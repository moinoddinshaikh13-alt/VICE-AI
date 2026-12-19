"""Persist VICE's database-encryption mode only after verifying on-disk state.

This module deliberately does not perform a database migration. Plaintext-to-
SQLCipher conversion is a separate, backup-backed maintenance operation. The
configuration flag must never be used to pretend that a plaintext database is
encrypted (or vice versa).
"""
from __future__ import annotations

import json
import os
import secrets

from . import database
from .config import CONFIG_PATH, database_path


_SQLITE_HEADER = b"SQLite format 3\\x00"


def _verify_database_encryption_state(enabled: bool) -> None:
    target = database_path()
    if target.is_symlink():
        raise ValueError("VICE database must not be a symbolic link.")
    if not target.exists():
        if enabled:
            raise RuntimeError(
                "Cannot enable database encryption before an encrypted database exists. "
                "Create a verified encrypted backup and complete the SQLCipher migration first."
            )
        return
    if not target.is_file():
        raise ValueError("VICE database path is not a regular file.")
    with target.open("rb") as stream:
        header = stream.read(16)
    is_plaintext = header == _SQLITE_HEADER

    if enabled:
        if is_plaintext:
            raise RuntimeError(
                "The live VICE database is still plaintext SQLite. "
                "Complete the backup-backed SQLCipher migration before enabling encryption."
            )
        from .key_store import load_existing_master_key
        from .sqlcipher_backend import connect_encrypted

        key = load_existing_master_key()
        connection = connect_encrypted(target, key)
        try:
            integrity = connection.execute("PRAGMA quick_check").fetchone()
            if not integrity or integrity[0] != "ok":
                raise RuntimeError("Encrypted VICE database failed integrity validation.")
        finally:
            connection.close()
    elif not is_plaintext:
        raise RuntimeError(
            "The live VICE database is encrypted. Disabling the flag would make it inaccessible; "
            "use a verified recovery or migration procedure instead."
        )


def set_database_encryption_enabled(enabled: bool):
    """Persist the flag only when the existing database matches the requested mode.

    This is intentionally not a migration API. Enabling requires an already
    migrated SQLCipher database and a working protected master key. Disabling
    requires a plaintext SQLite database. The live database is never rewritten.
    """
    if not isinstance(enabled, bool):
        raise ValueError("Database encryption setting must be true or false.")

    path = CONFIG_PATH
    if path.is_symlink() or not path.is_file():
        raise ValueError("VICE configuration file is missing or is a symbolic link.")
    if path.stat().st_size > 1_000_000:
        raise ValueError("VICE configuration file exceeds the supported size limit.")

    # Serialize this check with all normal VICE database transactions and
    # maintenance operations. A config write cannot race a live DB mutation.
    with database.database_exclusive():
        _verify_database_encryption_state(enabled)
        from .config import _CONFIG_UPDATE_LOCK

        with _CONFIG_UPDATE_LOCK:
            # Re-read under the shared config lock so unrelated settings saved
            # concurrently are not lost.
            config = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(config, dict):
                raise ValueError("VICE configuration must be a JSON object.")
            config["database_encryption_enabled"] = enabled

            temp = path.with_name(
                path.name + ".database-encryption-" + secrets.token_hex(8) + ".tmp"
            )
            try:
                with temp.open("x", encoding="utf-8", newline="\\n") as stream:
                    json.dump(config, stream, ensure_ascii=False, indent=2)
                    stream.write("\\n")
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temp, path)
            finally:
                temp.unlink(missing_ok=True)
    return enabled
