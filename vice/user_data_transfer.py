"""Portable, user-consented export/import for VICE memories and reminders."""
import json
from datetime import datetime, timezone
from pathlib import Path
from . import database
from .safe_file_write import write_new_file

EXPORT_FORMAT = "vice-user-data-v1"
VALID_CATEGORIES = {"note", "preference", "project", "goal"}


def export_user_data(destination):
    memories = database.list_memories()
    reminders = database.list_reminders()
    payload = {
        "format": EXPORT_FORMAT,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "memories": [{"category": item["category"], "content": item["content"]} for item in memories],
        "reminders": [{"content": item["content"], "due_at": item["due_at"]} for item in reminders
                      if item["status"] == "pending"],
    }
    path = Path(destination).expanduser().absolute()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    write_new_file(path, data)
    return path, len(payload["memories"]), len(payload["reminders"])


def import_user_data(source):
    path = Path(source).expanduser().resolve()
    if not path.is_file():
        raise ValueError("Select an existing VICE JSON export file.")
    try:
        with path.open("rb") as stream:
            raw = stream.read(2_000_001)
    except OSError as exc:
        raise ValueError("The selected VICE export could not be read.") from exc
    if len(raw) > 2_000_000:
        raise ValueError("Select a JSON export file no larger than 2 MB.")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("The selected VICE export is not valid UTF-8 JSON.") from exc
    if not isinstance(payload, dict) or payload.get("format") != EXPORT_FORMAT:
        raise ValueError("Unsupported VICE data export format.")
    memories = payload.get("memories", [])
    reminders = payload.get("reminders", [])
    if not isinstance(memories, list) or not isinstance(reminders, list) or len(memories) > 5000 or len(reminders) > 5000:
        raise ValueError("Export contains too many records or invalid lists.")
    prepared_memories, prepared_reminders = [], []
    for item in memories:
        if not isinstance(item, dict):
            raise ValueError("Invalid memory record.")
        category, content = item.get("category"), item.get("content")
        if category not in VALID_CATEGORIES or not isinstance(content, str) or not content.strip() or len(content) > 2000:
            raise ValueError("Invalid memory record content/category.")
        prepared_memories.append((content.strip(), category))
    for item in reminders:
        if not isinstance(item, dict):
            raise ValueError("Invalid reminder record.")
        content, due_at = item.get("content"), item.get("due_at")
        if not isinstance(content, str) or not content.strip() or len(content) > 500 or not isinstance(due_at, str) or len(due_at) > 80:
            raise ValueError("Invalid reminder record.")
        try:
            datetime.fromisoformat(due_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("Reminder date is not a valid ISO timestamp.") from exc
        prepared_reminders.append((content.strip(), due_at))
    # All records are validated before any writes. One database transaction
    # makes the additive import all-or-nothing; existing data is never replaced.
    return database.import_user_data_records(prepared_memories, prepared_reminders)
