'''SQLCipher 4 backend and guarded plaintext-to-encrypted migration.

The SQLCipher driver is optional until installed with install_security_extras.bat.
No plaintext fallback is performed by encrypted connection helpers.
'''
from __future__ import annotations

import os
from pathlib import Path


class SQLCipherUnavailable(RuntimeError):
    pass


def load_sqlcipher():
    try:
        from sqlcipher3 import dbapi2 as driver
    except ImportError as exc:
        raise SQLCipherUnavailable(
            "SQLCipher is not installed. Run install_security_extras.bat and restart VICE."
        ) from exc
    return driver


def _validate_key(key: bytes):
    if not isinstance(key, bytes) or len(key) != 32:
        raise ValueError("VICE SQLCipher key must be exactly 32 bytes.")


def _apply_key(connection, key: bytes):
    _validate_key(key)
    connection.execute(f'''PRAGMA key = "x'{key.hex()}'"''')
    connection.execute("PRAGMA cipher_compatibility = 4")
    row = connection.execute("PRAGMA cipher_version").fetchone()
    if not row or not row[0]:
        raise SQLCipherUnavailable("The installed SQLite driver does not expose SQLCipher.")
    return str(row[0])


def connect_encrypted(path, key: bytes, timeout=10):
    '''Open an encrypted database; a wrong key fails during schema access.'''
    driver = load_sqlcipher()
    connection = driver.connect(str(Path(path)), timeout=timeout)
    try:
        _apply_key(connection, key)
        connection.execute("SELECT count(*) FROM sqlite_master").fetchone()
        connection.execute("PRAGMA foreign_keys=ON")
        return connection
    except Exception:
        connection.close()
        raise


def _table_counts(connection):
    tables = [
        row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
    ]
    counts = {}
    for name in tables:
        if not name.replace("_", "").isalnum():
            raise ValueError("Database contains an unsupported table name.")
        counts[name] = int(connection.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0])
    return counts


def migrate_plaintext_database(path, key: bytes, encrypted_backup_path):
    '''Atomically replace a plaintext DB after SQLCipher export and validation.

    The caller must first create and verify an encrypted VICE backup. The
    backup path is checked here as a guard; this function never creates a
    plaintext rollback copy.
    '''
    _validate_key(key)
    raw_live = Path(path).expanduser()
    if raw_live.is_symlink():
        raise ValueError("Database migration source must not be a symbolic link.")
    live = raw_live.resolve(strict=True)
    if not live.is_file():
        raise ValueError("Database migration source must be a regular file.")
    raw_backup = Path(encrypted_backup_path).expanduser()
    if raw_backup.is_symlink():
        raise ValueError("Encrypted backup must not be a symbolic link.")
    backup = raw_backup.resolve(strict=True)
    if not backup.is_file() or backup.suffix.lower() != ".vicebackup":
        raise ValueError("Create an encrypted .vicebackup before migrating the database.")
    with backup.open("rb") as stream:
        if stream.read(8) != b"VICEENC1":
            raise ValueError("The migration recovery file is not a recognized encrypted VICE backup.")
    if live.stat().st_size <= 0 or live.stat().st_size > 512 * 1024 * 1024:
        raise ValueError("Database size is outside the supported migration limit (512 MB).")

    stage = live.with_name(live.name + ".sqlcipher-stage.tmp")
    if stage.exists() or stage.is_symlink():
        raise FileExistsError("SQLCipher staging file already exists; resolve it before retrying.")
    driver = load_sqlcipher()
    source_counts = {}
    try:
        # SQLCipher can read a plaintext SQLite file with its default empty key.
        source = driver.connect(str(live), timeout=10)
        try:
            integrity = source.execute("PRAGMA quick_check").fetchone()
            if not integrity or integrity[0] != "ok":
                raise ValueError("Source database failed SQLite integrity validation.")
            source_counts = _table_counts(source)
            # Flush any WAL pages before exporting and switch to rollback journal mode.
            checkpoint = source.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            if checkpoint and int(checkpoint[0]) != 0:
                raise RuntimeError("Database is busy; close VICE and retry SQLCipher migration.")
            journal_mode = source.execute("PRAGMA journal_mode=DELETE").fetchone()
            if journal_mode and str(journal_mode[0]).lower() != "delete":
                raise RuntimeError("SQLite could not switch to a safe rollback journal for migration.")
            stage_text = str(stage).replace("'", "''")
            source.execute(
                f'''ATTACH DATABASE '{stage_text}' AS encrypted KEY "x'{key.hex()}'"'''
            )
            source.execute("PRAGMA encrypted.cipher_compatibility = 4")
            source.execute("SELECT sqlcipher_export('encrypted')").fetchone()
            source.execute("DETACH DATABASE encrypted")
        finally:
            source.close()

        for sidecar in (Path(str(live) + "-wal"), Path(str(live) + "-shm")):
            if sidecar.exists() and sidecar.stat().st_size > 0:
                raise RuntimeError("SQLite WAL/SHM sidecar remains after checkpoint. Close all VICE processes and retry.")
            if sidecar.exists():
                sidecar.unlink(missing_ok=True)

        if not stage.is_file() or stage.stat().st_size <= 0:
            raise IOError("SQLCipher export did not produce a database file.")
        verify = connect_encrypted(stage, key)
        try:
            integrity = verify.execute("PRAGMA quick_check").fetchone()
            if not integrity or integrity[0] != "ok":
                raise ValueError("Encrypted staging database failed integrity validation.")
            encrypted_counts = _table_counts(verify)
            if encrypted_counts != source_counts:
                raise ValueError("Encrypted staging database row counts do not match the source.")
        finally:
            verify.close()

        # Atomic replacement in the same directory. The encrypted backup remains
        # the recovery route if the host loses power after this point.
        os.replace(stage, live)
        installed = connect_encrypted(live, key)
        try:
            integrity = installed.execute("PRAGMA quick_check").fetchone()
            if not integrity or integrity[0] != "ok":
                raise ValueError("Installed encrypted database failed integrity validation.")
        finally:
            installed.close()
        return {
            "database": str(live),
            "encrypted_backup": str(backup),
            "cipher_version": "SQLCipher 4",
            "tables": len(source_counts),
            "rows": sum(source_counts.values()),
        }
    finally:
        stage.unlink(missing_ok=True)
        Path(str(stage) + "-wal").unlink(missing_ok=True)
        Path(str(stage) + "-shm").unlink(missing_ok=True)
