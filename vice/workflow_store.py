"""Local task history and recovery metadata for VICE.

Only task descriptions and action summaries are stored. Browser page contents,
typed field values, passwords and microphone audio are never recorded here.
"""
from datetime import datetime, timezone
import json
from . import database


def _now():
    return datetime.now(timezone.utc).isoformat()


def begin_workflow(description, source="natural_language", max_steps=8):
    text = str(description).strip()
    if not text or len(text) > 2000:
        raise ValueError("Workflow description must contain 1–2000 characters.")
    with database._db() as db:
        cur = db.execute(
            """INSERT INTO task_runs(description,source,status,created_at,updated_at,max_steps)
               VALUES(?,?, 'running', ?, ?, ?)""",
            (text, str(source)[:40], _now(), _now(), int(max_steps))
        )
        return int(cur.lastrowid)


def record_step(run_id, operation, target_summary, status, result_summary="", error=""):
    allowed = {"proposed", "approved", "completed", "accepted_unverified", "rejected", "failed", "cancelled", "verification_failed"}
    if status not in allowed:
        raise ValueError("Invalid workflow step status.")
    with database._db() as db:
        cur = db.execute(
            """INSERT INTO task_steps(run_id,operation,target_summary,status,result_summary,error,created_at)
               VALUES(?,?,?,?,?,?,?)""",
            (int(run_id), str(operation)[:60], str(target_summary)[:500], status,
             str(result_summary)[:2000], str(error)[:1000], _now())
        )
        db.execute("UPDATE task_runs SET updated_at=? WHERE id=?", (_now(), int(run_id)))
        return int(cur.lastrowid)


def finish_workflow(run_id, status, summary=""):
    if status not in {"completed", "failed", "cancelled", "needs_attention"}:
        raise ValueError("Invalid workflow status.")
    with database._db() as db:
        cursor = db.execute(
            "UPDATE task_runs SET status=?,summary=?,updated_at=? WHERE id=?",
            (status, str(summary)[:2000], _now(), int(run_id))
        )
        if cursor.rowcount != 1:
            raise KeyError("Workflow not found.")


def list_workflows(limit=30):
    with database._db() as db:
        rows = db.execute(
            "SELECT id,description,source,status,created_at,updated_at,summary FROM task_runs ORDER BY id DESC LIMIT ?",
            (max(1, min(int(limit), 100)),)
        ).fetchall()
    return [
        {"id": r[0], "description": r[1], "source": r[2], "status": r[3],
         "created_at": r[4], "updated_at": r[5], "summary": r[6]}
        for r in rows
    ]


def get_workflow(run_id):
    with database._db() as db:
        run = db.execute(
            "SELECT id,description,source,status,created_at,updated_at,summary,max_steps FROM task_runs WHERE id=?",
            (int(run_id),)
        ).fetchone()
        if not run:
            return None
        rows = db.execute(
            "SELECT id,operation,target_summary,status,result_summary,error,created_at FROM task_steps WHERE run_id=? ORDER BY id",
            (int(run_id),)
        ).fetchall()
    return {
        "id": run[0], "description": run[1], "source": run[2], "status": run[3],
        "created_at": run[4], "updated_at": run[5], "summary": run[6], "max_steps": run[7],
        "steps": [
            {"id": r[0], "operation": r[1], "target": r[2], "status": r[3],
             "result": r[4], "error": r[5], "created_at": r[6]}
            for r in rows
        ]
    }


def recoverable_workflows(limit=20):
    """Return the newest recoverable runs, filtering in SQL before applying the limit."""
    safe_limit = max(1, min(int(limit), 100))
    with database._db() as db:
        rows = db.execute(
            "SELECT id,description,source,status,created_at,updated_at,summary "
            "FROM task_runs WHERE status IN ('failed','cancelled','needs_attention','running') "
            "ORDER BY id DESC LIMIT ?",
            (safe_limit,),
        ).fetchall()
    return [
        {"id": row[0], "description": row[1], "source": row[2], "status": row[3],
         "created_at": row[4], "updated_at": row[5], "summary": row[6]}
        for row in rows
    ]


