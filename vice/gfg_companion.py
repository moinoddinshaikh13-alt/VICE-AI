"""Fail-closed state machine for VICE's scheduled GFG class companion."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import re
from urllib.parse import urlparse

from . import database
from .workflow_store import record_step, finish_workflow, get_workflow

STATES = frozenset({
    "SCHEDULED", "PREPARING", "WAKE_REQUESTED", "BROWSER_OPENING",
    "AUTHENTICATION_CHECK", "DASHBOARD_OPEN", "COURSE_FOUND", "CLASS_FOUND",
    "CLASS_OPENING", "JOINING", "PRIVACY_CHECK", "JOIN_VERIFIED",
    "AUDIO_CAPTURE_ACTIVE", "MONITORING", "RECOVERING", "CLASS_ENDED",
    "PROCESSING_NOTES", "PDF_GENERATED", "CLEANUP", "COMPLETED",
    "NEEDS_USER_ACTION", "FAILED", "CANCELLED",
})
TERMINAL = {"COMPLETED", "FAILED", "CANCELLED"}
_ALLOWED = {
    "SCHEDULED": {"PREPARING"},
    "PREPARING": {"WAKE_REQUESTED", "BROWSER_OPENING"},
    "WAKE_REQUESTED": {"BROWSER_OPENING"},
    "BROWSER_OPENING": {"AUTHENTICATION_CHECK"},
    "AUTHENTICATION_CHECK": {"DASHBOARD_OPEN"},
    "DASHBOARD_OPEN": {"COURSE_FOUND"},
    "COURSE_FOUND": {"CLASS_FOUND"},
    "CLASS_FOUND": {"CLASS_OPENING"},
    "CLASS_OPENING": {"PRIVACY_CHECK"},
    "PRIVACY_CHECK": {"JOINING"},
    "JOINING": {"JOIN_VERIFIED"},
    "JOIN_VERIFIED": {"AUDIO_CAPTURE_ACTIVE", "MONITORING", "CLASS_ENDED", "CLEANUP"},
    "AUDIO_CAPTURE_ACTIVE": {"MONITORING", "RECOVERING", "CLASS_ENDED", "CLEANUP"},
    "MONITORING": {"RECOVERING", "CLASS_ENDED", "CLEANUP"},
    "RECOVERING": {"MONITORING", "AUDIO_CAPTURE_ACTIVE"},
    "CLASS_ENDED": {"PROCESSING_NOTES", "CLEANUP"},
    "PROCESSING_NOTES": {"PDF_GENERATED", "CLEANUP"},
    "PDF_GENERATED": {"CLEANUP"},
    "CLEANUP": {"COMPLETED"},
    "NEEDS_USER_ACTION": {"AUTHENTICATION_CHECK", "BROWSER_OPENING", "CLASS_OPENING",
                          "PRIVACY_CHECK", "MONITORING", "PROCESSING_NOTES", "CLEANUP"},
}
_SECRET = re.compile(
    r"(?i)\b(password|passcode|token|cookie|set-cookie|sessionid|secret)\b\s*[:=]\s*[^\s,;]+"
)
_AUTH = re.compile(r"(?i)\bauthorization\s*[:=]\s*(?:bearer\s+)?[^\s,;]+")


class GFGWorkflowError(RuntimeError):
    """Unsafe or invalid class-workflow operation."""


class DuplicateClassInstance(GFGWorkflowError):
    """The scheduled class instance has already been claimed."""


def _parse_start(value):
    try:
        parsed = value if isinstance(value, datetime) else datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("Class start must be an ISO-8601 date/time with timezone.") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Class start must include a timezone offset.")
    return parsed.astimezone(timezone.utc)


def class_instance_id(course, title, scheduled_start):
    start = _parse_start(scheduled_start)
    value = chr(31).join((str(course).strip().casefold(),
                           str(title).strip().casefold(), start.isoformat()))
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:24]


def _safe_detail(value):
    text = str(value or "").strip()
    text = _SECRET.sub("[REDACTED]", text)
    text = _AUTH.sub("Authorization=[REDACTED]", text)
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", text)[:500]


def create_class_run(course_name, class_title, scheduled_start):
    """Atomically claim a class instance using VICE's existing task history."""
    course, title = str(course_name or "").strip(), str(class_title or "").strip()
    if not course or len(course) > 200 or not title or len(title) > 200:
        raise ValueError("Course name and class title must each contain 1–200 characters.")
    start = _parse_start(scheduled_start)
    instance = class_instance_id(course, title, start)
    description = f"GFG_CLASS[{instance}] {course} | {title} | {start.isoformat()}"
    now = datetime.now(timezone.utc).isoformat()
    with database._db() as db:
        db.execute("BEGIN IMMEDIATE")
        existing = db.execute(
            "SELECT id,status FROM task_runs WHERE source='gfg_class' AND description=?",
            (description,),
        ).fetchone()
        if existing:
            raise DuplicateClassInstance(
                f"Class instance already has workflow run {existing[0]} ({existing[1]})."
            )
        cursor = db.execute(
            """INSERT INTO task_runs(description,source,status,created_at,updated_at,max_steps)
               VALUES(?, 'gfg_class', 'running', ?, ?, 80)""",
            (description, now, now),
        )
        return int(cursor.lastrowid), instance


