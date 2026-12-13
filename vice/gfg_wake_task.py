"""One-shot entry point used by VICE's opt-in GFG WakeToRun tasks."""
from __future__ import annotations

import argparse
import time
from datetime import datetime, timezone

from .config import load_config
from .gfg_scheduler import get_gfg_schedule, claim_due_gfg_classes
from .gfg_wake_tasks import remove_gfg_wake_task
from .windows_notifications import show_windows_toast


def run(schedule_id):
    item = get_gfg_schedule(schedule_id)
    if not item or not item["enabled"] or item["status"] in {"cancelled", "completed", "failed"}:
        try:
            remove_gfg_wake_task(schedule_id)
        except Exception:
            pass
        return False
    config = load_config()
    if not config.get("gfg_wake_to_run_enabled", False):
        # The global opt-in may have been disabled outside the UI or while a
        # task was already queued. Remove this stale one-shot task defensively.
        try:
            remove_gfg_wake_task(schedule_id)
        except Exception:
            pass
        return False

    # Avoid a race where Task Scheduler dispatches a few seconds before the
    # due-time comparison due to clock granularity or resume latency.
    time.sleep(5)
    latest = get_gfg_schedule(schedule_id)
    if latest and latest["status"] == "scheduled":
        claim_due_gfg_classes(now=datetime.now(timezone.utc))
        latest = get_gfg_schedule(schedule_id)
    if latest is None:
        try:
            remove_gfg_wake_task(schedule_id)
        except Exception:
            pass
        return False
    if latest["status"] == "scheduled":
        # Let Task Scheduler's bounded RestartOnFailure retry if dispatched
        # just before the saved instant.
        return None
    if latest["status"] in {"due", "needs_user_action", "preparing", "class_found"}:
        if config.get("gfg_auto_join_enabled", False):
            from .gfg_runner import run_scheduled_class
            result = run_scheduled_class(schedule_id, config=config)
            latest = get_gfg_schedule(schedule_id)
            if latest and latest["status"] in {
                "completed", "needs_user_action", "failed", "cancelled"
            }:
                try:
                    remove_gfg_wake_task(schedule_id)
                except Exception:
                    pass
            return bool(isinstance(result, dict) and result.get("state") in {
                "COMPLETED", "NEEDS_USER_ACTION", "AUTO_JOIN_DISABLED"
            })

        if config.get("windows_notifications_enabled", False):
            show_windows_toast(
                "VICE GFG class reminder",
                f"{latest['course_name']} — {latest['class_title']} is due. Open VICE to prepare the class.",
            )
        try:
            remove_gfg_wake_task(schedule_id)
        except Exception:
            pass
        return True

    if latest["status"] in {"completed", "failed", "cancelled"}:
        try:
            remove_gfg_wake_task(schedule_id)
        except Exception:
            pass
        return False
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--schedule-id", type=int, required=True)
    args = parser.parse_args()
    try:
        result = run(args.schedule_id)
    except Exception:
        # Task Scheduler retries transient process failures; the workflow DB
        # and foreground app remain the recovery path after bounded retries.
        return 1
    return 1 if result is None else 0


if __name__ == "__main__":
    raise SystemExit(main())
