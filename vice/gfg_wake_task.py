"""One-shot entry point used only by VICE's opt-in GFG WakeToRun tasks."""
from __future__ import annotations

import argparse
import time
from datetime import datetime, timezone

from .config import load_config
from .gfg_scheduler import get_gfg_schedule
from .gfg_wake_tasks import remove_gfg_wake_task
from .scheduler_worker import queue_due_gfg_classes


def run(schedule_id):
    item = get_gfg_schedule(schedule_id)
    if not item or not item["enabled"] or item["status"] != "scheduled":
        try:
            remove_gfg_wake_task(schedule_id)
        except Exception:
            pass
        return False
    config = load_config()
    if not config.get("gfg_wake_to_run_enabled", False):
        return False

    # Avoid a race where Task Scheduler dispatches a few seconds before the
    # due-time comparison due to clock granularity or resume latency.
    time.sleep(5)
    due = queue_due_gfg_classes(config, now=datetime.now(timezone.utc))
    latest = get_gfg_schedule(schedule_id)
    if latest and latest["status"] in {"due", "needs_user_action", "preparing", "class_found"}:
        try:
            remove_gfg_wake_task(schedule_id)
        except Exception:
            pass
        return True
    if latest and latest["status"] == "scheduled":
        # Let Task Scheduler's bounded RestartOnFailure retry after a short delay
        # if the trigger was dispatched just before the stored instant.
        return None
    return bool(due)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--schedule-id", type=int, required=True)
    args = parser.parse_args()
    try:
        result = run(args.schedule_id)
    except Exception:
        # Task Scheduler retries transient failures; the foreground app and normal
        # reminder worker remain the recovery path if those retries are exhausted.
        return 1
    return 1 if result is None else 0


if __name__ == "__main__":
    raise SystemExit(main())
