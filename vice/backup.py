"""User-controlled VICE backup and data export utilities."""
import io
import json
import os
import sqlite3
import zipfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from .config import CONFIG_PATH, database_path, ROOT, database_encryption_enabled
from . import database


def create_backup(destination=None, *, allow_plaintext=False):
    """Create a legacy plaintext ZIP backup only after explicit caller opt-in."""
    if database_encryption_enabled():
        raise RuntimeError("Plaintext ZIP backups are disabled for an encrypted database. Use an encrypted backup.")
    if allow_plaintext is not True:
        raise RuntimeError(
            "Plaintext ZIP backup is disabled by default. Use create_encrypted_backup; "
            "legacy export requires allow_plaintext=True after an explicit warning."
        )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    backup_dir = ROOT / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    target = Path(destination) if destination else backup_dir / f"vice-backup-{stamp}.zip"
    target = target.expanduser().resolve()
    if target.exists():
        raise FileExistsError("Backup destination already exists. Choose a new filename; VICE will not overwrite backups.")
    target.parent.mkdir(parents=True, exist_ok=True)
    db_path = database_path()
    if not db_path.exists():
        raise FileNotFoundError("VICE database does not exist yet. Start VICE before creating a backup.")
    # Build and verify the plaintext legacy archive entirely in memory. The
    # caller has explicitly opted in; do not leave hidden plaintext snapshot files.
    with database.database_exclusive():
        with closing(sqlite3.connect(db_path)) as source, closing(sqlite3.connect(":memory:")) as snapshot:
            source.backup(snapshot)
            tables = {
                row[0] for row in snapshot.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            for table in ("paired_devices", "request_nonces"):
                if table in tables:
                    snapshot.execute(f"DELETE FROM {table}")
            snapshot.commit()
            if not hasattr(snapshot, "serialize"):
                raise RuntimeError("This Python SQLite build does not support in-memory database serialization.")
            db_bytes = snapshot.serialize()
    if not db_bytes or len(db_bytes) > 256 * 1024 * 1024:
        raise ValueError("VICE database exceeds the supported legacy backup size limit.")
    _validate_backup_database_bytes(db_bytes)

    metadata = {
        "format": "vice-backup-v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "database": "vice.db",
        "config": "config.json",
        "security_note": (
            "Plaintext legacy archive. Paired-device records and request nonces are excluded. "
            "This archive may still contain personal chat, memories, reminders, local device history "
            "and task history; keep it private."
        ),
    }
    memory_archive = io.BytesIO()
    with zipfile.ZipFile(memory_archive, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("vice.db", db_bytes)
        archive.writestr("config.json", CONFIG_PATH.read_bytes())
        archive.writestr("backup.json", json.dumps(metadata, indent=2))
    archive_bytes = memory_archive.getvalue()
    with zipfile.ZipFile(io.BytesIO(archive_bytes), "r") as archive:
        if archive.testzip() is not None:
            raise ValueError("Legacy backup archive failed its CRC integrity check.")
        if set(archive.namelist()) != {"vice.db", "config.json", "backup.json"}:
            raise ValueError("Legacy backup archive contains unexpected files.")
        _validate_backup_database_bytes(archive.read("vice.db"))

    # Exclusive creation prevents overwriting a backup even if another process
    # creates the same destination after the initial existence check.
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(archive_bytes)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return target


def list_backups():
    folder = ROOT / "backups"
    if not folder.exists():
        return []
    return sorted((p for p in folder.glob("vice-backup-*.zip") if p.is_file()), key=lambda p: p.stat().st_mtime, reverse=True)


def inspect_backup(path_text):
    path = Path(path_text).expanduser().resolve()
    if not path.is_file() or path.suffix.lower() != ".zip":
        raise ValueError("Select an existing VICE ZIP backup.")
    with zipfile.ZipFile(path, "r") as archive:
        names = set(archive.namelist())
        if not {"backup.json", "vice.db", "config.json"}.issubset(names):
            raise ValueError("This archive is not a complete supported VICE backup.")
        if any(name.startswith(("/", "\\\\")) or ".." in Path(name).parts for name in names):
            raise ValueError("Backup contains an unsafe path.")
        metadata = json.loads(archive.read("backup.json").decode("utf-8"))
        if metadata.get("format") != "vice-backup-v1":
            raise ValueError("Unsupported backup format.")
        return {"path": str(path), "created_at": metadata.get("created_at", "unknown"),
                "files": sorted(names), "security_note": metadata.get("security_note", "")}



def _validate_backup_database_connection(db):
    """Validate an already-open SQLite snapshot without changing its contents."""
    required = {
        "messages", "audit_events", "paired_devices", "user_memories",
        "reminders", "task_runs", "task_steps",
    }
    result = db.execute("PRAGMA quick_check").fetchone()
    if not result or result[0] != "ok":
        raise ValueError("Backup database failed SQLite integrity validation.")
    objects = db.execute(
        "SELECT type, name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
    ).fetchall()
    tables = {name for kind, name in objects if kind == "table"}
    unexpected = [(kind, name) for kind, name in objects if kind not in {"table", "index"}]
    if not required.issubset(tables):
        missing = sorted(required - tables)
        raise ValueError("Backup database is missing required VICE tables: " + ", ".join(missing))
    if unexpected:
        raise ValueError("Backup database contains unsupported schema objects.")
    # Conversation and notification history are additive tables. Keep them optional
    # so older backups remain restorable and are migrated by initialize().
    allowed_tables = required | {
        "conversations", "conversation_summaries", "recurring_reminders",
        "request_nonces", "battery_samples", "workflow_definitions",
        "conversation_action_state", "notifications", "vice_byok_usage"
    }
    if not tables.issubset(allowed_tables):
        raise ValueError("Backup database contains unknown tables; restore was refused.")


def _validate_backup_database(path):
    """Validate a staged SQLite snapshot without opening it for writes."""
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        _validate_backup_database_connection(db)


def _validate_backup_database_bytes(data):
    """Validate a SQLite image in memory; never materialize plaintext to disk."""
    if not isinstance(data, (bytes, bytearray, memoryview)) or not data:
        raise ValueError("Backup database image is empty or invalid.")
    with closing(sqlite3.connect(":memory:")) as db:
        if not hasattr(db, "deserialize"):
            raise RuntimeError("This Python SQLite build cannot validate in-memory database images.")
        try:
            db.deserialize(bytes(data))
            _validate_backup_database_connection(db)
        except sqlite3.DatabaseError as exc:
            raise ValueError("Backup database image is invalid or corrupt.") from exc


def restore_backup(path_text, *, pre_restore_passphrase=None):
    """Restore a legacy ZIP only after creating an encrypted pre-restore backup.

    The live config and paired-device credentials are never restored. A passphrase
    is mandatory so the current database is preserved in an encrypted archive.
    Only a validated vice.db snapshot is installed.
    """
    if database_encryption_enabled():
        raise RuntimeError("Plaintext ZIP restore is disabled for an encrypted database. Use encrypted restore.")
    if not isinstance(pre_restore_passphrase, str) or len(pre_restore_passphrase) < 12:
        raise ValueError(
            "Legacy ZIP restore requires a 12+ character passphrase for its encrypted pre-restore backup."
        )
    inspected = inspect_backup(path_text)
    archive_path = Path(inspected["path"])
    live_db = database_path().expanduser().resolve()
    if not live_db.exists():
        raise FileNotFoundError("Current VICE database is missing; start VICE before restoring.")
    live_db.parent.mkdir(parents=True, exist_ok=True)

    max_database_bytes = 256 * 1024 * 1024
    # Validate archive contents and configuration before touching the live DB.
    with zipfile.ZipFile(archive_path, "r") as archive:
        archive_infos = archive.infolist()
        infos = {item.filename: item for item in archive_infos}
        if len(infos) != len(archive_infos):
            raise ValueError("Backup contains duplicate archive entries.")
        if set(infos) != {"backup.json", "vice.db", "config.json"}:
            raise ValueError("Backup contains unexpected or missing files.")
        db_info = infos["vice.db"]
        if db_info.file_size <= 0 or db_info.file_size > max_database_bytes:
            raise ValueError("Backup database size is outside the supported limit (256 MB).")
        if infos["config.json"].file_size > 1_000_000 or infos["backup.json"].file_size > 64_000:
            raise ValueError("Backup metadata/configuration exceeds the supported size limit.")
        config = json.loads(archive.read("config.json").decode("utf-8"))
        if not isinstance(config, dict) or not all(
            key in config for key in ("ollama_base_url", "model", "system_prompt", "search_roots")
        ):
            raise ValueError("Backup configuration is malformed. Nothing was restored.")
        db_bytes = archive.read("vice.db")
    if len(db_bytes) <= 0 or len(db_bytes) > max_database_bytes:
        raise ValueError("Backup database exceeded the supported size limit.")
    _validate_backup_database_bytes(db_bytes)

    # Keep a restorable encrypted current-state archive before replacing live data.
    # The re-entrant database lock prevents VICE writes racing the in-memory swap.
    from .encrypted_backup import (
        create_encrypted_backup,
        _replace_plaintext_database_from_bytes,
        _restore_database_from_encrypted_pre_restore,
    )
    with database.database_exclusive():
        pre_restore_backup = create_encrypted_backup(
            ROOT / "recovery" / f"vice-legacy-restore-recovery-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f')}.vicebackup",
            pre_restore_passphrase,
            _include_pairing_for_recovery=True,
        )
        try:
            _replace_plaintext_database_from_bytes(
                db_bytes, live_db, remove_pairing=True
            )
            # Adds newer additive tables where possible; it does not overwrite records.
            database.initialize()
        except Exception as restore_error:
            try:
                _restore_database_from_encrypted_pre_restore(
                    pre_restore_backup, pre_restore_passphrase, live_db, False
                )
            except Exception as rollback_error:
                raise RuntimeError(
                    f"Restore failed; the encrypted pre-restore backup remains at {pre_restore_backup}."
                ) from rollback_error
            raise restore_error
    return {
        "restored_from": str(archive_path),
        "pre_restore_backup": str(pre_restore_backup),
        "database": str(live_db),
        "config_restored": False,
        "paired_devices_restored": False,
    }
