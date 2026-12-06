"""Local task history and recovery metadata for VICE.

Only task descriptions and action summaries are stored. Browser page contents,
typed field values, passwords and microphone audio are never recorded here.
"""
from datetime import datetime, timezone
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
    allowed = {"proposed", "approved", "completed", "rejected", "failed", "cancelled", "verification_failed"}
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
        db.execute(
            "UPDATE task_runs SET status=?,summary=?,updated_at=? WHERE id=?",
            (status, str(summary)[:2000], _now(), int(run_id))
        )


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
    return [item for item in list_workflows(limit) if item["status"] in {"failed", "cancelled", "needs_attention", "running"}]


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
