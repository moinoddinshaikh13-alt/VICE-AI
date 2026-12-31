"""Passphrase-encrypted VICE backup archives.

The archive payload is encrypted in memory with Scrypt + AES-256-GCM. Restore
validates decrypted database bytes in memory and, when the live database is
encrypted, builds an encrypted SQLCipher staging file before atomic replacement.
"""
from __future__ import annotations

import base64
import io
import json
import os
import sqlite3
import struct
import uuid
from contextlib import closing
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from .config import CONFIG_PATH, ROOT, database_path, database_encryption_enabled
from . import database
from .backup import _validate_backup_database_bytes, _validate_backup_database_connection

_MAGIC = b"VICEENC1"
_AAD = b"VICE-AI encrypted backup v1"
_N = 2**15
_R = 8
_P = 1
_SALT_LEN = 16
_NONCE_LEN = 12
_MAX_DB = 256 * 1024 * 1024
_MAX_ARCHIVE = _MAX_DB + 2 * 1024 * 1024
_MAX_HEADER = 4096


def _derive(passphrase: str, salt: bytes) -> bytes:
    if not isinstance(passphrase, str) or len(passphrase) < 12:
        raise ValueError("Backup passphrase must contain at least 12 characters.")
    if len(passphrase) > 1024:
        raise ValueError("Backup passphrase is too long.")
    return Scrypt(salt=salt, length=32, n=_N, r=_R, p=_P).derive(passphrase.encode("utf-8"))


def _pack(plaintext: bytes, passphrase: str) -> bytes:
    if len(plaintext) > _MAX_ARCHIVE:
        raise ValueError("Backup archive exceeds the supported size limit.")
    import secrets
    salt = secrets.token_bytes(_SALT_LEN)
    nonce = secrets.token_bytes(_NONCE_LEN)
    key = _derive(passphrase, salt)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, _AAD)
    header = json.dumps({
        "format": "vice-encrypted-backup-v1",
        "kdf": "scrypt", "n": _N, "r": _R, "p": _P,
        "salt": base64.b64encode(salt).decode("ascii"),
        "nonce": base64.b64encode(nonce).decode("ascii"),
    }, separators=(",", ":"), sort_keys=True).encode("utf-8")
    if len(header) > _MAX_HEADER:
        raise ValueError("Backup header is too large.")
    return _MAGIC + struct.pack(">I", len(header)) + header + ciphertext


