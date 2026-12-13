"""Persistent, one-shot GFG class reminders.

The scheduler only records class times and queues due reminders. It never opens
the browser, joins a class, or captures audio.
"""
from __future__ import annotations

from datetime import datetime, timezone
from . import database


_ALLOWED_TRANSITIONS = {
    "scheduled": {"due", "preparing", "failed", "cancelled"},
    "due": {"preparing", "needs_user_action", "failed", "cancelled"},
    "preparing": {"class_found", "needs_user_action", "failed", "cancelled"},
    "needs_user_action": {"preparing", "failed", "cancelled"},
    "class_found": {"completed", "needs_user_action", "failed", "cancelled"},
    "failed": {"preparing", "cancelled"},
    "completed": set(),
    "cancelled": set(),
}


class DuplicateGFGSchedule(ValueError):
    """A class with the same course, title and instant is already scheduled."""


def _parse_start(value):
    try:
        parsed = value if isinstance(value, datetime) else datetime.fromisoformat(
            str(value).strip().replace("Z", "+00:00")
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("Class time must be an ISO-8601 date/time with timezone offset.") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Class time must include a timezone offset.")
    return parsed


def _instance_id(course, title, start):
    from .gfg_companion import class_instance_id
    return class_instance_id(course, title, start)


def schedule_gfg_class(course_name, class_title, scheduled_start):
    course = str(course_name or "").strip()
    title = str(class_title or "").strip()
    if not course or len(course) > 200 or not title or len(title) > 200:
        raise ValueError("Course name and class title must each contain 1–200 characters.")
    start = _parse_start(scheduled_start)
    instance = _instance_id(course, title, start)
    now_dt = datetime.now(timezone.utc)
    if start.astimezone(timezone.utc) <= now_dt:
        raise ValueError("GFG class start must be in the future.")
    now = now_dt.isoformat()
    try:
        with database._db() as db:
            cursor = db.execute(
                """INSERT INTO gfg_class_schedules(
                       instance_id,course_name,class_title,scheduled_start_utc,display_offset,
                       status,enabled,created_at,updated_at
                   ) VALUES(?,?,?,?,?,'scheduled',1,?,?)""",
                (instance, course, title, start.astimezone(timezone.utc).isoformat(),
                 start.strftime("%z"), now, now),
            )
            return int(cursor.lastrowid)
    except Exception as exc:
        import sqlite3
        if isinstance(exc, sqlite3.IntegrityError) and "instance_id" in str(exc):
            raise DuplicateGFGSchedule(
                "This exact GFG course, class and start time is already scheduled."
            ) from exc
        raise


def get_gfg_schedule(schedule_id):
    with database._db() as db:
        row = db.execute(
            """SELECT id,instance_id,course_name,class_title,scheduled_start_utc,
                      display_offset,status,enabled,workflow_run_id,created_at,updated_at
               FROM gfg_class_schedules WHERE id=?""",
            (int(schedule_id),),
        ).fetchone()
    if not row:
        return None
    return {
        "id": row[0], "instance_id": row[1], "course_name": row[2],
        "class_title": row[3], "scheduled_start_utc": row[4],
        "display_offset": row[5], "status": row[6], "enabled": bool(row[7]),
        "workflow_run_id": row[8], "created_at": row[9], "updated_at": row[10],
    }


def list_gfg_schedules(limit=30):
    count = max(1, min(int(limit), 1000))
    with database._db() as db:
        ids = [row[0] for row in db.execute(
            "SELECT id FROM gfg_class_schedules ORDER BY scheduled_start_utc,id LIMIT ?",
            (count,),
        ).fetchall()]
    return [get_gfg_schedule(value) for value in ids]


def cancel_gfg_schedule(schedule_id):
    now = datetime.now(timezone.utc).isoformat()
    with database._db() as db:
        cursor = db.execute(
            """UPDATE gfg_class_schedules
               SET status='cancelled',enabled=0,updated_at=?
               WHERE id=? AND status IN ('scheduled','due','needs_user_action')""",
            (now, int(schedule_id)),
        )
        return cursor.rowcount == 1


def claim_due_gfg_classes(now=None, limit=5):
    """Atomically claim due class reminders; never starts browser or class actions."""
    moment = now or datetime.now(timezone.utc)
    if not isinstance(moment, datetime) or moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("Scheduler time must be timezone-aware.")
    moment = moment.astimezone(timezone.utc)
    count = max(1, min(int(limit), 20))
    queued = []
    with database._db() as db:
        db.execute("BEGIN IMMEDIATE")
        rows = db.execute(
            """SELECT id,instance_id,course_name,class_title,scheduled_start_utc,display_offset
               FROM gfg_class_schedules
               WHERE enabled=1 AND status='scheduled'
               ORDER BY scheduled_start_utc,id LIMIT ?""",
            (count,),
        ).fetchall()
        for row in rows:
            try:
                due = datetime.fromisoformat(str(row[4]).replace("Z", "+00:00"))
            except (TypeError, ValueError):
                continue
            if due.tzinfo is None or due.utcoffset() is None or due > moment:
                continue
            updated = db.execute(
                """UPDATE gfg_class_schedules SET status='due',updated_at=?
                   WHERE id=? AND status='scheduled' AND enabled=1""",
                (moment.isoformat(), int(row[0])),
            )
            if updated.rowcount == 1:
                queued.append({
                    "id": int(row[0]), "instance_id": row[1], "course_name": row[2],
                    "class_title": row[3], "scheduled_start_utc": row[4],
                    "display_offset": row[5], "status": "due",
                })
    return queued


def set_gfg_schedule_state(schedule_id, state, *, workflow_run_id=None):
    allowed = {"due", "preparing", "class_found", "needs_user_action", "completed", "failed", "cancelled"}
    if state not in allowed:
        raise ValueError("Invalid GFG schedule state.")
    now = datetime.now(timezone.utc).isoformat()
    with database._db() as db:
        current = db.execute(
            "SELECT status FROM gfg_class_schedules WHERE id=?",
            (int(schedule_id),),
        ).fetchone()
        if current is None:
            return False
        current_state = str(current[0])
        if state != current_state and state not in _ALLOWED_TRANSITIONS.get(current_state, set()):
            raise ValueError(
                f"Invalid GFG schedule transition: {current_state} -> {state}."
            )
        if workflow_run_id is None:
            cursor = db.execute(
                "UPDATE gfg_class_schedules SET status=?,updated_at=? WHERE id=?",
                (state, now, int(schedule_id)),
            )
        else:
            cursor = db.execute(
                """UPDATE gfg_class_schedules SET status=?,workflow_run_id=?,updated_at=?
                   WHERE id=?""",
                (state, int(workflow_run_id), now, int(schedule_id)),
            )
        return cursor.rowcount == 1