def summarize_step_result(operation, result):
    """Create a bounded workflow summary without persisting document/page contents."""
    name = str(operation or "").strip().lower()
    if result is None:
        return ""
    if name == "read_file":
        return (
            f"Document read returned {len(str(result))} characters; "
            "document content was not copied into task history."
        )
    if name == "read_public_webpage":
        return (
            f"Public webpage extraction returned {len(str(result))} characters; "
            "page content was not copied into task history."
        )
    if name == "search_files":
        count = len(result) if isinstance(result, (list, tuple)) else 0
        return f"Configured-folder search completed; {count} matching item(s) returned."
    if name == "summarize_file":
        return "Local document summarization was started; source content is not stored in task history."
    if isinstance(result, str):
        return " ".join(result.replace("\r", " ").replace("\n", " ").split())[:1500]
    if isinstance(result, (list, tuple)):
        return f"Operation returned {len(result)} item(s)."
    return f"Operation returned a {type(result).__name__} result."


_SAVED_WORKFLOW_OPERATIONS = {
    "open_app", "search_files", "read_file", "summarize_file", "copy_file",
    "move_file", "open_url", "read_public_webpage", "create_folder",
    "rename_file", "recycle_file",
}


def _validate_workflow_steps(steps):
    import json
    if isinstance(steps, str):
        try:
            steps = json.loads(steps)
        except (TypeError, ValueError) as exc:
            raise ValueError("Workflow steps must be valid JSON.") from exc
    if not isinstance(steps, list) or not 1 <= len(steps) <= 5:
        raise ValueError("A saved workflow must contain 1–5 steps.")
    validated = []
    for index, step in enumerate(steps, start=1):
        if not isinstance(step, dict) or set(step) - {"operation", "target", "destination"}:
            raise ValueError(f"Workflow step {index} contains unsupported fields.")
        operation = str(step.get("operation", "")).strip().lower()
        target = str(step.get("target", "")).strip()
        destination = str(step.get("destination", "") or "").strip()
        if operation not in _SAVED_WORKFLOW_OPERATIONS:
            raise ValueError(f"Workflow step {index} uses an unsupported or sensitive operation.")
        if not target or len(target) > 500 or len(destination) > 500:
            raise ValueError(f"Workflow step {index} has an invalid target or destination.")
        if operation in {"copy_file", "move_file", "rename_file"} and not destination:
            raise ValueError(f"Workflow step {index} requires a destination.")
        if operation not in {"copy_file", "move_file", "rename_file"} and destination:
            raise ValueError(f"Workflow step {index} cannot have a destination.")
        validated.append({
            "operation": operation,
            "target": target,
            "destination": destination,
        })
    return validated


def create_workflow_definition(name, description, steps):
    import json
    title = str(name or "").strip()
    summary = str(description or "").strip()
    if not title or len(title) > 100:
        raise ValueError("Workflow name must contain 1–100 characters.")
    if not summary or len(summary) > 500:
        raise ValueError("Workflow description must contain 1–500 characters.")
    validated = _validate_workflow_steps(steps)
    now = _now()
    with database._db() as db:
        cursor = db.execute(
            """INSERT INTO workflow_definitions(
                   name,description,definition_json,created_at,updated_at
               ) VALUES(?,?,?,?,?)""",
            (title, summary, json.dumps(validated, ensure_ascii=False), now, now),
        )
        return int(cursor.lastrowid)


def get_workflow_definition(definition_id):
    import json
    with database._db() as db:
        row = db.execute(
            """SELECT id,name,description,definition_json,schedule_type,next_run_at,
                      interval_minutes,enabled,pending_approval,last_run_at,last_run_id,
                      created_at,updated_at
               FROM workflow_definitions WHERE id=?""",
            (int(definition_id),),
        ).fetchone()
    if not row:
        return None
    try:
        steps = json.loads(row[3])
    except (TypeError, ValueError):
        raise ValueError("Saved workflow definition is malformed.")
    return {
        "id": row[0], "name": row[1], "description": row[2], "steps": _validate_workflow_steps(steps),
        "schedule_type": row[4], "next_run_at": row[5], "interval_minutes": row[6],
        "enabled": bool(row[7]), "pending_approval": bool(row[8]),
        "last_run_at": row[9], "last_run_id": row[10],
        "created_at": row[11], "updated_at": row[12],
    }


