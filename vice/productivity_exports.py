"""Local calendar and email-draft exports; nothing is sent automatically."""
from datetime import datetime, timezone
from pathlib import Path
import json


def _ics_escape(value):
    return str(value).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def export_calendar_event(title, start_iso, end_iso, destination, description=""):
    start = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
    end = datetime.fromisoformat(end_iso.replace("Z", "+00:00"))
    if start.tzinfo is None or end.tzinfo is None or end <= start:
        raise ValueError("Start/end must include timezone offsets and end must be later than start.")
    target = Path(destination).expanduser().resolve()
    if target.exists():
        raise FileExistsError("Destination exists; VICE never overwrites exports.")
    target.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    body = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//VICE AI//Local Calendar Export//EN", "BEGIN:VEVENT",
            f"UID:{stamp}-{abs(hash((title, start_iso))) & 0xffffffff:x}@vice.local",
            f"DTSTAMP:{stamp}", f"DTSTART:{start.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
            f"DTEND:{end.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
            f"SUMMARY:{_ics_escape(title)}", f"DESCRIPTION:{_ics_escape(description)}", "END:VEVENT", "END:VCALENDAR", ""]
    target.write_text("\r\n".join(body), encoding="utf-8")
    return target


def export_email_draft(to, subject, body, destination):
    # Draft only: RFC 822 .eml file. No SMTP/network action is performed.
    from email.message import EmailMessage
    target = Path(destination).expanduser().resolve()
    if target.exists():
        raise FileExistsError("Destination exists; VICE never overwrites exports.")
    if len(to) > 500 or len(subject) > 500 or len(body) > 20000:
        raise ValueError("Email draft exceeds a safe field length.")
    message = EmailMessage()
    if to.strip():
        message["To"] = to.strip()
    message["Subject"] = subject.strip()
    message.set_content(body)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(message.as_bytes())
    return target
