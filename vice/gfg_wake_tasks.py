"""Per-user Windows Task Scheduler wake tasks for GFG class automation.

Tasks are created only after explicit opt-in. They use the current user's
interactive token and least privilege. They invoke the GFG class helper, which
only auto-joins when the separate gfg_auto_join_enabled setting is enabled.
"""
from __future__ import annotations

import csv
from datetime import datetime
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from .config import ROOT

TASK_PREFIX = r"\VICE AI GFG Class "
_NS = "http://schemas.microsoft.com/windows/2004/02/mit/task"
ET.register_namespace("", _NS)


def _tag(name):
    return f"{{{_NS}}}{name}"


def _windows_only():
    if os.name != "nt":
        raise RuntimeError("GFG WakeToRun tasks are available only on Windows.")


def _task_name(schedule_id):
    value = int(schedule_id)
    if value <= 0:
        raise ValueError("Schedule ID must be a positive integer.")
    return TASK_PREFIX + str(value)


def _schtasks():
    path = shutil.which("schtasks.exe") or shutil.which("schtasks")
    if not path:
        raise FileNotFoundError("Windows Task Scheduler command (schtasks.exe) was not found.")
    return path


def _current_user_sid():
    result = subprocess.run(
        ["whoami.exe", "/user", "/fo", "csv", "/nh"],
        check=True, capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=10, shell=False,
    )
    rows = list(csv.reader(line for line in result.stdout.splitlines() if line.strip()))
    if not rows or len(rows[0]) < 2:
        raise RuntimeError("Could not identify the current Windows user SID.")
    sid = rows[0][-1].strip()
    if not re.fullmatch(r"S-\d-\d+(?:-\d+)+", sid):
        raise RuntimeError("Windows returned an invalid current-user SID.")
    return sid


