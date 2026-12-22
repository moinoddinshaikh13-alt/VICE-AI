"""Explicit, backup-backed plaintext-to-SQLCipher enablement workflow.

This orchestration is opt-in and is never called during normal startup. It
keeps VICE's in-process database lock across the recovery snapshot, recovery
key export, SQLCipher migration and configuration flip so a same-process
writer cannot change records between the backup and migration.
"""
from __future__ import annotations

import hmac
import os
from pathlib import Path

from . import database
from .config import database_encryption_enabled, database_path
from .key_store import default_key_path


_SQLITE_HEADER = b"SQLite format 3\x00"


def _ensure_windows_dpapi() -> None:
    if os.name != "nt":
        raise RuntimeError(
            "Live database encryption currently requires Windows DPAPI. "
            "VICE has not enabled a plaintext key-storage fallback."
        )


def enable_database_encryption(
    backup_passphrase: str,
    recovery_path: str | os.PathLike,
    recovery_passphrase: str,
) -> dict:
    """Create verified recovery material, migrate the live DB, then enable SQLCipher.

    The recovery envelope must be saved outside VICE's local database directory.
    The backup and recovery passphrases must be distinct. Existing database,
    config, key and recovery files are never overwritten.
    """
    _ensure_windows_dpapi()
    if not isinstance(backup_passphrase, str) or len(backup_passphrase) < 12:
        raise ValueError("Encrypted backup passphrase must contain at least 12 characters.")
    if not isinstance(recovery_passphrase, str) or len(recovery_passphrase) < 12:
        raise ValueError("Master-key recovery passphrase must contain at least 12 characters.")
    if hmac.compare_digest(backup_passphrase, recovery_passphrase):
        raise ValueError("Use different passphrases for the encrypted backup and master-key recovery file.")

    target = database_path()
    if target.is_symlink() or not target.is_file():
        raise ValueError("VICE database must be an existing regular file, not a symbolic link.")
    with target.open("rb") as stream:
        header = stream.read(16)
    if header != _SQLITE_HEADER:
        if database_encryption_enabled():
            raise RuntimeError("VICE database encryption is already enabled.")
        raise RuntimeError(
            "The database is not plaintext SQLite while the encryption setting is disabled. "
            "No migration was attempted; inspect the database and recovery state first."
        )

    recovery = Path(recovery_path).expanduser()
    if not recovery.is_absolute():
        raise ValueError("Choose an absolute destination for the separate master-key recovery file.")
    recovery_resolved = recovery.resolve(strict=False)
    data_roots = {target.parent.resolve(strict=False)}
    key_path = default_key_path()
    data_roots.add(key_path.parent.parent.resolve(strict=False))
    if any(
        recovery_resolved == data_root or data_root in recovery_resolved.parents
        for data_root in data_roots
    ):
        raise ValueError(
            "Save the master-key recovery file outside VICE's local data directory, "
            "preferably on removable or otherwise separately protected storage."
        )
    if recovery.exists() or recovery.is_symlink():
        raise FileExistsError("The selected recovery destination already exists. VICE will not overwrite it.")

    # database_exclusive() is an RLock. The nested backup/migration/config
    # helpers acquire the same lock, keeping the entire workflow serialized
    # against VICE's ordinary in-process database transactions.
    with database.database_exclusive():
        if database_encryption_enabled():
            raise RuntimeError("Database encryption was enabled by another operation; nothing was changed.")

        from .encrypted_backup import create_encrypted_backup
        from .key_store import load_or_create_master_key
        from .key_recovery import export_recovery_file, import_recovery_file
        from .sqlcipher_backend import (
            SQLCipherUnavailable,
            load_sqlcipher,
            migrate_plaintext_database,
        )

        # Fail before creating a backup, key or recovery file if SQLCipher is
        # not available in this Python environment.
        try:
            load_sqlcipher()
        except SQLCipherUnavailable as exc:
            raise RuntimeError(
                f"SQLCipher preflight failed before creating recovery files: {exc}"
            ) from exc
        from .security_settings import set_database_encryption_enabled

        # Include pairing state in this specific recovery snapshot. Ordinary
        # user-created encrypted backups continue to omit pairing tokens.
        backup = create_encrypted_backup(
            None,
            backup_passphrase,
            _include_pairing_for_recovery=True,
        )
        key = load_or_create_master_key()
        recovery_file = export_recovery_file(key, recovery_resolved, recovery_passphrase)

        # Verify the exported recovery file before any live-database replacement.
        recovered_key = import_recovery_file(recovery_file, recovery_passphrase)
        if not hmac.compare_digest(key, recovered_key):
            raise RuntimeError(
                "The exported recovery file did not reproduce the protected master key. "
                "The live database was not migrated; keep the generated recovery material for inspection."
            )

        migration = migrate_plaintext_database(
            target,
            key,
            backup,
            backup_passphrase,
        )
        try:
            set_database_encryption_enabled(True)
        except Exception as exc:
            raise RuntimeError(
                "SQLCipher migration completed, but VICE could not commit the encryption setting. "
                "Do not restart or delete recovery files. The encrypted database, protected key, "
                f"backup ({backup}) and recovery file ({recovery_file}) were preserved. "
                "Repair the configuration flag only after verifying the key and database."
            ) from exc

        connection = database.connect_database()
        try:
            integrity = connection.execute("PRAGMA quick_check").fetchone()
            if not integrity or integrity[0] != "ok":
                raise RuntimeError("SQLCipher database failed the final post-migration integrity check.")
        finally:
            connection.close()

    return {
        "database": str(target),
        "backup": str(backup),
        "recovery_file": str(recovery_file),
        "cipher_version": migration.get("cipher_version", "SQLCipher 4"),
        "tables": int(migration.get("tables", 0)),
        "rows": int(migration.get("rows", 0)),
        "encryption_enabled": True,
    }


