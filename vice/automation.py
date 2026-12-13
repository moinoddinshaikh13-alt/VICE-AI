"""Local reminders. Scheduling is opt-in and stored only in the local SQLite database."""
from datetime import datetime, timezone
from . import database


def add_reminder(text: str, due_at: str) -> int:
    message = str(text).strip()
    if not message or len(message) > 500:
        raise ValueError("Reminder text must contain 1–500 characters.")
    try:
        due = datetime.fromisoformat(due_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("Use an ISO date/time, e.g. 2026-11-28T09:00:00+05:30") from exc
    if due.tzinfo is None:
        raise ValueError("Reminder time must include a timezone offset.")
    if due <= datetime.now(timezone.utc):
        raise ValueError("Reminder must be in the future.")
    return database.add_reminder(message, due.astimezone(timezone.utc).isoformat())


def due_reminders(now=None):
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    return database.claim_due_reminders(moment.astimezone(timezone.utc).isoformat())


def list_reminders():
    return database.list_reminders()


def cancel_reminder(reminder_id: int) -> bool:
    return database.cancel_reminder(reminder_id)


def update_reminder(reminder_id: int, text: str, due_at: str) -> bool:
    message = str(text).strip()
    if not message or len(message) > 500:
        raise ValueError("Reminder text must contain 1–500 characters.")
    try:
        due = datetime.fromisoformat(str(due_at).replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise ValueError("Use an ISO date/time with timezone offset.") from exc
    if due.tzinfo is None or due.utcoffset() is None:
        raise ValueError("Reminder time must include a timezone offset.")
    if due <= datetime.now(timezone.utc):
        raise ValueError("Reminder must be in the future.")
    return database.update_reminder(
        reminder_id, message, due.astimezone(timezone.utc).isoformat()
    )


def delete_reminder(reminder_id: int) -> bool:
    return database.delete_reminder(int(reminder_id))


def add_recurring_reminder(text: str, first_due_at: str, interval_minutes: int) -> int:
    message = str(text).strip()
    if not message or len(message) > 500:
        raise ValueError("Reminder text must contain 1–500 characters.")
    interval = int(interval_minutes)
    if not 1 <= interval <= 525600:
        raise ValueError("Repeat interval must be between 1 minute and 365 days.")
    try:
        due = datetime.fromisoformat(first_due_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("Use an ISO date/time with timezone offset.") from exc
    if due.tzinfo is None or due <= datetime.now(timezone.utc):
        raise ValueError("First reminder time must be in the future and include a timezone offset.")
    return database.add_recurring_reminder(message, due.astimezone(timezone.utc).isoformat(), interval)


def due_recurring_reminders(now=None):
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    return database.claim_due_recurring_reminders(moment.astimezone(timezone.utc).isoformat())


def list_recurring_reminders():
    return database.list_recurring_reminders()


def cancel_recurring_reminder(reminder_id: int) -> bool:
    return database.cancel_recurring_reminder(reminder_id)


def pause_recurring_reminder(reminder_id: int) -> bool:
    return database.pause_recurring_reminder(reminder_id)


def resume_recurring_reminder(reminder_id: int, now=None) -> bool:
    return database.resume_recurring_reminder(reminder_id, now=now)


def update_recurring_reminder(reminder_id: int, content: str, next_due_at: str, interval_minutes: int) -> bool:
    return database.update_recurring_reminder(reminder_id, content, next_due_at, interval_minutes)
