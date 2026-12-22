"""Safe orchestration for VICE database protection operations.

The functions in this module never store passphrases, never fall back to
plaintext, and keep the database maintenance lock across backup/migration or
rotation. UI callers should run long operations in a worker and refresh the
database state after the worker completes.
"""
from __future__ import annotations

from pathlib import Path

from . import database
from .config import database_encryption_enabled, database_path
from .encrypted_backup import create_encrypted_backup
from .key_recovery import export_recovery_file, import_recovery_file
from .key_rotation import rotate_encrypted_database_key
from .key_store import (
    default_key_path,
    load_existing_master_key,
    load_or_create_master_key,
    store_master_key,
)
from .security_settings import set_database_encryption_enabled
from .sqlcipher_backend import (
    SQLCipherUnavailable,
    connect_encrypted,
    load_sqlcipher,
    migrate_plaintext_database,
)

_SQLITE_HEADER = b"SQLite format 3\x00"


def _validate_distinct_passphrases(backup_passphrase: str, recovery_passphrase: str) -> None:
    for label, value in (
        ("Backup", backup_passphrase),
        ("Recovery", recovery_passphrase),
    ):
        if not isinstance(value, str) or len(value) < 12:
            raise ValueError(f"{label} passphrase must contain at least 12 characters.")
        if len(value) > 1024:
            raise ValueError(f"{label} passphrase is too long.")
    if backup_passphrase == recovery_passphrase:
        raise ValueError("Use separate passphrases for the encrypted backup and recovery file.")


def database_protection_status() -> dict:
    """Return a read-only, non-secret summary of the live DB/key state."""
    try:
        encrypted = database_encryption_enabled()
    except Exception:
        return {
            "state": "config_unavailable",
            "encrypted": None,
            "sqlcipher_available": False,
            "key_state": "unknown",
            "message": "Database encryption configuration is unavailable; no changes were made.",
        }

    target = Path(database_path()).expanduser()
    if target.is_symlink():
        return {
            "state": "unsafe_database_path",
            "encrypted": encrypted,
            "sqlcipher_available": False,
            "key_state": "unknown",
            "message": "The database path is a symbolic link; protection operations are disabled.",
        }
    if not target.is_file():
        return {
            "state": "database_missing",
            "encrypted": encrypted,
            "sqlcipher_available": False,
            "key_state": "unknown",
            "message": "The VICE database file is missing; start VICE and retry.",
        }
    try:
        with target.open("rb") as stream:
            plaintext = stream.read(16) == _SQLITE_HEADER
    except OSError:
        return {
            "state": "database_unreadable",
            "encrypted": encrypted,
            "sqlcipher_available": False,
            "key_state": "unknown",
            "message": "The VICE database file cannot be inspected; no changes were made.",
        }

    try:
        load_sqlcipher()
        sqlcipher_available = True
    except SQLCipherUnavailable:
        sqlcipher_available = False

    try:
        key_path = default_key_path()
        key_exists = key_path.is_file() and not key_path.is_symlink()
    except Exception:
        key_exists = False

    if not encrypted and plaintext:
        state = "unencrypted"
        message = (
            "Database encryption is OFF. The database is local SQLite; Windows current-user "
            "ACLs are not equivalent to encryption."
        )
        key_state = "present" if key_exists else "not_created"
    elif encrypted and plaintext:
        state = "config_database_mismatch"
        message = (
            "Configuration says SQLCipher is enabled, but the live database has a plaintext "
            "SQLite header. Do not change the flag or delete recovery files."
        )
        key_state = "present" if key_exists else "missing"
    elif not encrypted and not plaintext:
        state = "config_database_mismatch"
        message = (
            "The live database does not have a plaintext SQLite header, but configuration says "
            "encryption is OFF. Do not restart or rewrite the database until the state is reviewed."
        )
        key_state = "present" if key_exists else "missing"
    elif not sqlcipher_available:
        state = "sqlcipher_unavailable"
        message = "The database is marked encrypted, but the SQLCipher driver is unavailable."
        key_state = "present" if key_exists else "missing"
    elif not key_exists:
        state = "key_missing"
        message = "The database is encrypted but its protected DPAPI master-key file is missing."
        key_state = "missing"
    else:
        try:
            key = load_existing_master_key()
            connection = connect_encrypted(target, key)
            try:
                check = connection.execute("PRAGMA quick_check").fetchone()
                if not check or check[0] != "ok":
                    raise RuntimeError("SQLCipher integrity check failed.")
            finally:
                connection.close()
        except Exception:
            state = "key_invalid_or_database_corrupt"
            message = (
                "The protected key could not verify the encrypted database. Preserve the database, "
                "key file, recovery file and rotation journal."
            )
            key_state = "invalid"
        else:
            state = "encrypted"
            message = "Database encryption is enabled and the protected key passed SQLCipher integrity validation."
            key_state = "valid"

    return {
        "state": state,
        "encrypted": encrypted,
        "plaintext_database": plaintext,
        "sqlcipher_available": sqlcipher_available,
        "key_state": key_state,
        "message": message,
    }


