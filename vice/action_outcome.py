"""Canonical action outcomes shared by the broker, executor and UI.

Request classification is deliberately separate from action completion. These
statuses describe the action lifecycle, never grant permission to execute it.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ActionOutcomeStatus(str, Enum):
    COMPLETED_VERIFIED = "COMPLETED_VERIFIED"
    ACCEPTED_UNVERIFIED = "ACCEPTED_UNVERIFIED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    AMBIGUOUS = "AMBIGUOUS"
    UNSUPPORTED = "UNSUPPORTED"

    # Backwards-compatible names retained as Enum aliases.
    VERIFIED_SUCCESS = "COMPLETED_VERIFIED"
    UNVERIFIED = "ACCEPTED_UNVERIFIED"
    NOT_SUPPORTED = "UNSUPPORTED"


@dataclass(frozen=True, slots=True)
class ActionOutcome:
    status: ActionOutcomeStatus
    message: str
    action_id: str = ""
    operation: str = ""
    reason_code: str = ""

    def __post_init__(self):
        if not isinstance(self.status, ActionOutcomeStatus):
            object.__setattr__(self, "status", ActionOutcomeStatus(str(self.status)))
        object.__setattr__(self, "message", str(self.message or ""))
        object.__setattr__(self, "action_id", str(self.action_id or ""))
        object.__setattr__(self, "operation", str(self.operation or ""))
        object.__setattr__(self, "reason_code", str(self.reason_code or "")[:80])

    @property
    def verified(self) -> bool:
        return self.status is ActionOutcomeStatus.COMPLETED_VERIFIED

    @classmethod
    def pending_approval(cls, message, *, action_id="", operation=""):
        return cls(ActionOutcomeStatus.PENDING_APPROVAL, message, action_id, operation, "approval_required")

    @classmethod
    def cancelled(cls, message, *, action_id="", operation="", reason_code="cancelled"):
        return cls(ActionOutcomeStatus.CANCELLED, message, action_id, operation, reason_code)

    @classmethod
    def ambiguous(cls, message, *, action_id="", operation="", reason_code="ambiguous_target"):
        return cls(ActionOutcomeStatus.AMBIGUOUS, message, action_id, operation, reason_code)

    @classmethod
    def failed(cls, message, *, action_id="", operation="", reason_code="action_failed"):
        return cls(ActionOutcomeStatus.FAILED, message, action_id, operation, reason_code)

    @classmethod
    def unsupported(cls, message, *, operation="", reason_code="unsupported"):
        return cls(ActionOutcomeStatus.UNSUPPORTED, message, operation=operation, reason_code=reason_code)

    @classmethod
    def not_supported(cls, message, *, operation="", reason_code="unsupported"):
        return cls.unsupported(message, operation=operation, reason_code=reason_code)

    @classmethod
    def from_execution_result(cls, result, *, action_id="", operation=""):
        raw_status = getattr(result, "outcome_status", None) or getattr(result, "status", None)
        if isinstance(raw_status, ActionOutcomeStatus):
            status = raw_status
        else:
            status = None
        normalized = str(getattr(raw_status, "value", raw_status) or "").strip().casefold()
        mapping = {
            "completed_verified": ActionOutcomeStatus.COMPLETED_VERIFIED,
            "verified_success": ActionOutcomeStatus.COMPLETED_VERIFIED,
            "accepted_unverified": ActionOutcomeStatus.ACCEPTED_UNVERIFIED,
            "unverified": ActionOutcomeStatus.ACCEPTED_UNVERIFIED,
            "failed": ActionOutcomeStatus.FAILED,
            "cancelled": ActionOutcomeStatus.CANCELLED,
            "canceled": ActionOutcomeStatus.CANCELLED,
            "pending_approval": ActionOutcomeStatus.PENDING_APPROVAL,
            "ambiguous": ActionOutcomeStatus.AMBIGUOUS,
            "unsupported": ActionOutcomeStatus.UNSUPPORTED,
            "not_supported": ActionOutcomeStatus.UNSUPPORTED,
        }
        status = status or mapping.get(normalized)
        if status is None:
            verified = bool(getattr(result, "verified", False))
            status = ActionOutcomeStatus.COMPLETED_VERIFIED if verified else ActionOutcomeStatus.ACCEPTED_UNVERIFIED
        reason = {
            ActionOutcomeStatus.COMPLETED_VERIFIED: "postcondition_verified",
            ActionOutcomeStatus.ACCEPTED_UNVERIFIED: "postcondition_unverified",
            ActionOutcomeStatus.FAILED: "action_failed",
            ActionOutcomeStatus.CANCELLED: "cancelled",
            ActionOutcomeStatus.PENDING_APPROVAL: "approval_required",
            ActionOutcomeStatus.AMBIGUOUS: "ambiguous_target",
            ActionOutcomeStatus.UNSUPPORTED: "unsupported",
        }[status]
        return cls(status, str(result or ""), action_id=action_id, operation=operation, reason_code=reason)