def _unpack(path: Path, passphrase: str) -> bytes:
    size = path.stat().st_size
    if size <= len(_MAGIC) + 4 or size > _MAX_ARCHIVE + _MAX_HEADER + 64:
        raise ValueError("Encrypted backup is empty or outside the supported size limit.")
    raw = path.read_bytes()
    if not raw.startswith(_MAGIC):
        raise ValueError("File is not a supported VICE encrypted backup.")
    header_len = struct.unpack(">I", raw[len(_MAGIC):len(_MAGIC)+4])[0]
    if header_len <= 0 or header_len > _MAX_HEADER:
        raise ValueError("Encrypted backup header length is invalid.")
    header_start = len(_MAGIC) + 4
    header_end = header_start + header_len
    if header_end >= len(raw):
        raise ValueError("Encrypted backup is truncated.")
    try:
        header = json.loads(raw[header_start:header_end].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Encrypted backup header is malformed.") from exc
    expected = {"format", "kdf", "n", "r", "p", "salt", "nonce"}
    if not isinstance(header, dict) or set(header) != expected:
        raise ValueError("Encrypted backup header has an unsupported structure.")
    if header["format"] != "vice-encrypted-backup-v1" or header["kdf"] != "scrypt":
        raise ValueError("Unsupported encrypted backup format.")
    if (header["n"], header["r"], header["p"]) != (_N, _R, _P):
        raise ValueError("Encrypted backup uses unsupported KDF parameters.")
    try:
        salt = base64.b64decode(header["salt"], validate=True)
        nonce = base64.b64decode(header["nonce"], validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError("Encrypted backup contains invalid cryptographic fields.") from exc
    if len(salt) != _SALT_LEN or len(nonce) != _NONCE_LEN:
        raise ValueError("Encrypted backup cryptographic field lengths are invalid.")
    key = _derive(passphrase, salt)
    try:
        plaintext = AESGCM(key).decrypt(nonce, raw[header_end:], _AAD)
    except Exception as exc:
        raise ValueError("Backup authentication failed. Check the passphrase or file integrity.") from exc
    if len(plaintext) > _MAX_ARCHIVE:
        raise ValueError("Decrypted backup exceeds the supported size limit.")
    return plaintext


def _quote_identifier(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def _write_encrypted_restore_stage(
    db_bytes: bytes, stage: Path, key: bytes, *, remove_pairing: bool = True
) -> None:
    """Build a SQLCipher restore stage from an in-memory SQLite image.

    Decrypted backup database bytes are never written to a plaintext staging
    file when the current VICE database is encrypted.
    """
    from .sqlcipher_backend import connect_encrypted

    _validate_backup_database_bytes(db_bytes)
    if stage.exists() or stage.is_symlink():
        raise FileExistsError("Encrypted restore staging destination already exists.")
    stage.parent.mkdir(parents=True, exist_ok=True)

    source = sqlite3.connect(":memory:")
    encrypted_memory = None
    try:
        if not hasattr(source, "deserialize"):
            raise RuntimeError("This Python SQLite build cannot restore in-memory database images.")
        source.deserialize(db_bytes)
        source.execute("PRAGMA foreign_keys=OFF")
        if remove_pairing:
            for table in ("paired_devices", "request_nonces"):
                exists = source.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                    (table,),
                ).fetchone()
                if exists:
                    source.execute(f"DELETE FROM {_quote_identifier(table)}")
        source.commit()

        objects = source.execute(
            "SELECT type, name, sql FROM sqlite_master "
            "WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' "
            "ORDER BY CASE type WHEN 'table' THEN 0 WHEN 'index' THEN 1 ELSE 2 END, name"
        ).fetchall()
        tables = [(name, sql) for kind, name, sql in objects if kind == "table"]
        if not tables:
            raise ValueError("Encrypted restore snapshot contains no application tables.")

        encrypted_memory = connect_encrypted(":memory:", key)
        encrypted_memory.execute("PRAGMA foreign_keys=OFF")
        for _name, sql in tables:
            encrypted_memory.execute(sql)

        for name, sql in tables:
            table_id = _quote_identifier(name)
            info = source.execute(f"PRAGMA table_info({table_id})").fetchall()
            columns = [row[1] for row in info]
            if not columns:
                raise ValueError(f"Restore table {name!r} has no readable columns.")
            primary_keys = [row for row in info if int(row[5]) > 0]
            without_rowid = "WITHOUT ROWID" in sql.upper()
            integer_primary_key = (
                not without_rowid
                and len(primary_keys) == 1
                and str(primary_keys[0][2]).strip().upper() == "INTEGER"
            )
            hidden_rowid = None
            if not without_rowid and not integer_primary_key:
                column_names = {column.casefold() for column in columns}
                hidden_rowid = next(
                    (candidate for candidate in ("rowid", "_rowid_", "oid")
                     if candidate not in column_names),
                    None,
                )
                if hidden_rowid is None:
                    raise ValueError(
                        f"Encrypted restore cannot preserve row identifiers for table {name!r}."
                    )
            selected_columns = ([hidden_rowid] if hidden_rowid else []) + columns
            quoted_columns = ", ".join(_quote_identifier(column) for column in selected_columns)
            placeholders = ", ".join("?" for _ in selected_columns)
            cursor = source.execute(
                f"SELECT {quoted_columns} FROM {table_id}"
            )
            try:
                insert_sql = (
                    f"INSERT INTO {table_id} ({quoted_columns}) VALUES ({placeholders})"
                )
                while True:
                    rows = cursor.fetchmany(500)
                    if not rows:
                        break
                    encrypted_memory.executemany(insert_sql, rows)
            finally:
                cursor.close()

        sequence_exists = source.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'"
        ).fetchone()
        if sequence_exists:
            for table_name, sequence in source.execute(
                "SELECT name, seq FROM sqlite_sequence"
            ).fetchall():
                updated = encrypted_memory.execute(
                    "UPDATE sqlite_sequence SET seq=? WHERE name=?",
                    (sequence, table_name),
                )
                if updated.rowcount == 0:
                    encrypted_memory.execute(
                        "INSERT INTO sqlite_sequence(name, seq) VALUES(?, ?)",
                        (table_name, sequence),
                    )

        for kind, name, sql in objects:
            if kind == "index":
                encrypted_memory.execute(sql)

        encrypted_memory.execute(
            f"PRAGMA user_version={int(source.execute('PRAGMA user_version').fetchone()[0])}"
        )
        encrypted_memory.execute(
            f"PRAGMA application_id={int(source.execute('PRAGMA application_id').fetchone()[0])}"
        )
        encrypted_memory.commit()
        encrypted_memory.execute("PRAGMA foreign_keys=ON")
        if encrypted_memory.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Encrypted in-memory restore snapshot failed integrity validation.")

        source_counts = {}
        for name, _sql in tables:
            table_id = _quote_identifier(name)
            source_counts[name] = int(
                source.execute(f"SELECT COUNT(*) FROM {table_id}").fetchone()[0]
            )
            restored_count = int(
                encrypted_memory.execute(f"SELECT COUNT(*) FROM {table_id}").fetchone()[0]
            )
            if restored_count != source_counts[name]:
                raise ValueError(f"Encrypted restore row count mismatch for table {name!r}.")

        stage_text = str(stage.resolve()).replace("'", "''")
        encrypted_memory.execute(
            f'''ATTACH DATABASE '{stage_text}' AS encrypted KEY "x'{key.hex()}'"'''
        )
        encrypted_memory.execute("PRAGMA encrypted.cipher_compatibility = 4")
        encrypted_memory.execute("SELECT sqlcipher_export('encrypted')").fetchone()
        encrypted_memory.execute("DETACH DATABASE encrypted")

        verify = connect_encrypted(stage, key)
        try:
            integrity = verify.execute("PRAGMA quick_check").fetchone()
            if not integrity or integrity[0] != "ok":
                raise ValueError("Encrypted restore stage failed SQLCipher integrity validation.")
            for name, expected in source_counts.items():
                actual = int(
                    verify.execute(f"SELECT COUNT(*) FROM {_quote_identifier(name)}").fetchone()[0]
                )
                if actual != expected:
                    raise ValueError(f"Encrypted restore stage row count mismatch for table {name!r}.")
        finally:
            verify.close()
    except Exception:
        stage.unlink(missing_ok=True)
        raise
    finally:
        if encrypted_memory is not None:
            encrypted_memory.close()
        source.close()
        Path(str(stage) + "-wal").unlink(missing_ok=True)
        Path(str(stage) + "-shm").unlink(missing_ok=True)


def _replace_plaintext_database_from_bytes(
    db_bytes: bytes,
    live_db: Path,
    *,
    remove_pairing: bool = True,
) -> None:
    """Replace a plaintext live DB from an in-memory image without a plaintext stage file."""
    with closing(sqlite3.connect(":memory:")) as source:
        if not hasattr(source, "deserialize"):
            raise RuntimeError("This Python SQLite build cannot restore an in-memory database image.")
        source.deserialize(db_bytes)
        source.execute("PRAGMA foreign_keys=OFF")
        if remove_pairing:
            tables = {
                row[0] for row in source.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            for table in ("paired_devices", "request_nonces"):
                if table in tables:
                    source.execute(f"DELETE FROM {_quote_identifier(table)}")
        source.commit()
        _validate_backup_database_connection(source)
        with closing(sqlite3.connect(live_db)) as target:
            source.backup(target)
            target.commit()


def _restore_database_from_encrypted_pre_restore(
    backup_path: Path,
    passphrase: str,
    live_db: Path,
    encrypted_live_database: bool,
) -> None:
    """Restore the live DB from its encrypted pre-restore archive without a plaintext rollback file.

    The caller must hold database.database_exclusive(). For a plaintext live DB,
    SQLite's online backup API writes from an in-memory image directly to the live
    file. For an encrypted live DB, a SQLCipher-encrypted stage is atomically
    published. The encrypted archive remains available if recovery itself fails.
    """
    payload = _unpack(Path(backup_path), passphrase)
    with zipfile.ZipFile(io.BytesIO(payload), "r") as archive:
        names = set(archive.namelist())
        if names != {"backup.json", "vice.db", "config.json"}:
            raise ValueError("Encrypted pre-restore archive has unexpected or missing entries.")
        db_bytes = archive.read("vice.db")
    if not db_bytes or len(db_bytes) > _MAX_DB:
        raise ValueError("Encrypted pre-restore database image is outside the supported size limit.")
    _validate_backup_database_bytes(db_bytes)

    if encrypted_live_database:
        from .key_store import load_existing_master_key
        rollback_stage = live_db.with_name(
            live_db.name + f".encrypted-rollback-{uuid.uuid4().hex}.tmp"
        )
        try:
            _write_encrypted_restore_stage(
                db_bytes, rollback_stage, load_existing_master_key(), remove_pairing=False
            )
            os.replace(rollback_stage, live_db)
        finally:
            rollback_stage.unlink(missing_ok=True)
    else:
        _replace_plaintext_database_from_bytes(db_bytes, live_db, remove_pairing=False)

    database.initialize()


def _serialize_attached_sqlcipher_database(source, schema: str = "plaintext") -> bytes:
    """Copy an attached SQLCipher export into a standard SQLite memory DB.

    sqlcipher3 0.6.5 exposes neither Connection.serialize() nor backup() /
    iterdump(). This copies schema and rows through the driver's SQL interface
    into a standard SQLite in-memory connection, without creating a plaintext
    file. Unsupported virtual tables fail closed.
    """
    schema_id = _quote_identifier(schema)
    objects = source.execute(
        f"SELECT type, name, sql FROM {schema_id}.sqlite_master "
        "WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' "
        "ORDER BY CASE type WHEN 'table' THEN 0 WHEN 'index' THEN 1 "
        "WHEN 'view' THEN 2 WHEN 'trigger' THEN 3 ELSE 4 END, name"
    ).fetchall()
    tables = [(name, sql) for kind, name, sql in objects if kind == "table"]
    if not tables:
        raise ValueError("SQLCipher backup snapshot contains no application tables.")
    for name, sql in tables:
        if "CREATE VIRTUAL TABLE" in sql.upper():
            raise ValueError(f"SQLCipher backup does not support virtual table {name!r}.")

    user_version = int(source.execute(f"PRAGMA {schema}.user_version").fetchone()[0])
    application_id = int(source.execute(f"PRAGMA {schema}.application_id").fetchone()[0])

    with closing(sqlite3.connect(":memory:")) as snapshot:
        snapshot.execute("PRAGMA foreign_keys=OFF")
        snapshot.execute("BEGIN")
        for name, sql in tables:
            snapshot.execute(sql)

        for name, sql in tables:
            table_id = _quote_identifier(name)
            info = source.execute(
                f"PRAGMA {schema}.table_info({table_id})"
            ).fetchall()
            columns = [row[1] for row in info]
            if not columns:
                raise ValueError(f"SQLCipher backup table {name!r} has no readable columns.")

            primary_keys = [row for row in info if int(row[5]) > 0]
            without_rowid = "WITHOUT ROWID" in sql.upper()
            integer_primary_key = (
                not without_rowid
                and len(primary_keys) == 1
                and str(primary_keys[0][2]).strip().upper() == "INTEGER"
            )
            hidden_rowid = None
            if not without_rowid and not integer_primary_key:
                column_names = {column.casefold() for column in columns}
                hidden_rowid = next(
                    (candidate for candidate in ("rowid", "_rowid_", "oid")
                     if candidate not in column_names),
                    None,
                )
                if hidden_rowid is None:
                    raise ValueError(
                        f"SQLCipher backup cannot safely preserve the row identifier for table {name!r}."
                    )

            selected_columns = ([hidden_rowid] if hidden_rowid else []) + columns
            quoted_columns = ", ".join(_quote_identifier(column) for column in selected_columns)
            placeholders = ", ".join("?" for _ in selected_columns)
            select_sql = (
                f"SELECT {quoted_columns} FROM {schema_id}.{table_id}"
            )
            insert_sql = (
                f"INSERT INTO {table_id} ({quoted_columns}) VALUES ({placeholders})"
            )
            cursor = source.execute(select_sql)
            try:
                while True:
                    rows = cursor.fetchmany(500)
                    if not rows:
                        break
                    snapshot.executemany(insert_sql, rows)
            finally:
                cursor.close()

        sequence_exists = source.execute(
            f"SELECT 1 FROM {schema_id}.sqlite_master "
            "WHERE type='table' AND name='sqlite_sequence'"
        ).fetchone()
        if sequence_exists:
            sequence_rows = source.execute(
                f"SELECT name, seq FROM {schema_id}.sqlite_sequence"
            ).fetchall()
            for table_name, sequence in sequence_rows:
                updated = snapshot.execute(
                    "UPDATE sqlite_sequence SET seq=? WHERE name=?",
                    (sequence, table_name),
                )
                if updated.rowcount == 0:
                    snapshot.execute(
                        "INSERT INTO sqlite_sequence(name, seq) VALUES(?, ?)",
                        (table_name, sequence),
                    )

        for kind in ("index", "view", "trigger"):
            for object_type, _name, sql in objects:
                if object_type == kind:
                    snapshot.execute(sql)

        snapshot.execute(f"PRAGMA user_version={user_version}")
        snapshot.execute(f"PRAGMA application_id={application_id}")
        snapshot.commit()
        snapshot.execute("PRAGMA foreign_keys=ON")
        violations = snapshot.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise ValueError("SQLCipher in-memory backup contains foreign-key violations.")

        for name, _sql in tables:
            table_id = _quote_identifier(name)
            source_count = int(source.execute(
                f"SELECT COUNT(*) FROM {schema_id}.{table_id}"
            ).fetchone()[0])
            copied_count = int(snapshot.execute(
                f"SELECT COUNT(*) FROM {table_id}"
            ).fetchone()[0])
            if copied_count != source_count:
                raise ValueError(
                    f"SQLCipher in-memory backup row count mismatch for table {name!r}."
                )

        data = snapshot.serialize()
    if not data or len(data) > _MAX_DB:
        raise ValueError("SQLCipher in-memory snapshot exceeds the supported database size limit.")
    return data


def create_encrypted_backup(
    destination, passphrase: str, *, _include_pairing_for_recovery: bool = False
) -> Path:
    """Create an encrypted archive; never overwrite an existing destination."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    unique_suffix = uuid.uuid4().hex[:8]
    target = Path(destination) if destination else ROOT / "backups" / f"vice-encrypted-{stamp}-{unique_suffix}.vicebackup"
    target = target.expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    db_path = database_path()
    if not db_path.is_file():
        raise FileNotFoundError("VICE database does not exist yet.")
    if not CONFIG_PATH.is_file():
        raise FileNotFoundError("VICE configuration file does not exist.")
    # Snapshot against VICE's transaction lock. Plaintext bytes stay in memory;
    # the published archive is always Scrypt + AES-256-GCM encrypted.
    with database.database_exclusive():
        if database_encryption_enabled():
            from .key_store import load_existing_master_key
            from .sqlcipher_backend import connect_encrypted
            with closing(connect_encrypted(db_path, load_existing_master_key())) as source:
                source.execute("ATTACH DATABASE ':memory:' AS plaintext KEY ''")
                source.execute("SELECT sqlcipher_export('plaintext')").fetchone()
                plaintext_tables = {
                    row[0] for row in source.execute(
                        "SELECT name FROM plaintext.sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                if not _include_pairing_for_recovery:
                    for table in ("paired_devices", "request_nonces"):
                        if table in plaintext_tables:
                            source.execute(f"DELETE FROM plaintext.\"{table}\"")
                source.commit()
                if hasattr(source, "serialize"):
                    # Prefer native in-memory serialization when the driver exposes it.
                    db_bytes = source.serialize(name="plaintext")
                else:
                    db_bytes = _serialize_attached_sqlcipher_database(source, "plaintext")
                source.execute("DETACH DATABASE plaintext")
        else:
            with closing(sqlite3.connect(db_path)) as source, closing(sqlite3.connect(":memory:")) as snapshot:
                source.backup(snapshot)
                existing = {row[0] for row in snapshot.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if not _include_pairing_for_recovery:
                    for table in ("paired_devices", "request_nonces"):
                        if table in existing:
                            snapshot.execute(f"DELETE FROM {table}")
                snapshot.commit()
                if not hasattr(snapshot, "serialize"):
                    raise RuntimeError("This Python SQLite build does not support in-memory database serialization.")
                db_bytes = snapshot.serialize()
    if not db_bytes or len(db_bytes) > _MAX_DB:
        raise ValueError("VICE database exceeds the supported encrypted backup size limit.")
    memory_zip = io.BytesIO()
    metadata = {
        "format": "vice-backup-v2",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "database": "vice.db",
        "config": "config.json",
        "security_note": (
            "Encrypted internal recovery archive including pairing state."
            if _include_pairing_for_recovery
            else "Encrypted archive. Paired-device records and request nonces are excluded."
        )
    }
    with zipfile.ZipFile(memory_zip, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("vice.db", db_bytes)
        archive.write(CONFIG_PATH, "config.json")
        archive.writestr("backup.json", json.dumps(metadata, indent=2))
    encrypted = _pack(memory_zip.getvalue(), passphrase)
    try:
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise FileExistsError("Backup destination already exists. VICE will not overwrite backups.")
    with os.fdopen(fd, "wb") as stream:
        stream.write(encrypted)
        stream.flush()
        os.fsync(stream.fileno())
    return target


def list_encrypted_backups():
    folder = ROOT / "backups"
    if not folder.exists():
        return []
    return sorted(
        (p for p in folder.glob("*.vicebackup") if p.is_file()),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )


def inspect_encrypted_backup(path_text):
    path = Path(path_text).expanduser().resolve()
    if not path.is_file() or path.suffix.lower() != ".vicebackup":
        raise ValueError("Select an existing .vicebackup file.")
    size = path.stat().st_size
    if size <= len(_MAGIC) + 4 or size > _MAX_ARCHIVE + _MAX_HEADER + 64:
        raise ValueError("Encrypted backup size is invalid.")
    raw = path.read_bytes()
    if not raw.startswith(_MAGIC):
        raise ValueError("File is not a supported VICE encrypted backup.")
    header_len = struct.unpack(">I", raw[len(_MAGIC):len(_MAGIC)+4])[0]
    if header_len <= 0 or header_len > _MAX_HEADER:
        raise ValueError("Encrypted backup header length is invalid.")
    try:
        header = json.loads(raw[len(_MAGIC)+4:len(_MAGIC)+4+header_len].decode("utf-8"))
    except Exception as exc:
        raise ValueError("Encrypted backup header is malformed.") from exc
    if header.get("format") != "vice-encrypted-backup-v1":
        raise ValueError("Unsupported encrypted backup format.")
    return {"path": str(path), "size_bytes": size, "encrypted": True, "kdf": header.get("kdf")}


def restore_encrypted_backup(path_text, passphrase: str):
    """Restore encrypted archive with encrypted pre-restore backup and rollback."""
    path = Path(path_text).expanduser().resolve()
    plaintext = _unpack(path, passphrase)
    live_db = database_path().expanduser().resolve()
    if not live_db.is_file():
        raise FileNotFoundError("Current VICE database is missing; start VICE before restoring.")
    live_db.parent.mkdir(parents=True, exist_ok=True)
    encrypted_live_database = database_encryption_enabled()
    stage = (
        live_db.with_name(live_db.name + ".encrypted-restore-stage.tmp")
        if encrypted_live_database else None
    )
    if stage is not None and stage.exists():
        raise FileExistsError("Previous encrypted restore staging file exists. Resolve it before retrying.")
    try:
        with zipfile.ZipFile(io.BytesIO(plaintext), "r") as archive:
            infos = archive.infolist()
            names = [item.filename for item in infos]
            if len(names) != len(set(names)) or set(names) != {"backup.json", "vice.db", "config.json"}:
                raise ValueError("Encrypted backup has duplicate, unexpected or missing entries.")
            if any(name.startswith(("/", "\\\\")) or ".." in Path(name).parts for name in names):
                raise ValueError("Encrypted backup contains an unsafe path.")
            if archive.getinfo("vice.db").file_size <= 0 or archive.getinfo("vice.db").file_size > _MAX_DB:
                raise ValueError("Backup database size is outside the supported limit.")
            if archive.getinfo("config.json").file_size > 1_000_000 or archive.getinfo("backup.json").file_size > 64_000:
                raise ValueError("Backup metadata/configuration exceeds the supported size limit.")
            config = json.loads(archive.read("config.json").decode("utf-8"))
            if not isinstance(config, dict) or not all(k in config for k in ("ollama_base_url", "model", "system_prompt", "search_roots")):
                raise ValueError("Backup configuration is malformed.")
            metadata = json.loads(archive.read("backup.json").decode("utf-8"))
            if metadata.get("format") != "vice-backup-v2":
                raise ValueError("Unsupported encrypted VICE backup payload.")
            db_bytes = archive.read("vice.db")
        if len(db_bytes) > _MAX_DB:
            raise ValueError("Backup database exceeds the supported limit.")
        if encrypted_live_database:
            from .key_store import load_existing_master_key
            _write_encrypted_restore_stage(
                db_bytes, stage, load_existing_master_key()
            )
        else:
            _validate_backup_database_bytes(db_bytes)

        # Hold the re-entrant database lock across the encrypted pre-restore
        # snapshot and restore publication so concurrent VICE writes cannot race restore.
        with database.database_exclusive():
            pre_restore = create_encrypted_backup(
                ROOT / "recovery" / f"vice-restore-recovery-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f')}.vicebackup",
                passphrase,
                _include_pairing_for_recovery=True,
            )
            try:
                if encrypted_live_database:
                    os.replace(stage, live_db)
                else:
                    _replace_plaintext_database_from_bytes(
                        db_bytes, live_db, remove_pairing=True
                    )
                database.initialize()
            except Exception as restore_error:
                try:
                    _restore_database_from_encrypted_pre_restore(
                        pre_restore, passphrase, live_db, encrypted_live_database
                    )
                except Exception as rollback_error:
                    raise RuntimeError(
                        f"Encrypted restore failed; the encrypted pre-restore backup remains at {pre_restore}."
                    ) from rollback_error
                raise restore_error
        return {
            "restored_from": str(path),
            "pre_restore_backup": str(pre_restore),
            "database": str(live_db),
            "config_restored": False,
            "paired_devices_restored": False,
        }
    finally:
        if stage is not None:
            stage.unlink(missing_ok=True)