def database_protection_status() -> dict:
    """Return a read-only status without exposing key material or passphrases."""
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
            "message": "The VICE database file is missing.",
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
            "message": "The VICE database cannot be inspected; no changes were made.",
        }

    try:
        from .sqlcipher_backend import load_sqlcipher
        load_sqlcipher()
        sqlcipher_available = True
    except Exception:
        sqlcipher_available = False

    try:
        key_path = default_key_path()
        key_exists = key_path.is_file() and not key_path.is_symlink()
        key_is_symlink = key_path.is_symlink()
    except Exception:
        key_exists = False
        key_is_symlink = False

    if not encrypted and plaintext:
        return {
            "state": "unencrypted",
            "encrypted": False,
            "sqlcipher_available": sqlcipher_available,
            "key_state": "unsafe" if key_is_symlink else ("present" if key_exists else "not_created"),
            "message": (
                "Database encryption is OFF. The database is local SQLite; Windows current-user "
                "ACLs are not equivalent to encryption."
            ),
        }
    if encrypted and plaintext:
        return {
            "state": "config_database_mismatch",
            "encrypted": True,
            "sqlcipher_available": sqlcipher_available,
            "key_state": "unsafe" if key_is_symlink else ("present" if key_exists else "missing"),
            "message": (
                "Configuration says SQLCipher is enabled, but the database has a plaintext SQLite "
                "header. Do not change the flag or delete recovery files."
            ),
        }
    if not encrypted and not plaintext:
        return {
            "state": "config_database_mismatch",
            "encrypted": False,
            "sqlcipher_available": sqlcipher_available,
            "key_state": "unsafe" if key_is_symlink else ("present" if key_exists else "missing"),
            "message": (
                "The database does not have a plaintext SQLite header, but configuration says "
                "encryption is OFF. Do not restart or rewrite the database until reviewed."
            ),
        }
    if not sqlcipher_available:
        return {
            "state": "sqlcipher_unavailable",
            "encrypted": True,
            "sqlcipher_available": False,
            "key_state": "present" if key_exists else "missing",
            "message": "The database is marked encrypted, but the SQLCipher driver is unavailable.",
        }
    rotation_journal = key_path.with_name(key_path.name + ".rotation.json")
    if rotation_journal.exists() or rotation_journal.is_symlink():
        return {
            "state": "rotation_recovery_pending",
            "encrypted": True,
            "sqlcipher_available": True,
            "key_state": "rotation_pending",
            "message": (
                "A SQLCipher key-rotation recovery journal is present. Preserve the database, "
                "protected key, journal, staging file and recovery files; startup will attempt "
                "the existing journal recovery before opening the main UI."
            ),
        }
    if key_is_symlink:
        return {
            "state": "key_invalid_or_database_corrupt",
            "encrypted": True,
            "sqlcipher_available": True,
            "key_state": "unsafe",
            "message": "The protected key path is a symbolic link. Preserve all database and recovery files.",
        }
    if not key_exists:
        return {
            "state": "key_missing",
            "encrypted": True,
            "sqlcipher_available": True,
            "key_state": "missing",
            "message": "The database is encrypted but its protected DPAPI master-key file is missing.",
        }

    try:
        # Inspect the protected key without calling database.connect_database(),
        # because normal DB startup may automatically mutate a pending rotation
        # journal. This status check must not initiate recovery or change files.
        from .key_store import _default_protector
        from .sqlcipher_backend import connect_encrypted

        _protect, unprotect = _default_protector()
        key = unprotect(key_path.read_bytes())
        if not isinstance(key, bytes) or len(key) != 32:
            raise ValueError("Protected master key has an invalid value.")
        connection = connect_encrypted(target, key)
        try:
            check = connection.execute("PRAGMA quick_check").fetchone()
            if not check or check[0] != "ok":
                raise RuntimeError("SQLCipher integrity check failed.")
        finally:
            connection.close()
    except Exception:
        return {
            "state": "key_invalid_or_database_corrupt",
            "encrypted": True,
            "sqlcipher_available": True,
            "key_state": "invalid",
            "message": (
                "The protected key could not verify the encrypted database. Preserve the database, "
                "key file, recovery file and rotation journal."
            ),
        }
    return {
        "state": "encrypted",
        "encrypted": True,
        "sqlcipher_available": True,
        "key_state": "valid",
        "message": "Database encryption is enabled and SQLCipher integrity validation passed.",
    }