def enable_database_encryption(
    backup_passphrase: str,
    recovery_path,
    recovery_passphrase: str,
) -> dict:
    """Create encrypted recovery material, migrate SQLite to SQLCipher and set config.

    The database lock covers the encrypted backup and the migration so a VICE
    write cannot occur between the backup snapshot and the migration row-count
    verification. The caller must ensure all other VICE workers are idle.
    """
    _validate_distinct_passphrases(backup_passphrase, recovery_passphrase)
    if database_encryption_enabled():
        raise RuntimeError("Database encryption is already enabled.")
    load_sqlcipher()

    backup_path = None
    recovery_file = None
    try:
        with database.database_exclusive():
            if database_encryption_enabled():
                raise RuntimeError("Database encryption was enabled by another operation.")
            backup_path = create_encrypted_backup(None, backup_passphrase)
            master_key = load_or_create_master_key()
            recovery_file = export_recovery_file(
                master_key, recovery_path, recovery_passphrase
            )
            migration = migrate_plaintext_database(
                database_path(), master_key, backup_path, backup_passphrase
            )
            try:
                set_database_encryption_enabled(True)
            except Exception as exc:
                raise RuntimeError(
                    "The SQLCipher database migration completed, but VICE could not persist "
                    "database_encryption_enabled=true. Do not restart VICE or delete any recovery "
                    f"files. Encrypted backup: {backup_path}; recovery file: {recovery_file}. "
                    "Set database_encryption_enabled to true in config.json after verifying the "
                    "database and protected key. Original error: " + str(exc)
                ) from exc
            database.initialize()
        return {
            "status": "encrypted",
            "database": migration["database"],
            "backup": str(backup_path),
            "recovery_file": str(recovery_file),
            "tables": migration["tables"],
            "rows": migration["rows"],
        }
    except Exception as exc:
        if backup_path is not None or recovery_file is not None:
            raise RuntimeError(
                f"{exc} Encrypted backup retained: {backup_path or 'not created'}; "
                f"recovery file retained: {recovery_file or 'not created'}."
            ) from exc
        raise


def rotate_database_encryption_key(
    backup_passphrase: str,
    recovery_path,
    recovery_passphrase: str,
) -> dict:
    """Rotate an encrypted DB key using the existing crash-recoverable journal."""
    _validate_distinct_passphrases(backup_passphrase, recovery_passphrase)
    if not database_encryption_enabled():
        raise RuntimeError("Enable and verify SQLCipher database encryption before rotating its key.")
    load_sqlcipher()
    backup_path = None
    try:
        with database.database_exclusive():
            backup_path = create_encrypted_backup(None, backup_passphrase)
            result = rotate_encrypted_database_key(
                database_path(),
                backup_path,
                backup_passphrase,
                recovery_path,
                recovery_passphrase,
            )
            database.initialize()
        return result
    except Exception as exc:
        if backup_path is not None:
            raise RuntimeError(
                f"{exc} Encrypted pre-rotation backup retained: {backup_path}. "
                "Preserve any recovery file and key-rotation journal."
            ) from exc
        raise


def recover_database_master_key(recovery_path, recovery_passphrase: str) -> dict:
    """Recover only a missing DPAPI key, after proving it opens the live DB."""
    if not isinstance(recovery_passphrase, str) or not 12 <= len(recovery_passphrase) <= 1024:
        raise ValueError("Recovery passphrase must contain between 12 and 1024 characters.")
    if not database_encryption_enabled():
        raise RuntimeError("Database encryption is not enabled; key recovery is not applicable.")
    load_sqlcipher()
    key_path = default_key_path()
    if key_path.is_symlink() or key_path.exists():
        raise FileExistsError(
            "A protected key file already exists. Recovery will not overwrite it; preserve and review it first."
        )

    with database.database_exclusive():
        master_key = import_recovery_file(recovery_path, recovery_passphrase)
        connection = connect_encrypted(database_path(), master_key)
        try:
            check = connection.execute("PRAGMA quick_check").fetchone()
            if not check or check[0] != "ok":
                raise RuntimeError("Recovered key did not pass SQLCipher integrity validation.")
        finally:
            connection.close()
        installed = store_master_key(master_key)
        database.initialize()
    return {"status": "recovered", "key_file": str(installed)}
