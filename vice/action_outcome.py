"""Canonical action outcomes shared by the broker, executor and UI.

Request classification is deliberately separate from action completion. These
statuses describe the action lifecycle, never grant permission to execute it.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ActionOutcomeStatus(str, Enum):
    VERIFIED_SUCCESS = "VERIFIED_SUCCESS"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    FAILED = "FAILED"
    NOT_SUPPORTED = "NOT_SUPPORTED"
    UNVERIFIED = "UNVERIFIED"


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
        return self.status is ActionOutcomeStatus.VERIFIED_SUCCESS

    @classmethod
    def pending_approval(cls, message, *, action_id="", operation=""):
        return cls(ActionOutcomeStatus.PENDING_APPROVAL, message, action_id, operation, "approval_required")

    @classmethod
    def failed(cls, message, *, action_id="", operation="", reason_code="action_failed"):
        return cls(ActionOutcomeStatus.FAILED, message, action_id, operation, reason_code)

    @classmethod
    def not_supported(cls, message, *, operation="", reason_code="unsupported"):
        return cls(ActionOutcomeStatus.NOT_SUPPORTED, message, operation=operation, reason_code=reason_code)

    @classmethod
    def from_execution_result(cls, result, *, action_id="", operation=""):
        verified = bool(getattr(result, "verified", False))
        return cls(
            ActionOutcomeStatus.VERIFIED_SUCCESS if verified else ActionOutcomeStatus.UNVERIFIED,
            str(result or ""),
            action_id=action_id,
            operation=operation,
            reason_code="postcondition_verified" if verified else "postcondition_unverified",
        )