def _validate_recovery_destination(target: Path, recovery_path) -> Path:
    recovery = Path(recovery_path).expanduser()
    if not recovery.is_absolute():
        raise ValueError("Choose an absolute path for the recovery file.")
    if recovery.exists() or recovery.is_symlink():
        raise FileExistsError("The recovery file already exists; VICE will not overwrite it.")
    resolved = recovery.resolve(strict=False)
    key_root = default_key_path().parent.parent.resolve(strict=False)
    data_roots = {target.parent.resolve(strict=False), key_root}
    if any(resolved == root or root in resolved.parents for root in data_roots):
        raise ValueError(
            "Save the master-key recovery file outside VICE's local data directory, "
            "preferably on removable or otherwise separately protected storage."
        )
    return resolved


def rotate_database_encryption_key(
    backup_passphrase: str,
    recovery_path,
    recovery_passphrase: str,
) -> dict:
    """Rotate the SQLCipher key with an encrypted full-state backup and journal."""
    _ensure_windows_dpapi()
    for label, value in (("Backup", backup_passphrase), ("Recovery", recovery_passphrase)):
        if not isinstance(value, str) or len(value) < 12:
            raise ValueError(f"{label} passphrase must contain at least 12 characters.")
        if len(value) > 1024:
            raise ValueError(f"{label} passphrase is too long.")
    if hmac.compare_digest(backup_passphrase, recovery_passphrase):
        raise ValueError("Use separate passphrases for the backup and recovery file.")
    if not database_encryption_enabled():
        raise RuntimeError("Enable and verify SQLCipher encryption before rotating the key.")

    target = Path(database_path()).expanduser()
    if target.is_symlink() or not target.is_file():
        raise RuntimeError("The encrypted database is missing or has an unsafe path.")
    recovery = _validate_recovery_destination(target, recovery_path)

    from .encrypted_backup import create_encrypted_backup
    from .key_rotation import rotate_encrypted_database_key
    from .sqlcipher_backend import load_sqlcipher

    load_sqlcipher()
    backup_path = None
    try:
        with database.database_exclusive():
            if not database_encryption_enabled():
                raise RuntimeError("Database encryption was disabled by another operation.")
            backup_path = create_encrypted_backup(
                None, backup_passphrase, _include_pairing_for_recovery=True
            )
            result = rotate_encrypted_database_key(
                target, backup_path, backup_passphrase, recovery, recovery_passphrase
            )
            connection = database.connect_database()
            try:
                check = connection.execute("PRAGMA quick_check").fetchone()
                if not check or check[0] != "ok":
                    raise RuntimeError("Post-rotation SQLCipher integrity validation failed.")
            finally:
                connection.close()
        return {**result, "backup": str(backup_path)}
    except Exception as exc:
        if backup_path is not None:
            raise RuntimeError(
                f"{exc} Encrypted pre-rotation backup retained: {backup_path}. "
                "Preserve the key-rotation journal and all recovery files."
            ) from exc
        raise


def recover_database_master_key(recovery_path, recovery_passphrase: str) -> dict:
    """Install a recovered DPAPI key only after it proves it opens the live DB."""
    _ensure_windows_dpapi()
    if not isinstance(recovery_passphrase, str) or not 12 <= len(recovery_passphrase) <= 1024:
        raise ValueError("Recovery passphrase must contain between 12 and 1024 characters.")
    if not database_encryption_enabled():
        raise RuntimeError("Database encryption is not enabled; key recovery is not applicable.")

    target = Path(database_path()).expanduser()
    if target.is_symlink() or not target.is_file():
        raise RuntimeError("The encrypted database is missing or has an unsafe path.")
    key_path = default_key_path()
    if key_path.is_symlink() or key_path.exists():
        raise FileExistsError(
            "A protected key file already exists. Recovery will not overwrite it; preserve and review it first."
        )
    recovery = Path(recovery_path).expanduser()
    if recovery.is_symlink() or not recovery.is_file():
        raise FileNotFoundError("Select an existing regular VICE recovery file.")

    from .key_recovery import import_recovery_file
    from .sqlcipher_backend import connect_encrypted, load_sqlcipher
    from .key_store import store_master_key

    load_sqlcipher()
    with database.database_exclusive():
        if key_path.is_symlink() or key_path.exists():
            raise FileExistsError(
                "A protected key file appeared during recovery. VICE will not overwrite it."
            )
        master_key = import_recovery_file(recovery, recovery_passphrase)
        connection = connect_encrypted(target, master_key)
        try:
            check = connection.execute("PRAGMA quick_check").fetchone()
            if not check or check[0] != "ok":
                raise RuntimeError("The recovery key did not pass SQLCipher integrity validation.")
        finally:
            connection.close()
        installed = store_master_key(master_key)
        connection = database.connect_database()
        try:
            check = connection.execute("PRAGMA quick_check").fetchone()
            if not check or check[0] != "ok":
                raise RuntimeError("The installed DPAPI key failed the final database integrity check.")
        finally:
            connection.close()
    return {"status": "recovered", "key_file": str(installed)}
