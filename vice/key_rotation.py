"""Crash-recoverable SQLCipher master-key rotation.

Rotation never rekeys the live database in place. It checkpoints the live DB,
copies it to a same-directory staging file, rekeys and validates that copy,
then records both DPAPI-protected keys in a recovery journal before the
atomic database replacement. On the next database open, the journal determines
which key matches the database and finalizes the protected key file.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
from pathlib import Path
import secrets
import zipfile
import shutil

from .key_store import default_key_path, _default_protector
from .sqlcipher_backend import connect_encrypted, _table_counts
from .windows_acl import secure_current_user_acl

_FORMAT = "vice-key-rotation-v2"
_LEGACY_FORMAT = "vice-key-rotation-v1"


def _key_paths(database_path, key_path=None):
    database = Path(database_path).expanduser()
    if database.is_symlink() or not database.is_file():
        raise ValueError("Encrypted database must be an existing regular file, not a symbolic link.")
    database = database.resolve(strict=True)
    key = Path(key_path).expanduser() if key_path is not None else default_key_path()
    if key.is_symlink():
        raise ValueError("Protected master-key path must not be a symbolic link.")
    journal = key.with_name(key.name + ".rotation.json")
    stage = database.with_name(database.name + ".key-rotation-stage.tmp")
    return database, key, journal, stage


def _validate_key(value):
    if not isinstance(value, bytes) or len(value) != 32:
        raise ValueError("VICE master key must be exactly 32 bytes.")


def _verify_authenticated_backup(path, passphrase):
    from .encrypted_backup import _unpack, _MAX_DB

    path = Path(path).expanduser()
    if path.is_symlink() or not path.is_file():
        raise ValueError("Pre-rotation backup must be an existing regular file.")
    plaintext = _unpack(path.resolve(strict=True), passphrase)
    try:
        with zipfile.ZipFile(io.BytesIO(plaintext), "r") as archive:
            infos = archive.infolist()
            names = [info.filename for info in infos]
            if len(names) != 3 or set(names) != {"vice.db", "config.json", "backup.json"}:
                raise ValueError("Pre-rotation backup does not contain the expected VICE archive entries.")
            if len(set(names)) != len(names):
                raise ValueError("Pre-rotation backup contains duplicate archive paths.")
            for info in infos:
                parts = Path(info.filename).parts
                if info.is_dir() or Path(info.filename).is_absolute() or ".." in parts:
                    raise ValueError("Pre-rotation backup contains an unsafe archive path.")
                mode = (info.external_attr >> 16) & 0o170000
                if mode == 0o120000:
                    raise ValueError("Pre-rotation backup contains a symbolic link.")
            sizes = {info.filename: info.file_size for info in infos}
            if sizes["vice.db"] <= 0 or sizes["vice.db"] > _MAX_DB:
                raise ValueError("Pre-rotation backup database size is invalid.")
            if sizes["config.json"] > 1024 * 1024 or sizes["backup.json"] > 64 * 1024:
                raise ValueError("Pre-rotation backup metadata exceeds its size limit.")
            if archive.testzip() is not None:
                raise ValueError("Pre-rotation backup ZIP integrity check failed.")
            db_bytes = archive.read("vice.db")
            if not db_bytes.startswith(b"SQLite format 3\x00"):
                raise ValueError("Pre-rotation backup does not contain a plaintext SQLite snapshot.")
            config = json.loads(archive.read("config.json").decode("utf-8"))
            metadata = json.loads(archive.read("backup.json").decode("utf-8"))
            if not isinstance(config, dict):
                raise ValueError("Pre-rotation backup config is invalid.")
            if not isinstance(metadata, dict) or metadata.get("format") != "vice-backup-v2" or metadata.get("database") != "vice.db":
                raise ValueError("Pre-rotation backup metadata is invalid.")
    except (zipfile.BadZipFile, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Pre-rotation backup is not a valid authenticated VICE backup archive.") from exc
    return True


def _atomic_store_key(key_path: Path, key: bytes, protect):
    _validate_key(key)
    key_path.parent.mkdir(parents=True, exist_ok=True)
    secure_current_user_acl(key_path.parent, is_directory=True)
    protected = protect(key)
    if not isinstance(protected, bytes) or not protected or len(protected) > 64 * 1024:
        raise ValueError("Key protection backend returned an invalid protected key.")
    temp = key_path.with_name(key_path.name + "." + secrets.token_hex(8) + ".tmp")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(protected)
            stream.flush()
            os.fsync(stream.fileno())
        secure_current_user_acl(temp, is_directory=False)
        os.replace(temp, key_path)
        secure_current_user_acl(key_path, is_directory=False)
    finally:
        temp.unlink(missing_ok=True)


def _recovery_file_record(path):
    """Capture an identity for a VICE-created recovery file without trusting its path later."""
    target = Path(path).expanduser()
    if target.is_symlink() or not target.is_file():
        raise ValueError("New VICE recovery file is missing or is not a regular file.")
    size = target.stat().st_size
    if size <= 0 or size > 64 * 1024:
        raise ValueError("New VICE recovery file has an invalid size.")
    return {
        "path": str(target.resolve(strict=True)),
        "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
    }


def _remove_recovery_file_if_unchanged(record):
    """Delete only the exact recovery envelope created by this rotation."""
    if not isinstance(record, dict) or set(record) != {"path", "sha256"}:
        return False
    path_text, digest = record.get("path"), record.get("sha256")
    if not isinstance(path_text, str) or not path_text or not isinstance(digest, str):
        return False
    if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
        return False
    target = Path(path_text)
    try:
        if target.is_symlink() or not target.is_file():
            return False
        size = target.stat().st_size
        if size <= 0 or size > 64 * 1024:
            return False
        if not secrets.compare_digest(hashlib.sha256(target.read_bytes()).hexdigest(), digest):
            return False
        target.unlink()
        return True
    except OSError:
        return False


def _write_journal(
    journal: Path, old_key: bytes, new_key: bytes, protect, recovery_file_record=None
):
    if journal.exists() or journal.is_symlink():
        raise FileExistsError("A previous key-rotation journal exists. Resolve it before starting another rotation.")
    old_blob = protect(old_key)
    new_blob = protect(new_key)
    payload = {
        "format": _FORMAT,
        "old_key": base64.b64encode(old_blob).decode("ascii"),
        "new_key": base64.b64encode(new_blob).decode("ascii"),
        "recovery_file": recovery_file_record,
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    journal.parent.mkdir(parents=True, exist_ok=True)
    secure_current_user_acl(journal.parent, is_directory=True)
    fd = os.open(journal, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    secure_current_user_acl(journal, is_directory=False)


def _open_and_check(database: Path, key: bytes):
    connection = connect_encrypted(database, key)
    try:
        integrity = connection.execute("PRAGMA quick_check").fetchone()
        if not integrity or integrity[0] != "ok":
            raise ValueError("Encrypted database failed integrity validation.")
        return _table_counts(connection)
    finally:
        connection.close()


def recover_pending_key_rotation(database_path, key_path=None, protector=None):
    'Recover an interrupted rotation before the encrypted DB is opened.'
    database, key_file, journal, stage = _key_paths(database_path, key_path)
    if not journal.exists():
        return False
    if journal.is_symlink() or not journal.is_file() or journal.stat().st_size > 128 * 1024:
        raise RuntimeError("VICE key-rotation journal is unsafe or exceeds its size limit.")
    protect, unprotect = protector or _default_protector()

    try:
        payload = json.loads(journal.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("Unsupported key-rotation journal structure.")
        journal_format = payload.get("format")
        if journal_format == _LEGACY_FORMAT:
            if set(payload) != {"format", "old_key", "new_key"}:
                raise ValueError("Unsupported legacy key-rotation journal structure.")
            recovery_file_record = None
        elif journal_format == _FORMAT:
            if set(payload) != {"format", "old_key", "new_key", "recovery_file"}:
                raise ValueError("Unsupported key-rotation journal structure.")
            recovery_file_record = payload["recovery_file"]
            if recovery_file_record is not None:
                if (
                    not isinstance(recovery_file_record, dict)
                    or set(recovery_file_record) != {"path", "sha256"}
                    or not isinstance(recovery_file_record.get("path"), str)
                    or not Path(recovery_file_record["path"]).is_absolute()
                    or not isinstance(recovery_file_record.get("sha256"), str)
                    or len(recovery_file_record["sha256"]) != 64
                    or any(ch not in "0123456789abcdef" for ch in recovery_file_record["sha256"])
                ):
                    raise ValueError("Key-rotation recovery-file identity is invalid.")
        else:
            raise ValueError("Unsupported key-rotation journal version.")
        old_blob = base64.b64decode(payload["old_key"], validate=True)
        new_blob = base64.b64decode(payload["new_key"], validate=True)
        old_key = unprotect(old_blob)
        new_key = unprotect(new_blob)
        _validate_key(old_key)
        _validate_key(new_key)
    except Exception:
        # A crash while writing the journal can only happen before DB replacement.
        # If the currently stored key still opens the DB, discard the incomplete
        # journal and stage file. Otherwise fail closed and preserve all evidence.
        try:
            if key_file.is_symlink() or not key_file.is_file():
                raise FileNotFoundError("Current protected key is unavailable.")
            active_key = unprotect(key_file.read_bytes())
            _validate_key(active_key)
            _open_and_check(database, active_key)
        except Exception as active_error:
            raise RuntimeError(
                "VICE key-rotation journal is malformed and the active key cannot verify the database. "
                "Do not delete the journal, database or backups."
            ) from active_error
        journal.unlink(missing_ok=True)
        if stage.is_file() and not stage.is_symlink():
            stage.unlink(missing_ok=True)
        return "recovered-before-database-swap"

    old_valid = new_valid = False
    try:
        _open_and_check(database, old_key)
        old_valid = True
    except Exception:
        pass
    try:
        _open_and_check(database, new_key)
        new_valid = True
    except Exception:
        pass

    if old_valid == new_valid:
        raise RuntimeError(
            "VICE could not uniquely identify the active database key during rotation recovery. "
            "The journal and database were preserved; do not delete them."
        )

    selected = new_key if new_valid else old_key
    _atomic_store_key(key_file, selected, protect)
    if old_valid and recovery_file_record is not None:
        # The database never switched, so this new-key recovery envelope is
        # orphaned. Delete it only when it is still the exact file VICE created.
        _remove_recovery_file_if_unchanged(recovery_file_record)
    if stage.is_file() and not stage.is_symlink():
        stage.unlink(missing_ok=True)
    journal.unlink(missing_ok=True)
    return "completed-new-key" if new_valid else "restored-old-key"


def _rotate_encrypted_database_key_locked(
    database_path,
    backup_path,
    backup_passphrase: str,
    recovery_path,
    recovery_passphrase: str,
    key_path=None,
    protector=None,
):
    'Rotate an encrypted database key through a validated staged copy.'
    if os.name != "nt" and protector is None:
        raise RuntimeError("Master-key rotation requires Windows DPAPI; no plaintext fallback is permitted.")
    database, key_file, journal, stage = _key_paths(database_path, key_path)
    if journal.exists() or journal.is_symlink():
        raise FileExistsError("A pending key-rotation journal must be recovered before another rotation.")
    if stage.exists() or stage.is_symlink():
        raise FileExistsError("A previous key-rotation staging file exists. Resolve it before retrying.")
    if key_file.is_symlink() or not key_file.is_file():
        raise FileNotFoundError("The existing protected master key is missing.")
    if recovery_passphrase == backup_passphrase:
        raise ValueError("Use separate passphrases for the encrypted backup and new-key recovery file.")

    protect, unprotect = protector or _default_protector()
    old_key = unprotect(key_file.read_bytes())
    _validate_key(old_key)

    # Authenticate the outer AES-GCM envelope and validate the actual VICE
    # backup ZIP, metadata, SQLite header and bounded entry sizes.
    _verify_authenticated_backup(backup_path, backup_passphrase)

    from .key_recovery import export_recovery_file
    new_key = secrets.token_bytes(32)

    source = connect_encrypted(database, old_key)
    try:
        integrity = source.execute("PRAGMA quick_check").fetchone()
        if not integrity or integrity[0] != "ok":
            raise ValueError("Current encrypted database failed integrity validation.")
        source_counts = _table_counts(source)
        checkpoint = source.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        if checkpoint and int(checkpoint[0]) != 0:
            raise RuntimeError("Database is busy. Close other VICE activity and retry key rotation.")
        mode = source.execute("PRAGMA journal_mode=DELETE").fetchone()
        if mode and str(mode[0]).lower() != "delete":
            raise RuntimeError("Could not switch the database to a safe journal mode for key rotation.")
    finally:
        source.close()

    for sidecar in (Path(str(database) + "-wal"), Path(str(database) + "-shm")):
        if sidecar.exists() and sidecar.stat().st_size:
            raise RuntimeError("Database WAL/SHM sidecar remains. Close VICE processes and retry.")
        if sidecar.exists():
            sidecar.unlink(missing_ok=True)

    journal_written = False
    recovery_file_record = None
    try:
        shutil.copy2(database, stage)
        # The staging database contains the same sensitive records as the live DB.
        # Apply the restrictive ACL before SQLCipher opens or rekeys the copy.
        secure_current_user_acl(stage, is_directory=False)
        staged = connect_encrypted(stage, old_key)
        try:
            staged.execute(f'''PRAGMA rekey = "x'{new_key.hex()}'"''')
            staged.commit()
        finally:
            staged.close()

        new_counts = _open_and_check(stage, new_key)
        if new_counts != source_counts:
            raise ValueError("Rekeyed staging database row counts do not match the source.")
        try:
            _open_and_check(stage, old_key)
        except Exception:
            pass
        else:
            raise ValueError("Staging database still opens with the old key after rekey.")

        recovery_file = export_recovery_file(new_key, recovery_path, recovery_passphrase)
        recovery_file_record = _recovery_file_record(recovery_file)
        _write_journal(
            journal, old_key, new_key, protect,
            recovery_file_record=recovery_file_record,
        )
        journal_written = True
        os.replace(stage, database)
        _open_and_check(database, new_key)
        _atomic_store_key(key_file, new_key, protect)
        journal.unlink(missing_ok=True)
        return {
            "database": str(database),
            "backup": str(Path(backup_path).expanduser().resolve()),
            "recovery_file": str(recovery_file),
            "tables": len(new_counts),
            "rows": sum(new_counts.values()),
            "rotation": "completed",
        }
    finally:
        if not journal_written and recovery_file_record is not None:
            _remove_recovery_file_if_unchanged(recovery_file_record)
        if not journal_written and stage.exists() and not stage.is_symlink():
            stage.unlink(missing_ok=True)


def rotate_encrypted_database_key(*args, **kwargs):
    """Run key rotation while ordinary VICE database transactions are paused."""
    from . import database
    with database.database_exclusive():
        return _rotate_encrypted_database_key_locked(*args, **kwargs)