class GFGClassWorkflow:
    """Auditable class lifecycle; page contents and audio never enter its event log."""

    def __init__(self, run_id, course_name, class_title, scheduled_start, *,
                 instance_id=None, event_writer=None, finish_writer=None,
                 record_initial=True):
        self.run_id = int(run_id)
        self.course_name = str(course_name).strip()[:200]
        self.class_title = str(class_title).strip()[:200]
        if not self.course_name or not self.class_title:
            raise ValueError("Course name and class title are required.")
        self.scheduled_start = _parse_start(scheduled_start)
        self.instance_id = instance_id or class_instance_id(
            self.course_name, self.class_title, self.scheduled_start
        )
        self.state = "SCHEDULED"
        self.recovery_attempts = 0
        self._recovery_return_state = "MONITORING"
        self.privacy_verified = False
        self.join_attempted = False
        self.join_verified = False
        self.joined_at = None
        self.class_url = ""
        self.class_ended_at = None
        self.audio_capture_authorized = False
        self.notes_generated = False
        self.pdf_generated = False
        self.cleanup_completed = False
        self._write = event_writer or record_step
        self._finish = finish_writer or finish_workflow
        if record_initial:
            self._record("created", "Class workflow created.")

    @classmethod
    def create(cls, course_name, class_title, scheduled_start, **kwargs):
        run_id, instance = create_class_run(course_name, class_title, scheduled_start)
        return cls(run_id, course_name, class_title, scheduled_start,
                   instance_id=instance, **kwargs)

    def _record(self, event, detail, status="completed", error=""):
        payload = {
            "state": self.state, "event": event, "detail": _safe_detail(detail),
            "recovery_attempt": self.recovery_attempts,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        if event == "created":
            payload.update({
                "course_name": self.course_name, "class_title": self.class_title,
                "scheduled_start": self.scheduled_start.isoformat(),
                "instance_id": self.instance_id,
            })
        if event == "class_page_verified":
            payload["class_url"] = self.class_url
        self._write(self.run_id, "gfg_state", self.instance_id, status,
                    json.dumps(payload, ensure_ascii=False)[:2000], _safe_detail(error))

    def transition(self, target, detail=""):
        target = str(target or "").strip().upper()
        if target not in STATES:
            raise GFGWorkflowError(f"Unknown GFG state: {target}")
        if self.state in TERMINAL:
            raise GFGWorkflowError(f"Workflow is terminal in {self.state}.")
        if target not in _ALLOWED.get(self.state, set()) and target not in {
            "NEEDS_USER_ACTION", "FAILED", "CANCELLED"
        }:
            raise GFGWorkflowError(f"Invalid transition: {self.state} -> {target}.")
        if target == "JOINING" and not self.privacy_verified:
            raise GFGWorkflowError("Privacy protections for camera, microphone, media access and screen capture must be verified before clicking Join.")
        if target == "JOIN_VERIFIED" and not self.privacy_verified:
            raise GFGWorkflowError("Privacy protections for camera, microphone, media access and screen capture must remain verified during attendance.")
        if target == "COMPLETED" and not self.cleanup_completed:
            raise GFGWorkflowError("Cleanup must be verified before completion.")
        previous = self.state
        self.state = target
        if target == "JOINING":
            self.join_attempted = True
        self._record("transition", f"{previous} -> {target}: {_safe_detail(detail)}")
        if target in TERMINAL:
            self._finish(self.run_id, "completed" if target == "COMPLETED" else target.lower(),
                         f"{self.course_name} — {self.class_title}: {target}")
        elif target == "NEEDS_USER_ACTION":
            self._finish(self.run_id, "needs_attention",
                         f"{self.course_name} — {self.class_title}: user action required.")
        return self.state

    def record_class_url(self, value):
        """Persist only the HTTPS GFG origin/path; never store query or fragment tokens."""
        parsed = urlparse(str(value or ""))
        host = (parsed.hostname or "").lower().rstrip(".")
        if parsed.scheme != "https" or not (
            host == "geeksforgeeks.org" or host.endswith(".geeksforgeeks.org")
        ) or parsed.username or parsed.password or parsed.port not in (None, 443):
            raise GFGWorkflowError("The class page URL must be a clean HTTPS GeeksforGeeks URL.")
        path = parsed.path or "/"
        if len(path) > 500 or re.search(r"(?i)(password|passwd|token|secret|sessionid|auth)", path):
            raise GFGWorkflowError("The class page path contains a sensitive-looking segment.")
        self.class_url = f"https://{host}{path}"
        self._record("class_page_verified", "Verified GFG class page path saved without query or fragment.")
        return self.class_url

    def verify_privacy(self, *, camera_enabled, microphone_muted,
                      media_access_blocked=None, screen_capture_blocked=None):
        if self.state not in {"PRIVACY_CHECK", "JOINING"}:
            raise GFGWorkflowError("Privacy must be checked before Join and rechecked after the attempt.")
        privacy_evidence = (camera_enabled, microphone_muted,
                            media_access_blocked, screen_capture_blocked)
        if any(not isinstance(value, bool) for value in privacy_evidence):
            raise ValueError(
                "Explicit boolean camera, microphone, media-access and screen-capture evidence is required."
            )
        if (camera_enabled or not microphone_muted
                or not media_access_blocked or not screen_capture_blocked):
            self._record("privacy_check_failed",
                         "Camera, microphone, media-access or screen-capture privacy guard failed; leave the class.",
                         status="failed", error="Privacy safeguard failed.")
            self.transition("NEEDS_USER_ACTION", "Privacy safeguard failed; stop and leave.")
            return False
        self.privacy_verified = True
        self._record("privacy_verified", "Camera disabled, microphone muted, media access blocked and screen capture blocked.")
        return True

    def verify_joined(self, evidence):
        if self.state != "JOINING" or not self.privacy_verified or not self.join_attempted:
            raise GFGWorkflowError("Verify privacy and make the single Join attempt before verifying attendance.")
        if not isinstance(evidence, dict):
            raise ValueError("Join evidence must be a mapping of explicit UI signals.")
        room = evidence.get("room_visible") is True
        signal = any(evidence.get(k) is True for k in (
            "session_indicator", "join_control_gone", "player_active"
        ))
        if not room or not signal:
            self._record("join_verification_failed",
                         "Room and independent joined-state signal were not both verified.",
                         status="failed", error="A Join click alone is not attendance evidence.")
            self.transition("NEEDS_USER_ACTION", "Could not verify the intended class was joined.")
            return False
        self.join_verified = True
        self.joined_at = datetime.now(timezone.utc).isoformat()
        self.transition("JOIN_VERIFIED", "Room and independent joined-state evidence confirmed.")
        return True

    def authorize_audio_capture(self, *, class_audio_permitted, user_opted_in):
        if self.state != "JOIN_VERIFIED":
            raise GFGWorkflowError("Audio capture requires verified attendance.")
        if not isinstance(class_audio_permitted, bool) or not isinstance(user_opted_in, bool):
            raise ValueError("Audio permission and user opt-in must be explicit booleans.")
        allowed = class_audio_permitted and user_opted_in and self.privacy_verified
        self.audio_capture_authorized = allowed
        if allowed:
            self.transition("AUDIO_CAPTURE_ACTIVE", "Class audio processing permitted and enabled.")
        else:
            self._record("audio_capture_skipped",
                         "Audio not captured: provider permission or user opt-in absent.")
            self.transition("MONITORING", "Class attended without lecture-audio capture.")
        return allowed

    def revoke_audio_capture(self, reason="User audio-capture permission is no longer enabled."):
        """Stop future loopback capture when either required authorization is revoked."""
        if self.state not in {"AUDIO_CAPTURE_ACTIVE", "MONITORING"}:
            raise GFGWorkflowError("Audio authorization can only be revoked during class monitoring.")
        self.audio_capture_authorized = False
        if self.state == "AUDIO_CAPTURE_ACTIVE":
            self.transition("MONITORING", str(reason))
        self._record("audio_capture_revoked", str(reason))
        return True

    def abandon_audio_capture(self, reason):
        """Disable failed loopback capture without abandoning a verified class."""
        if not self.join_verified:
            raise GFGWorkflowError("Audio capture can only be abandoned after a verified class join.")
        if self.state not in {
            "AUDIO_CAPTURE_ACTIVE", "MONITORING", "RECOVERING", "NEEDS_USER_ACTION"
        }:
            raise GFGWorkflowError("Loopback capture cannot be abandoned in the current workflow state.")
        self.audio_capture_authorized = False
        self.recovery_attempts = 0
        self._recovery_return_state = "MONITORING"
        if self.state != "MONITORING":
            self.transition(
                "MONITORING",
                "Loopback audio capture was abandoned; attendance monitoring continues.",
            )
        self._record("audio_capture_abandoned", str(reason))
        return True

    def begin_monitoring(self):
        if self.state not in {"JOIN_VERIFIED", "AUDIO_CAPTURE_ACTIVE"}:
            raise GFGWorkflowError("Monitoring requires a verified joined class.")
        self.transition("MONITORING", "Session monitoring started.")

    def start_recovery(self, reason):
        if self.state not in {"MONITORING", "AUDIO_CAPTURE_ACTIVE", "RECOVERING"}:
            raise GFGWorkflowError("Recovery is only allowed during class monitoring or audio capture.")
        if self.recovery_attempts >= 3:
            self.transition("NEEDS_USER_ACTION", "Three recovery attempts exhausted.")
            return None
        self.recovery_attempts += 1
        if self.state != "RECOVERING":
            self._recovery_return_state = self.state
            self.transition("RECOVERING", f"Recovery {self.recovery_attempts}/3: {reason}")
        else:
            self._record("recovery_attempt", f"Recovery {self.recovery_attempts}/3: {_safe_detail(reason)}")
        return self.recovery_attempts

    def recovery_succeeded(self, detail=""):
        if self.state != "RECOVERING" or self.recovery_attempts < 1:
            raise GFGWorkflowError("No recovery attempt is active.")
        target = self._recovery_return_state
        if target not in {"MONITORING", "AUDIO_CAPTURE_ACTIVE"}:
            target = "MONITORING"
        self.transition(target, f"Recovery succeeded: {detail}")
        self.recovery_attempts = 0
        self._recovery_return_state = "MONITORING"
        self._record(
            "recovery_budget_reset",
            "Successful recovery reset the bounded retry counter.",
        )
    def recovery_failed(self, reason):
        if self.state != "RECOVERING" or self.recovery_attempts < 1:
            raise GFGWorkflowError("No recovery attempt is active.")
        self._record("recovery_failed", f"Attempt {self.recovery_attempts}/3 failed: {reason}",
                     status="failed", error="Bounded recovery failed.")
        if self.recovery_attempts >= 3:
            self.transition("NEEDS_USER_ACTION", "All three recovery attempts failed.")

    def confirm_class_ended(self, evidence):
        if self.state not in {"MONITORING", "AUDIO_CAPTURE_ACTIVE", "JOIN_VERIFIED"}:
            raise GFGWorkflowError("Class-end detection is invalid in the current state.")
        if not isinstance(evidence, dict):
            raise ValueError("Class-end evidence must be a mapping.")
        if not any(evidence.get(k) is True for k in (
            "class_ended_message", "session_ended", "player_completed", "page_completed"
        )):
            self._record("class_end_not_confirmed",
                         "Silence/inactivity alone cannot end a class workflow.")
            return False
        self.class_ended_at = datetime.now(timezone.utc).isoformat()
        self.transition("CLASS_ENDED", "Platform completion indicator confirmed.")
        return True

    def begin_notes_processing(self):
        self.transition("PROCESSING_NOTES", "Lecture transcript processing started.")

    def mark_notes_generated(self, detail="Structured study notes generated."):
        if self.state != "PROCESSING_NOTES":
            raise GFGWorkflowError("Notes can only be marked during note processing.")
        self.notes_generated = True
        self._record("notes_generated", detail)

    def mark_pdf_generated(self, path_summary=""):
        if self.state != "PROCESSING_NOTES" or not self.notes_generated:
            raise GFGWorkflowError("A PDF requires completed structured notes.")
        self.pdf_generated = True
        self.transition("PDF_GENERATED", f"Study PDF generated: {path_summary}")

    def begin_cleanup(self):
        if self.state not in {"CLASS_ENDED", "PROCESSING_NOTES", "PDF_GENERATED"}:
            raise GFGWorkflowError("Cleanup must follow class end or note processing.")
        self.transition("CLEANUP", "Stopping capture and cleaning automation-owned resources.")

    def mark_cleanup_completed(self, detail="Audio stopped and owned resources cleaned up."):
        if self.state != "CLEANUP":
            raise GFGWorkflowError("Cleanup is not active.")
        self.cleanup_completed = True
        self._record("cleanup_completed", detail)

    def complete(self, detail="Class workflow completed."):
        if self.state != "CLEANUP" or not self.cleanup_completed:
            raise GFGWorkflowError("Verified cleanup is required before completion.")
        if self.audio_capture_authorized and not self.pdf_generated:
            raise GFGWorkflowError("Authorized lecture capture requires notes and a PDF.")
        return self.transition("COMPLETED", detail)

    def require_user_action(self, reason):
        return self.transition("NEEDS_USER_ACTION", reason)

    def fail(self, reason):
        return self.transition("FAILED", reason)

    def cancel(self, reason="Cancelled by user."):
        return self.transition("CANCELLED", reason)

    @classmethod
    def resume(cls, run_id, *, event_writer=None, finish_writer=None):
        record = get_workflow(run_id)
        if not record or record.get("source") != "gfg_class":
            raise GFGWorkflowError("Run is not a stored GFG class workflow.")
        metadata, state = None, "SCHEDULED"
        flags = {"privacy_verified": False, "join_attempted": False, "join_verified": False,
                 "audio_capture_authorized": False, "notes_generated": False,
                 "pdf_generated": False, "cleanup_completed": False}
        attempts = 0
        recovery_return_state = "MONITORING"
        joined_at, class_ended_at = None, None
        class_url = ""
        for step in record.get("steps", []):
            if step.get("operation") != "gfg_state":
                continue
            try:
                event = json.loads(step.get("result") or "{}")
            except (TypeError, ValueError):
                continue
            if event.get("event") == "created":
                metadata = event
            elif event.get("event") == "class_page_verified":
                class_url = str(event.get("class_url") or "")
            previous_state = state
            if event.get("state") in STATES:
                state = event["state"]
                if state == "RECOVERING" and previous_state in {"MONITORING", "AUDIO_CAPTURE_ACTIVE"}:
                    recovery_return_state = previous_state
                if state == "JOIN_VERIFIED":
                    joined_at = event.get("timestamp") or joined_at
                elif state == "CLASS_ENDED":
                    class_ended_at = event.get("timestamp") or class_ended_at
            if "recovery_attempt" in event:
                try:
                    attempts = max(0, int(event.get("recovery_attempt") or 0))
                except (TypeError, ValueError):
                    pass
            flags["privacy_verified"] |= event.get("event") == "privacy_verified"
            flags["join_attempted"] |= event.get("state") in {
                "JOINING", "JOIN_VERIFIED", "AUDIO_CAPTURE_ACTIVE", "MONITORING",
                "RECOVERING", "CLASS_ENDED", "PROCESSING_NOTES", "PDF_GENERATED",
                "CLEANUP", "COMPLETED",
            }
            flags["join_verified"] |= event.get("state") == "JOIN_VERIFIED"
            if event.get("event") == "audio_capture_revoked":
                flags["audio_capture_authorized"] = False
            elif event.get("state") == "AUDIO_CAPTURE_ACTIVE":
                flags["audio_capture_authorized"] = True
            flags["notes_generated"] |= event.get("event") == "notes_generated"
            flags["pdf_generated"] |= event.get("state") == "PDF_GENERATED"
            flags["cleanup_completed"] |= event.get("event") == "cleanup_completed"
        if not metadata:
            raise GFGWorkflowError("Stored GFG workflow metadata is missing.")
        if state in TERMINAL:
            raise GFGWorkflowError(f"Cannot resume terminal workflow {state}.")
        session = cls(
            run_id, metadata["course_name"], metadata["class_title"],
            metadata["scheduled_start"], instance_id=metadata["instance_id"],
            event_writer=event_writer, finish_writer=finish_writer, record_initial=False,
        )
        session.state, session.recovery_attempts = state, attempts
        session._recovery_return_state = recovery_return_state
        session.joined_at, session.class_ended_at = joined_at, class_ended_at
        session.class_url = class_url
        for key, value in flags.items():
            setattr(session, key, value)
        with database._db() as db:
            db.execute("UPDATE task_runs SET status='running',updated_at=? WHERE id=? AND source='gfg_class'",
                       (datetime.now(timezone.utc).isoformat(), int(run_id)))
        session._record("resumed", f"Resumed from {state}.")
        if class_url:
            session.record_class_url(class_url)
        return session