def _local_start_boundary(utc_value):
    parsed = datetime.fromisoformat(str(utc_value).replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Saved GFG schedule time is missing its timezone.")
    local = parsed.astimezone()
    # Preserve the machine-local UTC offset in the XML. Task Scheduler accepts
    # an explicit offset, so the trigger remains the same instant across DST.
    return local.isoformat(timespec="seconds")


def build_gfg_wake_task_xml(schedule_id, scheduled_start_utc, *, user_sid=None):
    """Return a deterministic Task Scheduler XML document for one saved class."""
    _windows_only()
    sid = user_sid or _current_user_sid()
    if not re.fullmatch(r"S-\d-\d+(?:-\d+)+", str(sid)):
        raise ValueError("A valid Windows user SID is required.")
    python = Path(__import__("sys").executable).absolute()
    pythonw = python.with_name("pythonw.exe")
    entrypoint = (Path(ROOT) / "vice" / "gfg_wake_task.py").resolve()
    if not pythonw.is_file() or not entrypoint.is_file():
        raise FileNotFoundError("VICE's virtual-environment pythonw.exe or wake helper is missing.")

    root = ET.Element(_tag("Task"), {"version": "1.3"})
    registration = ET.SubElement(root, _tag("RegistrationInfo"))
    ET.SubElement(registration, _tag("Description")).text = (
        "VICE GFG class helper. Wakes the PC when supported; automatic joining requires separate opt-in."
    )
    triggers = ET.SubElement(root, _tag("Triggers"))
    trigger = ET.SubElement(triggers, _tag("TimeTrigger"))
    ET.SubElement(trigger, _tag("Enabled")).text = "true"
    ET.SubElement(trigger, _tag("StartBoundary")).text = _local_start_boundary(scheduled_start_utc)

    principal = ET.SubElement(root, _tag("Principals"))
    user = ET.SubElement(principal, _tag("Principal"), {"id": "Author"})
    ET.SubElement(user, _tag("UserId")).text = str(sid)
    ET.SubElement(user, _tag("LogonType")).text = "InteractiveToken"
    ET.SubElement(user, _tag("RunLevel")).text = "LeastPrivilege"

    settings = ET.SubElement(root, _tag("Settings"))
    values = {
        "MultipleInstancesPolicy": "IgnoreNew",
        "AllowStartOnDemand": "true",
        "DisallowStartIfOnBatteries": "false",
        "StopIfGoingOnBatteries": "false",
        "AllowHardTerminate": "true",
        "StartWhenAvailable": "true",
        "RunOnlyIfNetworkAvailable": "false",
        "Enabled": "true",
        "Hidden": "true",
        "WakeToRun": "true",
        "ExecutionTimeLimit": "PT6H",
        "Priority": "7",
    }
    for name, value in values.items():
        ET.SubElement(settings, _tag(name)).text = value
    restart = ET.SubElement(settings, _tag("RestartOnFailure"))
    ET.SubElement(restart, _tag("Interval")).text = "PT1M"
    ET.SubElement(restart, _tag("Count")).text = "3"

    actions = ET.SubElement(root, _tag("Actions"), {"Context": "Author"})
    action = ET.SubElement(actions, _tag("Exec"))
    ET.SubElement(action, _tag("Command")).text = str(pythonw)
    ET.SubElement(action, _tag("Arguments")).text = (
        f"-m vice.gfg_wake_task --schedule-id {int(schedule_id)}"
    )
    ET.SubElement(action, _tag("WorkingDirectory")).text = str(Path(ROOT).resolve())
    return ET.tostring(root, encoding="unicode")


def register_gfg_wake_task(schedule_id, scheduled_start_utc):
    """Create or replace this schedule's current-user wake task (idempotent)."""
    _windows_only()
    xml = build_gfg_wake_task_xml(schedule_id, scheduled_start_utc)
    with tempfile.TemporaryDirectory(prefix="vice-gfg-task-") as folder:
        xml_path = Path(folder) / "task.xml"
        xml_path.write_text(xml, encoding="utf-16")
        result = subprocess.run(
            [_schtasks(), "/Create", "/TN", _task_name(schedule_id), "/XML", str(xml_path), "/F"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=30, shell=False,
        )
    if result.returncode != 0:
        raise RuntimeError("Windows could not register the GFG wake task.")
    # A successful /Create exit code is not enough: query Task Scheduler back
    # so VICE never reports WakeToRun as enabled without verifying registration.
    if not gfg_wake_task_status(schedule_id).get("registered"):
        raise RuntimeError("Windows accepted the GFG task registration request but VICE could not verify that the task exists.")
    return _task_name(schedule_id)


def remove_gfg_wake_task(schedule_id):
    """Delete only the VICE task associated with this numeric schedule ID."""
    _windows_only()
    result = subprocess.run(
        [_schtasks(), "/Delete", "/TN", _task_name(schedule_id), "/F"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=30, shell=False,
    )
    if result.returncode == 0:
        return True
    # Deleting an absent task is an idempotent no-op.
    query = subprocess.run(
        [_schtasks(), "/Query", "/TN", _task_name(schedule_id)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=30, shell=False,
    )
    if query.returncode != 0:
        detail = (query.stdout + " " + query.stderr).casefold()
        if any(marker in detail for marker in ("cannot find", "does not exist", "not found")):
            return False
        raise RuntimeError("Windows could not verify removal of the GFG wake task.")
    raise RuntimeError("Windows could not remove the GFG wake task.")


def gfg_wake_task_status(schedule_id):
    _windows_only()
    result = subprocess.run(
        [_schtasks(), "/Query", "/TN", _task_name(schedule_id)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=30, shell=False,
    )
    return {"registered": result.returncode == 0, "task_name": _task_name(schedule_id)}


def enable_all_gfg_wake_tasks(schedules):
    """Reconcile eligible tasks with current paths/times; roll back new tasks on error.

    Existing tasks are replaced as well as missing tasks. This repairs stale
    interpreter paths after VICE is moved or reinstalled and refreshes changed
    trigger boundaries. Only tasks newly created in this call are removed if a
    later registration fails; a previously registered task is never deleted
    as part of rollback.
    """
    _windows_only()
    created = []
    try:
        for item in schedules:
            if not (item.get("enabled") and item.get("status") == "scheduled"):
                continue
            existed = gfg_wake_task_status(item["id"])["registered"]
            register_gfg_wake_task(item["id"], item["scheduled_start_utc"])
            if not existed:
                created.append(item["id"])
    except Exception:
        for schedule_id in reversed(created):
            try:
                remove_gfg_wake_task(schedule_id)
            except Exception:
                pass
        raise
    return created


def disable_all_gfg_wake_tasks(schedules):
    _windows_only()
    errors = []
    for item in schedules:
        try:
            remove_gfg_wake_task(item["id"])
        except Exception as exc:
            errors.append(f"schedule {item['id']}: {type(exc).__name__}")
    if errors:
        raise RuntimeError("Some GFG wake tasks could not be removed: " + ", ".join(errors))
    return True