def list_workflow_definitions(limit=50):
    if isinstance(limit, bool):
        raise ValueError("Workflow list limit must be an integer.")
    try:
        count = max(1, min(int(limit), 100))
    except (TypeError, ValueError) as exc:
        raise ValueError("Workflow list limit must be an integer.") from exc
    with database._db() as db:
        ids = [
            row[0] for row in db.execute(
                "SELECT id FROM workflow_definitions ORDER BY id DESC LIMIT ?", (count,)
            ).fetchall()
        ]
    return [get_workflow_definition(value) for value in ids]


def set_workflow_schedule(definition_id, schedule_type, next_run_at=None, interval_minutes=None):
    from datetime import datetime, timezone, timedelta
    kind = str(schedule_type or "").strip().lower()
    if kind not in {"manual", "once", "interval"}:
        raise ValueError("Schedule type must be manual, once or interval.")
    due_text = None
    interval = None
    if kind == "manual":
        if next_run_at is not None or interval_minutes is not None:
            raise ValueError("Manual workflows cannot have a scheduled time or interval.")
    else:
        try:
            due = datetime.fromisoformat(str(next_run_at).replace("Z", "+00:00"))
        except (TypeError, ValueError) as exc:
            raise ValueError("Scheduled time must be an ISO date/time with timezone offset.") from exc
        if due.tzinfo is None or due.utcoffset() is None or due <= datetime.now(timezone.utc):
            raise ValueError("Scheduled time must be in the future and include a timezone offset.")
        due_text = due.astimezone(timezone.utc).isoformat()
        if kind == "interval":
            if isinstance(interval_minutes, bool):
                raise ValueError("Interval must be an integer.")
            try:
                interval = int(interval_minutes)
            except (TypeError, ValueError) as exc:
                raise ValueError("Interval must be an integer.") from exc
            if not 1 <= interval <= 525600:
                raise ValueError("Interval must be between 1 minute and 365 days.")
        elif interval_minutes is not None:
            raise ValueError("One-time workflows cannot have an interval.")
    with database._db() as db:
        cursor = db.execute(
            """UPDATE workflow_definitions
               SET schedule_type=?,next_run_at=?,interval_minutes=?,enabled=0,
                   pending_approval=0,updated_at=? WHERE id=?""",
            (kind, due_text, interval, _now(), int(definition_id)),
        )
        return cursor.rowcount == 1


def set_workflow_enabled(definition_id, enabled):
    if not isinstance(enabled, bool):
        raise ValueError("Workflow enabled state must be boolean.")
    with database._db() as db:
        row = db.execute(
            "SELECT schedule_type,next_run_at FROM workflow_definitions WHERE id=?",
            (int(definition_id),),
        ).fetchone()
        if not row:
            return False
        if enabled and (row[0] == "manual" or not row[1]):
            raise ValueError("Set a one-time or interval schedule before enabling this workflow.")
        cursor = db.execute(
            "UPDATE workflow_definitions SET enabled=?,pending_approval=0,updated_at=? WHERE id=?",
            (int(enabled), _now(), int(definition_id)),
        )
        return cursor.rowcount == 1


def delete_workflow_definition(definition_id):
    with database._db() as db:
        cursor = db.execute("DELETE FROM workflow_definitions WHERE id=?", (int(definition_id),))
        return cursor.rowcount == 1


