"""Safe bridge between GFG browser discovery and the persistent class state machine.

This module deliberately stops at CLASS_FOUND. It does not click Join, change
camera/microphone controls, authorize audio, or record a lecture.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .gfg_companion import GFGClassWorkflow, GFGWorkflowError
from .gfg_scheduler import get_gfg_schedule, set_gfg_schedule_state


_BLOCKED_PAGE_STATES = {"AUTHENTICATION_REQUIRED", "NEEDS_USER_ACTION", "BROWSER_CLOSED"}


def _scheduled_datetime(schedule):
    utc_start = datetime.fromisoformat(
        schedule["scheduled_start_utc"].replace("Z", "+00:00")
    )
    offset = str(schedule["display_offset"])
    if len(offset) != 5 or offset[0] not in {"+", "-"} or not offset[1:].isdigit():
        raise ValueError("Saved GFG schedule has an invalid UTC offset.")
    minutes = int(offset[1:3]) * 60 + int(offset[3:5])
    if minutes > 14 * 60:
        raise ValueError("Saved GFG schedule UTC offset is out of range.")
    if offset[0] == "-":
        minutes = -minutes
    return utc_start.astimezone(timezone(timedelta(minutes=minutes)))


def _needs_user(workflow, schedule_id, message):
    if workflow.state not in {"NEEDS_USER_ACTION", "FAILED", "CANCELLED"}:
        workflow.require_user_action(message)
    set_gfg_schedule_state(schedule_id, "needs_user_action", workflow_run_id=workflow.run_id)
    return {
        "state": "NEEDS_USER_ACTION",
        "schedule_id": int(schedule_id),
        "workflow_run_id": workflow.run_id,
        "message": str(message)[:500],
        "automatic_join": False,
    }


def prepare_scheduled_class(schedule_id, browser_companion, *, workflow_factory=None,
                            workflow_resumer=None):
    """Discover and verify a scheduled class, then stop before any join action."""
    schedule = get_gfg_schedule(schedule_id)
    if not schedule:
        raise ValueError("GFG schedule was not found.")
    if not schedule["enabled"] or schedule["status"] in {"cancelled", "completed", "failed"}:
        raise ValueError("This GFG schedule is disabled or terminal.")
    start = _scheduled_datetime(schedule)

    if schedule["status"] == "class_found":
        return {
            "state": "CLASS_FOUND", "schedule_id": int(schedule_id),
            "workflow_run_id": schedule["workflow_run_id"],
            "message": "This class was already verified. No browser action was repeated.",
            "automatic_join": False,
        }

    if schedule["workflow_run_id"]:
        resume = workflow_resumer or GFGClassWorkflow.resume
        workflow = resume(schedule["workflow_run_id"])
        if workflow.state == "CLASS_FOUND":
            return {
                "state": "CLASS_FOUND", "schedule_id": int(schedule_id),
                "workflow_run_id": workflow.run_id,
                "message": "This class was already verified. No browser action was repeated.",
                "automatic_join": False,
            }
        if workflow.state != "NEEDS_USER_ACTION":
            return {
                "state": workflow.state, "schedule_id": int(schedule_id),
                "workflow_run_id": workflow.run_id,
                "message": "An existing class workflow is active. Inspect its task history before continuing.",
                "automatic_join": False,
            }
        workflow.transition("BROWSER_OPENING", "User requested a fresh GFG discovery attempt.")
        set_gfg_schedule_state(schedule_id, "preparing", workflow_run_id=workflow.run_id)
    else:
        factory = workflow_factory or GFGClassWorkflow.create
        workflow = factory(
            schedule["course_name"], schedule["class_title"], start,
        )
        set_gfg_schedule_state(schedule_id, "preparing", workflow_run_id=workflow.run_id)
        workflow.transition("PREPARING", "Scheduled GFG class preparation started.")
        workflow.transition("BROWSER_OPENING", "Opening the VICE-owned GFG browser session.")

    try:
        page = browser_companion.open_dashboard()
        workflow.transition("AUTHENTICATION_CHECK", "Checking the GFG sign-in state.")
        if page.get("state") in _BLOCKED_PAGE_STATES:
            return _needs_user(
                workflow, schedule_id,
                page.get("message") or "Sign in manually or resolve the browser prompt, then retry preparation.",
            )

        workflow.transition("DASHBOARD_OPEN", "GFG origin opened and inspected.")
        courses = browser_companion.open_my_courses()
        if courses.get("state") in _BLOCKED_PAGE_STATES:
            return _needs_user(
                workflow, schedule_id,
                courses.get("message") or "VICE could not safely open My Courses.",
            )

        course = browser_companion.open_course(schedule["course_name"])
        if course.get("state") in _BLOCKED_PAGE_STATES:
            return _needs_user(
                workflow, schedule_id,
                course.get("message") or "VICE could not identify one exact course link.",
            )
        workflow.transition("COURSE_FOUND", "One exact same-site course link was opened.")

        class_result = browser_companion.inspect_scheduled_class(
            schedule["class_title"], start,
        )
        if class_result.get("state") != "CLASS_DETAILS_MATCHED":
            return _needs_user(
                workflow, schedule_id,
                class_result.get("message") or "Class title, date and time were not all verified.",
            )
        workflow.transition(
            "CLASS_FOUND",
            "Visible class title, date and time all matched the saved schedule.",
        )
        set_gfg_schedule_state(schedule_id, "class_found", workflow_run_id=workflow.run_id)
        return {
            "state": "CLASS_FOUND",
            "schedule_id": int(schedule_id),
            "workflow_run_id": workflow.run_id,
            "course": schedule["course_name"],
            "class_title": schedule["class_title"],
            "scheduled_start_utc": schedule["scheduled_start_utc"],
            "message": "Class details verified in the VICE browser. Joining remains a separate, disabled stage.",
            "automatic_join": False,
        }
    except GFGWorkflowError:
        raise
    except Exception as exc:
        # Do not persist arbitrary browser exceptions: they may contain page URLs.
        return _needs_user(
            workflow, schedule_id,
            f"GFG preparation stopped safely ({type(exc).__name__}). Inspect the browser and retry.",
        )
