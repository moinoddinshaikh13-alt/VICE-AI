"""User-controlled VICE backup and data export utilities."""
import json
import os
import shutil
import sqlite3
import uuid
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
    token = uuid.uuid4().hex
    snapshot = target.with_name(f".{target.name}.{token}.snapshot.tmp")
    staged_archive = target.with_name(f".{target.name}.{token}.archive.tmp")
    verified_db = target.with_name(f".{target.name}.{token}.verify.tmp")
    try:
        # Serialize the SQLite snapshot against VICE's normal database transactions.
        with database.database_exclusive():
            with closing(sqlite3.connect(db_path)) as source, closing(sqlite3.connect(snapshot)) as copy:
                source.backup(copy)
                copy.execute("DELETE FROM paired_devices")
                copy.commit()
        _validate_backup_database(snapshot)
        metadata = {
            "format": "vice-backup-v1",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "database": "vice.db",
            "config": "config.json",
            "security_note": "Paired-device records excluded. This archive may still contain personal chat, memories, reminders, local device history and task history; keep it private."
        }
        with zipfile.ZipFile(staged_archive, "x", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.write(snapshot, "vice.db")
            archive.write(CONFIG_PATH, "config.json")
            archive.writestr("backup.json", json.dumps(metadata, indent=2))
        # Re-open and verify the exact bytes that will be published, not just the
        # in-memory source snapshot. A partial/corrupt archive is never exposed.
        with zipfile.ZipFile(staged_archive, "r") as archive:
            if archive.testzip() is not None:
                raise ValueError("Staged backup archive failed its CRC integrity check.")
            if set(archive.namelist()) != {"vice.db", "config.json", "backup.json"}:
                raise ValueError("Staged backup archive contains unexpected files.")
            with archive.open("vice.db", "r") as source, verified_db.open("xb") as destination:
                shutil.copyfileobj(source, destination)
        _validate_backup_database(verified_db)
        # Hard-link publication is atomic and refuses to overwrite a destination
        # created by another process after the initial existence check.
        os.link(staged_archive, target)
        return target
    finally:
        for temporary in (snapshot, staged_archive, verified_db):
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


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
        "conversation_action_state", "notifications"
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
    stage = live_db.with_name(live_db.name + ".restore-stage.tmp")
    rollback = live_db.with_name(live_db.name + ".restore-rollback.tmp")
    if stage.exists() or rollback.exists():
        raise FileExistsError("A previous restore staging file exists. Resolve it before retrying.")

    replacement_done = False
    try:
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
            with archive.open("vice.db", "r") as source, stage.open("xb") as target:
                copied = 0
                while True:
                    chunk = source.read(1024 * 1024)
                    if not chunk:
                        break
                    copied += len(chunk)
                    if copied > max_database_bytes:
                        raise ValueError("Backup database exceeded the supported size limit.")
                    target.write(chunk)
                target.flush()
                os.fsync(target.fileno())

        _validate_backup_database(stage)
        # Pairing credentials are never imported, even from a hand-crafted archive.
        with closing(sqlite3.connect(stage)) as staged_db:
            staged_db.execute("DELETE FROM paired_devices")
            staged_db.commit()
        _validate_backup_database(stage)

        # Keep a restorable encrypted current-state archive before replacing live data.
        # The re-entrant database lock prevents VICE writes racing the snapshot/swap.
        from .encrypted_backup import create_encrypted_backup
        with database.database_exclusive():
            pre_restore_backup = create_encrypted_backup(None, pre_restore_passphrase)
            shutil.copy2(live_db, rollback)
            os.replace(stage, live_db)
            replacement_done = True
            try:
                # Adds newer additive tables where possible; it does not overwrite records.
                database.initialize()
            except Exception:
                try:
                    os.replace(rollback, live_db)
                except Exception as rollback_error:
                    raise RuntimeError(
                        f"Restore failed; encrypted rollback file was preserved at {rollback}."
                    ) from rollback_error
                try:
                    database.initialize()
                except Exception as rollback_init_error:
                    raise RuntimeError(
                        "Restore failed; the original database file was restored, but VICE could not reinitialize it."
                    ) from rollback_init_error
                raise
            rollback.unlink(missing_ok=True)
        return {
            "restored_from": str(archive_path),
            "pre_restore_backup": str(pre_restore_backup),
            "database": str(live_db),
            "config_restored": False,
            "paired_devices_restored": False,
        }
    finally:
        stage.unlink(missing_ok=True)
        # If replacement never happened, live data is untouched and the copy is disposable.
        # If replacement happened and rollback itself failed, preserve the recovery file.
        if rollback.exists() and not replacement_done:
            rollback.unlink(missing_ok=True)
