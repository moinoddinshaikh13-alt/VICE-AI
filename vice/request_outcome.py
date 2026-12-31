"""Typed, tuple-compatible outcomes for the shared Chat/Voice request pipeline.

The first two tuple fields preserve the existing (message, action_note) contract.
"""
from __future__ import annotations


class RequestOutcome(tuple):
    """A typed request result that remains compatible with two-value unpacking."""

    KINDS = frozenset({
        "chat", "answer", "action_plan", "clarification",
        "unsupported_capability", "policy_blocked", "unavailable_service",
        "cancelled", "error", "self_interface",
    })

    def __new__(cls, kind, message, action_note="", *, reason_code=None):
        normalized = str(kind or "").strip().casefold()
        if normalized not in cls.KINDS:
            raise ValueError(f"Unsupported request outcome kind: {kind!r}")
        instance = tuple.__new__(cls, (str(message or ""), str(action_note or "")))
        instance.kind = normalized
        instance.reason_code = str(reason_code).strip().casefold() if reason_code is not None else ""
        return instance

    @property
    def message(self):
        return self[0]

    @property
    def action_note(self):
        return self[1]

    @property
    def action_status(self):
        """Canonical action lifecycle state, separate from request classification."""
        from vice.action_outcome import ActionOutcomeStatus
        mapping = {
            "action_plan": ActionOutcomeStatus.PENDING_APPROVAL,
            "unsupported_capability": ActionOutcomeStatus.UNSUPPORTED,
            "policy_blocked": ActionOutcomeStatus.FAILED,
            "unavailable_service": ActionOutcomeStatus.FAILED,
            "cancelled": ActionOutcomeStatus.CANCELLED,
            "error": ActionOutcomeStatus.FAILED,
        }
        if self.kind == "error" and self.reason_code == "action_unverified":
            return ActionOutcomeStatus.ACCEPTED_UNVERIFIED
        if self.kind == "clarification" and self.reason_code == "ambiguous_target":
            return ActionOutcomeStatus.AMBIGUOUS
        return mapping.get(self.kind)

    def as_dict(self):
        return {
            "kind": self.kind,
            "message": self.message,
            "action_note": self.action_note,
            "reason_code": self.reason_code,
        }

    @classmethod
    def from_legacy(cls, message, action_note=""):
        """Classify the broker's existing two-field result without parsing UI text."""
        text = str(message or "")
        note = str(action_note or "").strip()
        lowered_note = note.casefold()
        lowered_text = text.casefold()

        ambiguous_target = any(marker in lowered_text for marker in (
            "multiple installed applications match",
            "multiple games match",
            "multiple possible targets",
            "ambiguous target",
            "matches multiple installed",
        ))
        if note.startswith("SELF_UI:"):
            kind = "self_interface"
        elif ambiguous_target:
            kind = "clarification"
        elif note.startswith(("TASK_PLAN:", "APP_LAUNCH:")):
            kind = "action_plan"
        elif note == "TASK_CANCELLED":
            kind = "cancelled"
        elif note.startswith("REQUEST_"):
            requested_kind = note[len("REQUEST_"):].casefold()
            kind = requested_kind if requested_kind in cls.KINDS else "error"
        elif any(marker in lowered_note for marker in (
            "clarification", "needs an id", "needs a chat", "needs text", "needs a workspace",
        )):
            kind = "clarification"
        elif "unavailable" in lowered_note or "could not reach the local ai service" in lowered_text:
            kind = "unavailable_service"
        elif note == "Unknown command" or "unsupported" in lowered_note:
            kind = "unsupported_capability"
        elif note in {"Emergency Stop", "Previous task needs inspection"}:
            kind = "policy_blocked"
        elif note == "Action not executed":
            if any(word in lowered_text for word in ("policy", "blocked", "approval required", "permission denied")):
                kind = "policy_blocked"
            elif any(word in lowered_text for word in ("unsupported capability", "not supported in this interface")):
                kind = "unsupported_capability"
            elif any(word in lowered_text for word in ("service unavailable", "could not connect", "not installed")):
                kind = "unavailable_service"
            else:
                kind = "error"
        elif any(word in lowered_note for word in (
            "failed", "not saved", "not executed", "invalid", "rejected", "not updated",
        )):
            kind = "error"
        elif not note:
            kind = "clarification" if "i didn't catch that" in lowered_text else "chat"
        else:
            kind = "answer"

        if ambiguous_target:
            reason = "ambiguous_target"
        elif note.startswith("SELF_UI:"):
            reason = "self_interface"
        elif note.startswith("TASK_PLAN:"):
            reason = "action_plan"
        elif note.startswith("APP_LAUNCH:"):
            reason = "app_launch"
        elif note == "TASK_CANCELLED":
            reason = "cancelled"
        else:
            # Keep diagnostic metadata short and never copy plan JSON, paths or payloads.
            reason = lowered_note.replace(" ", "_")[:80] if note else ""
        return cls(kind, text, note, reason_code=reason)

    @classmethod
    def from_exception(cls, error):
        """Convert a worker exception into a safe, typed failure outcome."""
        from vice.action_feedback import safe_user_error

        if isinstance(error, InterruptedError):
            return cls("cancelled", safe_user_error(error), "REQUEST_CANCELLED", reason_code="interrupted")
        if type(error).__name__ == "ActionVerificationError":
            return cls("error", safe_user_error(error), "REQUEST_UNVERIFIED", reason_code="action_unverified")
        if isinstance(error, PermissionError):
            return cls("policy_blocked", safe_user_error(error), "REQUEST_POLICY_BLOCKED", reason_code="permission_denied")
        raw = str(error or "").casefold()
        if any(token in raw for token in (
            "connection refused", "could not connect", "ollama is unavailable",
            "failed to connect", "service unavailable",
        )):
            return cls("unavailable_service", safe_user_error(error), "REQUEST_UNAVAILABLE_SERVICE", reason_code="service_unavailable")
        return cls("error", safe_user_error(error), "REQUEST_ERROR",
                   reason_code=type(error).__name__.casefold() if error is not None else "unknown_error")