def claim_due_workflows(now=None, limit=10):
    """Atomically queue due workflows for user approval; never execute them."""
    from datetime import datetime, timezone, timedelta
    moment = now or datetime.now(timezone.utc)
    if not isinstance(moment, datetime) or moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("Scheduler time must be timezone-aware.")
    moment = moment.astimezone(timezone.utc)
    count = max(1, min(int(limit), 20))
    queued = []
    with database._db() as db:
        rows = db.execute(
            """SELECT id,name,description,definition_json,schedule_type,next_run_at,interval_minutes
               FROM workflow_definitions
               WHERE enabled=1 AND pending_approval=0
                 AND schedule_type IN ('once','interval')
               ORDER BY next_run_at,id LIMIT ?""",
            (count,),
        ).fetchall()
        for row in rows:
            try:
                due = datetime.fromisoformat(str(row[5]).replace("Z", "+00:00"))
                if due.tzinfo is None or due.utcoffset() is None or due > moment:
                    continue
                due = due.astimezone(timezone.utc)
            except (TypeError, ValueError):
                continue
            if row[4] == "interval":
                interval = int(row[6])
                missed = int((moment - due).total_seconds() // (interval * 60)) + 1
                next_due = due + timedelta(minutes=interval * missed)
                cursor = db.execute(
                    """UPDATE workflow_definitions
                       SET pending_approval=1,next_run_at=?,updated_at=? WHERE id=? AND pending_approval=0""",
                    (next_due.isoformat(), _now(), int(row[0])),
                )
            else:
                cursor = db.execute(
                    """UPDATE workflow_definitions
                       SET enabled=0,pending_approval=1,updated_at=? WHERE id=? AND pending_approval=0""",
                    (_now(), int(row[0])),
                )
            # Another VICE process may have claimed this due item after our SELECT.
            # Only return a queue item when this process actually changed the row.
            if cursor.rowcount != 1:
                continue
            queued.append({
                "id": int(row[0]), "name": row[1], "description": row[2],
                "steps": _validate_workflow_steps(json.loads(row[3])),
                "schedule_type": row[4], "due_at": due.isoformat(),
            })
    return queued


def list_pending_workflows(limit=10):
    with database._db() as db:
        ids = [
            row[0] for row in db.execute(
                "SELECT id FROM workflow_definitions WHERE pending_approval=1 ORDER BY id LIMIT ?",
                (max(1, min(int(limit), 20)),),
            ).fetchall()
        ]
    return [get_workflow_definition(value) for value in ids]


def collect_workflows_for_approval(now=None, limit=5):
    """Return already-pending approvals first, then atomically claim newly due work.

    Pending items survive an application crash/restart. They are never executed
    here; the desktop UI must still obtain a fresh user approval before each step.
    """
    count = max(1, min(int(limit), 20))
    pending = list_pending_workflows(count)
    if len(pending) >= count:
        return pending
    newly_due = claim_due_workflows(now=now, limit=count - len(pending))
    return pending + newly_due


def decline_due_workflow(definition_id):
    with database._db() as db:
        cursor = db.execute(
            "UPDATE workflow_definitions SET pending_approval=0,updated_at=? WHERE id=? AND pending_approval=1",
            (_now(), int(definition_id)),
        )
        return cursor.rowcount == 1



def begin_saved_workflow(definition_id, description, source="saved_workflow",
                         max_steps=8, require_pending_approval=False):
    """Create a run and consume its saved-definition approval in one transaction.

    If the definition is missing, or a scheduled approval is no longer pending,
    the run insert is rolled back and callers must not execute any steps.
    """
    text = str(description).strip()
    if not text or len(text) > 2000:
        raise ValueError("Workflow description must contain 1–2000 characters.")
    if not isinstance(require_pending_approval, bool):
        raise ValueError("Pending-approval requirement must be boolean.")
    now = _now()
    with database._db() as db:
        cur = db.execute(
            """INSERT INTO task_runs(description,source,status,created_at,updated_at,max_steps)
               VALUES(?,?, 'running', ?, ?, ?)""",
            (text, str(source)[:40], now, now, int(max_steps))
        )
        run_id = int(cur.lastrowid)
        approval_clause = " AND pending_approval=1" if require_pending_approval else ""
        updated = db.execute(
            """UPDATE workflow_definitions
               SET pending_approval=0,last_run_at=?,last_run_id=?,updated_at=?
               WHERE id=?""" + approval_clause,
            (now, run_id, now, int(definition_id)),
        )
        if updated.rowcount != 1:
            raise ValueError(
                "Saved workflow is missing or its scheduled approval is no longer pending."
            )
        return run_id

def mark_workflow_definition_run(definition_id, run_id):
    with database._db() as db:
        cursor = db.execute(
            """UPDATE workflow_definitions
               SET pending_approval=0,last_run_at=?,last_run_id=?,updated_at=?
               WHERE id=?""",
            (_now(), int(run_id), _now(), int(definition_id)),
        )
        return cursor.rowcount == 1
