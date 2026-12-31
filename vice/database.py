import sqlite3
import os
import json
import threading
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from .config import database_path, database_encryption_enabled
from .windows_acl import secure_current_user_acl

_DATABASE_LOCK = threading.RLock()
_DATABASE_ACL_PATHS = set()


def database_exclusive():
    """Serialize database maintenance against VICE's normal DB transactions."""
    return _DATABASE_LOCK


def _secure_database_storage_acl(target_path):
    """Harden VICE's dedicated database directory once, including existing sidecars."""
    if os.name != "nt" or str(target_path) == ":memory:":
        return

    target_path = target_path if isinstance(target_path, Path) else Path(target_path)
    cache_key = os.path.normcase(os.path.abspath(str(target_path)))
    with _DATABASE_LOCK:
        if cache_key in _DATABASE_ACL_PATHS:
            return

        managed_path = database_path()
        managed_path = managed_path if isinstance(managed_path, Path) else Path(managed_path)
        managed_parent = managed_path.parent
        if target_path.parent.resolve(strict=False) != managed_parent.resolve(strict=False):
            # Never change ACLs on an arbitrary caller-supplied folder that may also
            # contain unrelated user files.
            return

        target_path.parent.mkdir(parents=True, exist_ok=True)
        secure_current_user_acl(target_path.parent, is_directory=True)

        # Existing database and journal files may have ACLs that predate the
        # protected parent directory. Secure each one before SQLite opens it.
        candidates = (
            target_path,
            target_path.with_name(target_path.name + "-wal"),
            target_path.with_name(target_path.name + "-shm"),
            target_path.with_name(target_path.name + "-journal"),
        )
        for candidate in candidates:
            if candidate.is_symlink() or candidate.exists():
                secure_current_user_acl(candidate, is_directory=False)

        # New database and sidecar files inherit the protected directory ACL.
        # Cache only after every existing file has been secured successfully.
        _DATABASE_ACL_PATHS.add(cache_key)


def connect_database(path=None):
    """Open VICE's configured database using SQLCipher only when explicitly enabled."""
    target = path or database_path()
    is_memory_database = str(target) == ":memory:"
    target_path = None if is_memory_database else (
        path if isinstance(path, Path)
        else target if isinstance(target, Path)
        else Path(target)
    )
    if os.name == "nt" and not is_memory_database:
        # The database, WAL, shared-memory and rollback-journal files can contain
        # private conversations and paired-device state. Avoid spawning icacls
        # on every transaction: the per-process path cache hardens them once.
        _secure_database_storage_acl(target_path)
    if database_encryption_enabled():
        if os.name == "nt" and not is_memory_database:
            from .key_store import default_key_path
            key_file = default_key_path()
            rotation_journal = key_file.with_name(key_file.name + ".rotation.json")
            if rotation_journal.exists():
                from .key_rotation import recover_pending_key_rotation
                recover_pending_key_rotation(target, key_file)
        from .key_store import load_existing_master_key
        from .sqlcipher_backend import connect_encrypted
        return connect_encrypted(target, load_existing_master_key())
    if not is_memory_database and target_path.is_file():
        with target_path.open("rb") as stream:
            header = stream.read(16)
        if header != b"SQLite format 3\x00":
            raise RuntimeError(
                "The VICE database does not look like plaintext SQLite, but database_encryption_enabled is false. "
                "Set it to true only if you have the matching SQLCipher key."
            )
    return sqlite3.connect(target)


@contextmanager
def _db():
    with _DATABASE_LOCK:
        conn = connect_database()
        try:
            conn.execute("PRAGMA foreign_keys=ON")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

