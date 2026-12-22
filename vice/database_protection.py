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