def initialize():
    with _db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL CHECK(role IN ('user','assistant','system')),
            content TEXT NOT NULL,
            created_at TEXT NOT NULL,
            conversation_id INTEGER REFERENCES conversations(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS conversation_summaries (
            conversation_id INTEGER PRIMARY KEY REFERENCES conversations(id) ON DELETE CASCADE,
            summary TEXT NOT NULL CHECK(length(summary) BETWEEN 1 AND 3500),
            covered_count INTEGER NOT NULL CHECK(covered_count BETWEEN 1 AND 1000000),
            prefix_digest TEXT NOT NULL CHECK(length(prefix_digest) = 64),
            user_edited INTEGER NOT NULL DEFAULT 0 CHECK(user_edited IN (0,1)),
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS conversation_action_state (
            conversation_id INTEGER PRIMARY KEY REFERENCES conversations(id) ON DELETE CASCADE,
            state_json TEXT NOT NULL CHECK(length(state_json) BETWEEN 2 AND 16000),
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS audit_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action_id TEXT NOT NULL,
            event TEXT NOT NULL,
            details TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS paired_devices (
            device_id TEXT PRIMARY KEY,
            device_name TEXT NOT NULL,
            token_hash TEXT NOT NULL,
            created_at TEXT NOT NULL,
            last_seen_at TEXT,
            revoked_at TEXT,
            step_up_public_key TEXT
        );
        CREATE TABLE IF NOT EXISTS request_nonces (
            device_id TEXT NOT NULL,
            nonce TEXT NOT NULL,
            seen_at INTEGER NOT NULL,
            PRIMARY KEY(device_id, nonce)
        );
        CREATE INDEX IF NOT EXISTS idx_request_nonces_seen_at ON request_nonces(seen_at);
        CREATE TABLE IF NOT EXISTS user_memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL CHECK(category IN ('note','preference','project','goal')),
            content TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL,
            due_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','delivered','cancelled')),
            created_at TEXT NOT NULL,
            delivered_at TEXT
        );
        CREATE TABLE IF NOT EXISTS recurring_reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL,
            next_due_at TEXT NOT NULL,
            interval_minutes INTEGER NOT NULL CHECK(interval_minutes BETWEEN 1 AND 525600),
            status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','cancelled')),
            created_at TEXT NOT NULL,
            last_delivered_at TEXT
        );
        CREATE TABLE IF NOT EXISTS battery_samples (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sampled_at TEXT NOT NULL,
            percent REAL NOT NULL CHECK(percent >= 0 AND percent <= 100),
            power_plugged INTEGER NOT NULL CHECK(power_plugged IN (0,1))
        );
        CREATE INDEX IF NOT EXISTS idx_battery_samples_sampled_at ON battery_samples(sampled_at);
        CREATE TABLE IF NOT EXISTS task_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            description TEXT NOT NULL,
            source TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('running','completed','failed','cancelled','needs_attention')),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            summary TEXT NOT NULL DEFAULT '',
            max_steps INTEGER NOT NULL DEFAULT 8
        );
        CREATE TABLE IF NOT EXISTS task_steps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER NOT NULL REFERENCES task_runs(id) ON DELETE CASCADE,
            operation TEXT NOT NULL,
            target_summary TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('proposed','approved','completed','rejected','failed','cancelled','verification_failed')),
            result_summary TEXT NOT NULL DEFAULT '',
            error TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS workflow_definitions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 100),
            description TEXT NOT NULL CHECK(length(description) BETWEEN 1 AND 500),
            definition_json TEXT NOT NULL,
            schedule_type TEXT NOT NULL DEFAULT 'manual' CHECK(schedule_type IN ('manual','once','interval')),
            next_run_at TEXT,
            interval_minutes INTEGER,
            enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
            pending_approval INTEGER NOT NULL DEFAULT 0 CHECK(pending_approval IN (0,1)),
            last_run_at TEXT,
            last_run_id INTEGER REFERENCES task_runs(id) ON DELETE SET NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            CHECK(interval_minutes IS NULL OR interval_minutes BETWEEN 1 AND 525600)
        );
        CREATE INDEX IF NOT EXISTS idx_workflow_definitions_due
            ON workflow_definitions(enabled, pending_approval, next_run_at);
        CREATE TABLE IF NOT EXISTS notifications (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 120),
            message TEXT NOT NULL CHECK(length(message) BETWEEN 1 AND 2000),
            severity TEXT NOT NULL CHECK(severity IN ('success','warning','error','info')),
            source TEXT NOT NULL CHECK(length(source) BETWEEN 1 AND 80),
            created_at TEXT NOT NULL,
            read_at TEXT,
            toast_dismissed_at TEXT,
            dismissed_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_notifications_history
            ON notifications(dismissed_at, created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_notifications_pending_toast
            ON notifications(dismissed_at, toast_dismissed_at, created_at);
        CREATE TABLE IF NOT EXISTS vice_byok_usage (
            id TEXT PRIMARY KEY,
            provider_id TEXT NOT NULL,
            model_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            input_tokens INTEGER NOT NULL,
            output_token_limit INTEGER NOT NULL,
            reserved_microusd INTEGER NOT NULL,
            actual_microusd INTEGER,
            input_tokens_actual INTEGER,
            output_tokens_actual INTEGER,
            status TEXT NOT NULL CHECK(status IN ('reserved','settled','ambiguous')),
            provider_request_id TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_vice_byok_usage_created
            ON vice_byok_usage(created_at DESC);
        """)
        paired_columns = {row[1] for row in db.execute("PRAGMA table_info(paired_devices)").fetchall()}
        if "step_up_public_key" not in paired_columns:
            db.execute("ALTER TABLE paired_devices ADD COLUMN step_up_public_key TEXT")
        summary_columns = {row[1] for row in db.execute("PRAGMA table_info(conversation_summaries)").fetchall()}
        if "user_edited" not in summary_columns:
            db.execute("ALTER TABLE conversation_summaries ADD COLUMN user_edited INTEGER NOT NULL DEFAULT 0 CHECK(user_edited IN (0,1))")
        recurring_columns = {row[1] for row in db.execute("PRAGMA table_info(recurring_reminders)").fetchall()}
        if "paused_at" not in recurring_columns:
            db.execute("ALTER TABLE recurring_reminders ADD COLUMN paused_at TEXT")
        columns = {row[1] for row in db.execute("PRAGMA table_info(messages)").fetchall()}
        if "conversation_id" not in columns:
            db.execute("ALTER TABLE messages ADD COLUMN conversation_id INTEGER REFERENCES conversations(id) ON DELETE CASCADE")
        existing = db.execute("SELECT id FROM conversations ORDER BY id LIMIT 1").fetchone()
        if existing is None:
            now = datetime.now(timezone.utc).isoformat()
            old_messages = int(db.execute("SELECT COUNT(*) FROM messages").fetchone()[0])
            title = "Previous conversations" if old_messages else "New chat"
            cursor = db.execute(
                "INSERT INTO conversations(title,created_at,updated_at) VALUES(?,?,?)",
                (title, now, now),
            )
            existing_id = cursor.lastrowid
            db.execute("UPDATE messages SET conversation_id=? WHERE conversation_id IS NULL", (existing_id,))
        else:
            existing_id = existing[0]
            db.execute("UPDATE messages SET conversation_id=? WHERE conversation_id IS NULL", (existing_id,))


def create_conversation(title="New chat"):
    title = str(title or "New chat").strip()[:100] or "New chat"
    now = datetime.now(timezone.utc).isoformat()
    with _db() as db:
        cursor = db.execute(
            "INSERT INTO conversations(title,created_at,updated_at) VALUES(?,?,?)",
            (title, now, now),
        )
        return int(cursor.lastrowid)


def list_conversations():
    with _db() as db:
        rows = db.execute(
            "SELECT c.id,c.title,c.created_at,c.updated_at,COUNT(m.id) "
            "FROM conversations c LEFT JOIN messages m ON m.conversation_id=c.id "
            "GROUP BY c.id ORDER BY c.updated_at DESC,c.id DESC"
        ).fetchall()
    conversations = []
    for row in rows:
        conversation_id = int(row[0])
        title = str(row[1])
        message_count = int(row[4])
        # Keep the persisted title unchanged so the first user message can still
        # become the automatic title. Only the empty-chat label is disambiguated.
        display_title = (
            f"New chat #{conversation_id}"
            if title == "New chat" and message_count == 0
            else title
        )
        conversations.append({
            "id": conversation_id,
            "title": title,
            "display_title": display_title,
            "created_at": row[2],
            "updated_at": row[3],
            "message_count": message_count,
        })
    return conversations


def search_conversations(query, limit=10):
    """Search local conversation titles and message text; return bounded snippets."""
    query = str(query or "").strip()
    if not query or len(query) > 120 or any(ord(char) < 32 for char in query):
        return []
    limit = max(1, min(int(limit), 20))
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    pattern = f"%{escaped}%"
    with _db() as db:
        rows = db.execute(
            "SELECT c.id,c.title,c.updated_at,"
            "COALESCE((SELECT m.content FROM messages m "
            "WHERE m.conversation_id=c.id AND lower(m.content) LIKE lower(?) ESCAPE char(92) "
            "ORDER BY m.id DESC LIMIT 1),'') "
            "FROM conversations c "
            "WHERE lower(c.title) LIKE lower(?) ESCAPE char(92) "
            "OR EXISTS(SELECT 1 FROM messages m WHERE m.conversation_id=c.id "
            "AND lower(m.content) LIKE lower(?) ESCAPE char(92)) "
            "ORDER BY c.updated_at DESC,c.id DESC LIMIT ?",
            (pattern, pattern, pattern, limit),
        ).fetchall()
    needle = query.casefold()
    results = []
    for conversation_id, title, updated_at, content in rows:
        content = str(content or "")
        if content:
            index = content.casefold().find(needle)
            start = max(0, index - 70) if index >= 0 else 0
            snippet = " ".join(content[start:start + 220].split())
            if start:
                snippet = "…" + snippet
            if index >= 0 and start + 220 < len(content):
                snippet += "…"
        else:
            snippet = "Matched conversation title."
        results.append({
            "id": int(conversation_id),
            "title": str(title or "Untitled chat")[:100],
            "updated_at": str(updated_at or ""),
            "snippet": snippet[:220],
        })
    return results


def rename_conversation(conversation_id, title):
    title = str(title or "").strip()
    if not title or len(title) > 100:
        raise ValueError("Chat title must contain 1 to 100 characters.")
    with _db() as db:
        cursor = db.execute(
            "UPDATE conversations SET title=?,updated_at=? WHERE id=?",
            (title, datetime.now(timezone.utc).isoformat(), int(conversation_id)),
        )
        return cursor.rowcount == 1


def delete_conversation(conversation_id):
    with _db() as db:
        cursor = db.execute("DELETE FROM conversations WHERE id=?", (int(conversation_id),))
        return cursor.rowcount == 1


def get_or_create_conversation():
    with _db() as db:
        row = db.execute("SELECT id FROM conversations ORDER BY updated_at DESC,id DESC LIMIT 1").fetchone()
        if row:
            return int(row[0])
        now = datetime.now(timezone.utc).isoformat()
        cursor = db.execute(
            "INSERT INTO conversations(title,created_at,updated_at) VALUES(?,?,?)",
            ("New chat", now, now),
        )
        return int(cursor.lastrowid)


def add_message(role, content, conversation_id=None):
    now = datetime.now(timezone.utc).isoformat()
    with _db() as db:
        if conversation_id is None:
            row = db.execute("SELECT id FROM conversations ORDER BY updated_at DESC,id DESC LIMIT 1").fetchone()
            if row is None:
                cursor = db.execute(
                    "INSERT INTO conversations(title,created_at,updated_at) VALUES(?,?,?)",
                    ("New chat", now, now),
                )
                conversation_id = cursor.lastrowid
            else:
                conversation_id = row[0]
        db.execute(
            "INSERT INTO messages(role,content,created_at,conversation_id) VALUES(?,?,?,?)",
            (role, content, now, int(conversation_id))
        )
        db.execute("UPDATE conversations SET updated_at=? WHERE id=?", (now, int(conversation_id)))
        if role == "user":
            row = db.execute("SELECT title FROM conversations WHERE id=?", (int(conversation_id),)).fetchone()
            if row and row[0] == "New chat":
                title = " ".join(
                    str(content).strip().replace("\r", " ").replace("\n", " ").split()
                )[:48] or "New chat"
                db.execute("UPDATE conversations SET title=? WHERE id=?", (title, int(conversation_id)))


def get_conversation_summary(conversation_id):
    """Return the bounded local summary record for one chat, if present."""
    with _db() as db:
        row = db.execute(
            "SELECT summary,covered_count,prefix_digest,user_edited,updated_at "
            "FROM conversation_summaries WHERE conversation_id=?",
            (int(conversation_id),),
        ).fetchone()
    if row is None:
        return None
    return {
        "summary": str(row[0]),
        "covered_count": int(row[1]),
        "prefix_digest": str(row[2]),
        "user_edited": bool(row[3]),
        "updated_at": str(row[4]),
    }


def save_conversation_summary(conversation_id, *, summary, covered_count, prefix_digest, user_edited=False):
    """Persist a redacted, digest-bound summary for an existing conversation."""
    summary = str(summary or "").strip()
    digest = str(prefix_digest or "").lower()
    covered = int(covered_count)
    if not summary or len(summary) > 3500:
        raise ValueError("Conversation summary must contain 1 to 3500 characters.")
    if not 1 <= covered <= 1000000:
        raise ValueError("Conversation summary coverage is outside the supported range.")
    if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
        raise ValueError("Conversation summary digest must be a SHA-256 hex digest.")
    now = datetime.now(timezone.utc).isoformat()
    with _db() as db:
        db.execute(
            "INSERT INTO conversation_summaries(conversation_id,summary,covered_count,prefix_digest,user_edited,updated_at) "
            "VALUES(?,?,?,?,?,?) ON CONFLICT(conversation_id) DO UPDATE SET "
            "summary=excluded.summary,covered_count=excluded.covered_count,"
            "prefix_digest=excluded.prefix_digest,user_edited=excluded.user_edited,"
            "updated_at=excluded.updated_at",
            (int(conversation_id), summary, covered, digest, int(bool(user_edited)), now),
        )
    return True


def delete_conversation_summary(conversation_id):
    """Delete only the summary record; original conversation messages are untouched."""
    with _db() as db:
        cursor = db.execute(
            "DELETE FROM conversation_summaries WHERE conversation_id=?",
            (int(conversation_id),),
        )
        return cursor.rowcount == 1


def recent_messages(limit=30, conversation_id=None):
    with _db() as db:
        if conversation_id is None:
            rows = db.execute(
                "SELECT role,content FROM messages ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT role,content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT ?",
                (int(conversation_id), limit),
            ).fetchall()
    return [{"role": r, "content": c} for r, c in reversed(rows)]

def log_event(action_id, event, details):
    with _db() as db:
        db.execute(
            "INSERT INTO audit_events(action_id,event,details,created_at) VALUES(?,?,?,?)",
            (action_id, event, details, datetime.now(timezone.utc).isoformat())
        )


def list_audit_events(limit=50):
    """Return the newest local action-audit entries, with a strict display bound."""
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise ValueError("Audit limit must be an integer.")
    if not 1 <= limit <= 200:
        raise ValueError("Audit limit must be between 1 and 200.")
    with _db() as db:
        rows = db.execute(
            """SELECT id, action_id, event, details, created_at
               FROM audit_events ORDER BY id DESC LIMIT ?""",
            (limit,)
        ).fetchall()
    return [
        {"id": row[0], "action_id": row[1], "event": row[2],
         "details": row[3], "created_at": row[4]}
        for row in rows
    ]


def save_paired_device(device_id, device_name, token_hash, step_up_public_key=None):
    with _db() as db:
        db.execute(
            """INSERT INTO paired_devices(device_id,device_name,token_hash,created_at,step_up_public_key)
               VALUES(?,?,?,?,?)""",
            (device_id, device_name, token_hash, datetime.now(timezone.utc).isoformat(), step_up_public_key)
        )

def get_paired_device(device_id):
    with _db() as db:
        row = db.execute(
            "SELECT device_id,device_name,token_hash,revoked_at,step_up_public_key FROM paired_devices WHERE device_id=?",
            (device_id,)
        ).fetchone()
    if not row:
        return None
    return {
        "device_id": row[0], "device_name": row[1], "token_hash": row[2],
        "revoked_at": row[3], "step_up_public_key": row[4],
    }

def touch_paired_device(device_id):
    with _db() as db:
        db.execute(
            "UPDATE paired_devices SET last_seen_at=? WHERE device_id=? AND revoked_at IS NULL",
            (datetime.now(timezone.utc).isoformat(), device_id)
        )

def revoke_paired_device(device_id):
    with _db() as db:
        cur = db.execute(
            "UPDATE paired_devices SET revoked_at=? WHERE device_id=? AND revoked_at IS NULL",
            (datetime.now(timezone.utc).isoformat(), device_id)
        )
        return cur.rowcount > 0

def list_paired_devices():
    with _db() as db:
        rows = db.execute(
            "SELECT device_id,device_name,created_at,last_seen_at,revoked_at FROM paired_devices ORDER BY created_at DESC"
        ).fetchall()
    return [
        {"device_id": r[0], "device_name": r[1], "created_at": r[2],
         "last_seen_at": r[3], "revoked_at": r[4]}
        for r in rows
    ]



def import_user_data_records(memories, reminders):
    """Insert a fully validated user-data import in one all-or-nothing transaction."""
    now = datetime.now(timezone.utc).isoformat()
    imported = {"memories": 0, "reminders": 0}
    with _db() as db:
        for content, category in memories:
            db.execute(
                "INSERT INTO user_memories(category,content,created_at,updated_at) VALUES(?,?,?,?)",
                (category, content, now, now),
            )
            imported["memories"] += 1
        for content, due_at in reminders:
            db.execute(
                "INSERT INTO reminders(content,due_at,created_at) VALUES(?,?,?)",
                (content, due_at, now),
            )
            imported["reminders"] += 1
    return imported


def add_memory(content, category):
    now = datetime.now(timezone.utc).isoformat()
    with _db() as db:
        cur = db.execute("INSERT INTO user_memories(category,content,created_at,updated_at) VALUES(?,?,?,?)",
                         (category, content, now, now))
        return cur.lastrowid


def list_memories(category=None):
    with _db() as db:
        if category:
            rows = db.execute("SELECT id,category,content,created_at,updated_at FROM user_memories WHERE category=? ORDER BY id DESC", (category,)).fetchall()
        else:
            rows = db.execute("SELECT id,category,content,created_at,updated_at FROM user_memories ORDER BY id DESC").fetchall()
    return [{"id":r[0],"category":r[1],"content":r[2],"created_at":r[3],"updated_at":r[4]} for r in rows]



def update_memory(memory_id, content, category=None):
    """Update one explicitly selected saved memory without creating a duplicate."""
    text = str(content or "").strip()
    if not text or len(text) > 2000:
        raise ValueError("Memory must contain 1–2000 characters.")
    now = datetime.now(timezone.utc).isoformat()
    with _db() as db:
        if category is None:
            cursor = db.execute(
                "UPDATE user_memories SET content=?,updated_at=? WHERE id=?",
                (text, now, int(memory_id)),
            )
        else:
            kind = str(category).strip().lower()
            if kind not in {"note", "preference", "project", "goal"}:
                raise ValueError("Category must be note, preference, project, or goal.")
            cursor = db.execute(
                "UPDATE user_memories SET category=?,content=?,updated_at=? WHERE id=?",
                (kind, text, now, int(memory_id)),
            )
        return cursor.rowcount == 1


def delete_memory(memory_id):
    with _db() as db:
        cur = db.execute("DELETE FROM user_memories WHERE id=?", (int(memory_id),))
        return cur.rowcount > 0


def clear_memories():
    with _db() as db:
        cur = db.execute("DELETE FROM user_memories")
        return cur.rowcount


def add_reminder(content, due_at):
    now = datetime.now(timezone.utc).isoformat()
    with _db() as db:
        cur = db.execute("INSERT INTO reminders(content,due_at,created_at) VALUES(?,?,?)", (content,due_at,now))
        return cur.lastrowid


def list_reminders():
    with _db() as db:
        rows = db.execute("SELECT id,content,due_at,status,created_at,delivered_at FROM reminders ORDER BY due_at").fetchall()
    return [{"id":r[0],"content":r[1],"due_at":r[2],"status":r[3],"created_at":r[4],"delivered_at":r[5]} for r in rows]


def claim_due_reminders(now_iso):
    with _db() as db:
        rows = db.execute("SELECT id,content,due_at FROM reminders WHERE status='pending' AND due_at<=? ORDER BY due_at", (now_iso,)).fetchall()
        if rows:
            ids = [r[0] for r in rows]
            placeholders = ",".join("?" for _ in ids)
            delivered = datetime.now(timezone.utc).isoformat()
            db.execute(f"UPDATE reminders SET status='delivered',delivered_at=? WHERE id IN ({placeholders})", (delivered,*ids))
    return [{"id":r[0],"content":r[1],"due_at":r[2]} for r in rows]


def cancel_reminder(reminder_id):
    with _db() as db:
        cur = db.execute("UPDATE reminders SET status='cancelled' WHERE id=? AND status='pending'", (int(reminder_id),))
        return cur.rowcount > 0


def update_reminder(reminder_id, content, due_at):
    """Update a pending one-shot reminder without changing its identity or schema."""
    with _db() as db:
        cur = db.execute(
            "UPDATE reminders SET content=?,due_at=? WHERE id=? AND status='pending'",
            (str(content), str(due_at), int(reminder_id)),
        )
        return cur.rowcount > 0


def delete_reminder(reminder_id):
    """Permanently delete one selected reminder record."""
    with _db() as db:
        cur = db.execute("DELETE FROM reminders WHERE id=?", (int(reminder_id),))
        return cur.rowcount > 0


def add_recurring_reminder(content, next_due_at, interval_minutes):
    now = datetime.now(timezone.utc).isoformat()
    with _db() as db:
        cur = db.execute("INSERT INTO recurring_reminders(content,next_due_at,interval_minutes,created_at) VALUES(?,?,?,?)",
                         (content, next_due_at, int(interval_minutes), now))
        return cur.lastrowid


def list_recurring_reminders():
    with _db() as db:
        rows = db.execute(
            "SELECT id,content,next_due_at,interval_minutes,status,last_delivered_at,paused_at "
            "FROM recurring_reminders ORDER BY next_due_at"
        ).fetchall()
    return [
        {"id": r[0], "content": r[1], "next_due_at": r[2],
         "interval_minutes": r[3], "status": r[4], "last_delivered_at": r[5],
         "paused_at": r[6], "paused": r[6] is not None}
        for r in rows
    ]


def pause_recurring_reminder(reminder_id):
    with _db() as db:
        cur = db.execute(
            "UPDATE recurring_reminders SET paused_at=? "
            "WHERE id=? AND status='active' AND paused_at IS NULL",
            (datetime.now(timezone.utc).isoformat(), int(reminder_id)),
        )
        return cur.rowcount > 0


def resume_recurring_reminder(reminder_id, now=None):
    moment = now or datetime.now(timezone.utc)
    if not isinstance(moment, datetime) or moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("Resume time must be timezone-aware.")
    moment = moment.astimezone(timezone.utc)
    with _db() as db:
        row = db.execute(
            "SELECT next_due_at,interval_minutes,status,paused_at "
            "FROM recurring_reminders WHERE id=?", (int(reminder_id),)
        ).fetchone()
        if not row or row[2] != "active" or row[3] is None:
            return False
        due = datetime.fromisoformat(row[0].replace("Z", "+00:00"))
        if due <= moment:
            # Do not replay every missed occurrence after a long pause.
            due = moment + timedelta(minutes=int(row[1]))
        cur = db.execute(
            "UPDATE recurring_reminders SET paused_at=NULL,next_due_at=? "
            "WHERE id=? AND status='active' AND paused_at IS NOT NULL",
            (due.astimezone(timezone.utc).isoformat(), int(reminder_id)),
        )
        return cur.rowcount > 0


def update_recurring_reminder(reminder_id, content, next_due_at, interval_minutes):
    message = str(content or "").strip()
    if not message or len(message) > 500:
        raise ValueError("Reminder text must contain 1–500 characters.")
    if isinstance(interval_minutes, bool):
        raise ValueError("Repeat interval must be an integer.")
    try:
        interval = int(interval_minutes)
    except (TypeError, ValueError) as exc:
        raise ValueError("Repeat interval must be an integer.") from exc
    if not 1 <= interval <= 525600:
        raise ValueError("Repeat interval must be between 1 minute and 365 days.")
    try:
        due = datetime.fromisoformat(str(next_due_at).replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("Next reminder time must be ISO date/time with timezone offset.") from exc
    if due.tzinfo is None or due.utcoffset() is None or due <= datetime.now(timezone.utc):
        raise ValueError("Next reminder time must be in the future and include a timezone offset.")
    with _db() as db:
        cur = db.execute(
            "UPDATE recurring_reminders SET content=?,next_due_at=?,interval_minutes=? "
            "WHERE id=? AND status='active'",
            (message, due.astimezone(timezone.utc).isoformat(), interval, int(reminder_id)),
        )
        return cur.rowcount > 0


def cancel_recurring_reminder(reminder_id):
    with _db() as db:
        cur = db.execute("UPDATE recurring_reminders SET status='cancelled',paused_at=NULL WHERE id=? AND status='active'", (int(reminder_id),))
        return cur.rowcount > 0


def record_battery_sample(percent, power_plugged, sampled_at=None):
    """Persist a bounded, low-sensitivity battery reading for local rate estimates.

    Samples are throttled to one per five minutes for a stable power state.
    A charging/discharging transition is recorded immediately.
    """
    import math
    try:
        value = float(percent)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Battery percentage must be numeric.") from exc
    if not math.isfinite(value) or not 0 <= value <= 100:
        raise ValueError("Battery percentage must be between 0 and 100.")
    if not isinstance(power_plugged, bool):
        raise ValueError("Battery power state must be boolean.")
    if sampled_at is None:
        moment = datetime.now(timezone.utc)
    elif isinstance(sampled_at, datetime):
        moment = sampled_at
    else:
        try:
            moment = datetime.fromisoformat(str(sampled_at).replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("Battery sample time must be an ISO date/time.") from exc
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("Battery sample time must include a timezone.")
    moment = moment.astimezone(timezone.utc)
    timestamp = moment.isoformat()
    with _db() as db:
        previous = db.execute(
            "SELECT sampled_at, power_plugged FROM battery_samples ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if previous:
            previous_at = datetime.fromisoformat(previous[0].replace("Z", "+00:00"))
            elapsed = (moment - previous_at).total_seconds()
            if elapsed < 0:
                return False
            same_state = bool(previous[1]) == power_plugged
            if same_state and elapsed < 300:
                return False
        db.execute(
            "INSERT INTO battery_samples(sampled_at,percent,power_plugged) VALUES(?,?,?)",
            (timestamp, value, int(power_plugged))
        )
        cutoff = (moment - timedelta(days=7)).isoformat()
        db.execute("DELETE FROM battery_samples WHERE sampled_at < ?", (cutoff,))
        db.execute(
            "DELETE FROM battery_samples WHERE id NOT IN "
            "(SELECT id FROM battery_samples ORDER BY id DESC LIMIT 500)"
        )
    return True


def battery_samples(limit=24):
    if isinstance(limit, bool):
        raise ValueError("Battery history limit must be an integer.")
    try:
        count = max(1, min(int(limit), 500))
    except (TypeError, ValueError) as exc:
        raise ValueError("Battery history limit must be an integer.") from exc
    with _db() as db:
        rows = db.execute(
            "SELECT sampled_at,percent,power_plugged FROM battery_samples "
            "ORDER BY sampled_at DESC,id DESC LIMIT ?", (count,)
        ).fetchall()
    return [
        {"sampled_at": row[0], "percent": float(row[1]), "power_plugged": bool(row[2])}
        for row in rows
    ]


def claim_due_recurring_reminders(now_iso):
    now = datetime.fromisoformat(now_iso.replace("Z", "+00:00"))
    claimed = []
    with _db() as db:
        rows = db.execute("SELECT id,content,next_due_at,interval_minutes FROM recurring_reminders WHERE status='active' AND paused_at IS NULL AND next_due_at<=? ORDER BY next_due_at", (now_iso,)).fetchall()
        for rid, content, due_text, interval in rows:
            due = datetime.fromisoformat(due_text.replace("Z", "+00:00"))
            # Skip missed occurrences instead of flooding the user after a long app shutdown.
            if due <= now:
                missed = int((now - due).total_seconds() // (interval * 60)) + 1
                due = due + timedelta(minutes=interval * missed)
            db.execute("UPDATE recurring_reminders SET next_due_at=?,last_delivered_at=? WHERE id=? AND status='active' AND paused_at IS NULL",
                       (due.astimezone(timezone.utc).isoformat(), datetime.now(timezone.utc).isoformat(), rid))
            claimed.append({"id":rid,"content":content,"previous_due_at":due_text,"next_due_at":due.isoformat()})
    return claimed


def accept_request_nonce(device_id, nonce, timestamp, now=None, window_seconds=180):
    """Atomically reject stale/replayed companion requests across server restarts.

    The nonce is inserted under a UNIQUE (device_id, nonce) key in the same
    SQLite transaction that prunes expired entries. A committed nonce therefore
    remains rejected after a process restart for the full timestamp window.
    """
    import time
    current = int(time.time() if now is None else now)
    if not isinstance(device_id, str) or not device_id or len(device_id) > 128:
        return False
    if not isinstance(nonce, str) or not 20 <= len(nonce) <= 100:
        return False
    if not isinstance(timestamp, int) or abs(current - timestamp) > int(window_seconds):
        return False
    with _db() as db:
        db.execute("DELETE FROM request_nonces WHERE seen_at < ?", (current - int(window_seconds),))
        try:
            db.execute(
                "INSERT INTO request_nonces(device_id, nonce, seen_at) VALUES(?,?,?)",
                (device_id, nonce, current)
            )
        except Exception as exc:
            if type(exc).__name__ == "IntegrityError":
                return False
            raise
    return True


_DATA_TABLES = {
    "chat": ("conversation_action_state", "messages", "conversation_summaries", "conversations"),
    "audit": ("audit_events",),
    "tasks": ("task_steps", "task_runs", "workflow_definitions"),
    "memories": ("user_memories",),
    "reminders": ("reminders", "recurring_reminders"),
    "device-history": ("battery_samples",),
    "notifications": ("notifications",),
    "byok-usage": ("vice_byok_usage",),
}


def data_inventory():
    """Return row counts for VICE-managed SQLite data without exposing content."""
    from pathlib import Path
    path = database_path()
    tables = (
        "messages", "conversations", "conversation_summaries", "conversation_action_state", "audit_events", "paired_devices", "request_nonces",
        "user_memories", "reminders", "recurring_reminders", "battery_samples",
        "task_runs", "task_steps", "workflow_definitions", "notifications", "vice_byok_usage",
    )
    counts = {}
    with _db() as db:
        existing = {
            row[0] for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        for table in tables:
            if table in existing:
                counts[table] = int(db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
            else:
                counts[table] = 0
    try:
        size_bytes = path.stat().st_size
    except OSError:
        size_bytes = 0
    return {"database_path": str(path), "database_bytes": size_bytes, "tables": counts}


def delete_data(category):
    """Delete one explicit VICE data category; never delete the database or config file."""
    if category not in _DATA_TABLES:
        raise ValueError("Choose one category: chat, audit, tasks, memories, reminders, device-history, notifications, byok-usage. Paired devices must use the authenticated revoke flow.")
    deleted = {}
    with _db() as db:
        for table in _DATA_TABLES[category]:
            cursor = db.execute(f"DELETE FROM {table}")
            deleted[table] = max(0, int(cursor.rowcount))
    return deleted



_ACTION_STATE_KEYS = frozenset({
    "last_app", "previous_app", "last_file", "last_search_results", "last_plan", "pending_question"
})


def save_conversation_action_state(conversation_id, state):
    """Persist bounded, structured action references for one conversation.

    Callers must supply data derived from verified local action results, never
    arbitrary assistant prose. This record is context only and grants no authority.
    """
    if not isinstance(state, dict) or set(state) - _ACTION_STATE_KEYS:
        raise ValueError("Conversation action state contains unsupported fields.")
    encoded = json.dumps(state, ensure_ascii=False, separators=(",", ":"))
    if len(encoded) > 16000:
        raise ValueError("Conversation action state exceeds 16,000 characters.")
    now = datetime.now(timezone.utc).isoformat()
    with _db() as db:
        exists = db.execute(
            "SELECT 1 FROM conversations WHERE id=?", (int(conversation_id),)
        ).fetchone()
        if exists is None:
            raise ValueError("Conversation does not exist.")
        db.execute(
            """INSERT INTO conversation_action_state(conversation_id,state_json,updated_at)
               VALUES(?,?,?)
               ON CONFLICT(conversation_id) DO UPDATE SET
                   state_json=excluded.state_json, updated_at=excluded.updated_at""",
            (int(conversation_id), encoded, now),
        )
    return True


def get_conversation_action_state(conversation_id):
    """Return a bounded structured action-reference snapshot, if one exists."""
    with _db() as db:
        row = db.execute(
            "SELECT state_json,updated_at FROM conversation_action_state WHERE conversation_id=?",
            (int(conversation_id),),
        ).fetchone()
    if row is None:
        return None
    try:
        state = json.loads(row[0])
    except (TypeError, ValueError) as exc:
        raise RuntimeError("Stored conversation action state is invalid.") from exc
    if not isinstance(state, dict) or set(state) - _ACTION_STATE_KEYS:
        raise RuntimeError("Stored conversation action state has unsupported fields.")
    return {"state": state, "updated_at": row[1]}


def delete_conversation_action_state(conversation_id):
    """Clear structured action references without deleting chat messages."""
    with _db() as db:
        cursor = db.execute(
            "DELETE FROM conversation_action_state WHERE conversation_id=?",
            (int(conversation_id),),
        )
        return cursor.rowcount == 1


_NOTIFICATION_SEVERITIES = frozenset({"success", "warning", "error", "info"})


def create_notification(notification_id, title, message, severity, source):
    """Persist one bounded notification shared by foreground and background VICE processes."""
    notification_id = str(notification_id or "").strip()
    title = str(title or "").strip()
    message = str(message or "").strip()
    severity = str(severity or "").strip().lower()
    source = str(source or "").strip()
    if not notification_id or len(notification_id) > 80:
        raise ValueError("Notification ID must contain 1 to 80 characters.")
    if not title or len(title) > 120:
        raise ValueError("Notification title must contain 1 to 120 characters.")
    if not message or len(message) > 2000:
        raise ValueError("Notification message must contain 1 to 2,000 characters.")
    if severity not in _NOTIFICATION_SEVERITIES:
        raise ValueError("Notification severity must be success, warning, error, or info.")
    if not source or len(source) > 80:
        raise ValueError("Notification source must contain 1 to 80 characters.")
    created_at = datetime.now(timezone.utc).isoformat()
    with _db() as db:
        db.execute(
            "INSERT INTO notifications(id,title,message,severity,source,created_at) VALUES(?,?,?,?,?,?)",
            (notification_id, title, message, severity, source, created_at),
        )
    return {
        "id": notification_id, "title": title, "message": message,
        "severity": severity, "source": source, "created_at": created_at,
        "read_at": None, "toast_dismissed_at": None, "dismissed_at": None,
    }


def list_notifications(limit=100):
    """Return newest non-dismissed notifications for the in-app history panel."""
    limit = max(1, min(int(limit), 500))
    with _db() as db:
        rows = db.execute(
            "SELECT id,title,message,severity,source,created_at,read_at,toast_dismissed_at,dismissed_at "
            "FROM notifications WHERE dismissed_at IS NULL ORDER BY created_at DESC,rowid DESC LIMIT ?",
            (limit,),
        ).fetchall()
    keys = ("id", "title", "message", "severity", "source", "created_at", "read_at", "toast_dismissed_at", "dismissed_at")
    return [dict(zip(keys, row)) for row in rows]


def list_pending_notification_toasts(limit=100):
    """Return notifications not yet shown/dismissed as an in-app toast."""
    limit = max(1, min(int(limit), 500))
    with _db() as db:
        rows = db.execute(
            "SELECT id,title,message,severity,source,created_at,read_at,toast_dismissed_at,dismissed_at "
            "FROM notifications WHERE dismissed_at IS NULL AND toast_dismissed_at IS NULL "
            "ORDER BY created_at ASC,rowid ASC LIMIT ?",
            (limit,),
        ).fetchall()
    keys = ("id", "title", "message", "severity", "source", "created_at", "read_at", "toast_dismissed_at", "dismissed_at")
    return [dict(zip(keys, row)) for row in rows]


def unread_notification_count():
    with _db() as db:
        return int(db.execute(
            "SELECT COUNT(*) FROM notifications WHERE dismissed_at IS NULL AND read_at IS NULL"
        ).fetchone()[0])


def mark_notification_read(notification_id):
    with _db() as db:
        cursor = db.execute(
            "UPDATE notifications SET read_at=COALESCE(read_at,?) WHERE id=? AND dismissed_at IS NULL",
            (datetime.now(timezone.utc).isoformat(), str(notification_id)),
        )
        return cursor.rowcount == 1


def mark_all_notifications_read():
    with _db() as db:
        cursor = db.execute(
            "UPDATE notifications SET read_at=COALESCE(read_at,?) WHERE dismissed_at IS NULL AND read_at IS NULL",
            (datetime.now(timezone.utc).isoformat(),),
        )
        return max(0, int(cursor.rowcount))


def mark_notification_toast_dismissed(notification_id):
    with _db() as db:
        cursor = db.execute(
            "UPDATE notifications SET toast_dismissed_at=COALESCE(toast_dismissed_at,?) WHERE id=? AND dismissed_at IS NULL",
            (datetime.now(timezone.utc).isoformat(), str(notification_id)),
        )
        return cursor.rowcount == 1


def dismiss_notification(notification_id):
    """Dismiss an item from history; distinct from closing its temporary toast."""
    now = datetime.now(timezone.utc).isoformat()
    with _db() as db:
        cursor = db.execute(
            "UPDATE notifications SET dismissed_at=?,read_at=COALESCE(read_at,?),toast_dismissed_at=COALESCE(toast_dismissed_at,?) "
            "WHERE id=? AND dismissed_at IS NULL",
            (now, now, now, str(notification_id)),
        )
        return cursor.rowcount == 1


def clear_notifications():
    """Clear notification history only after an explicit user request."""
    with _db() as db:
        cursor = db.execute("DELETE FROM notifications")
        return max(0, int(cursor.rowcount))
