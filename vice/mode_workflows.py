"""Shared state coordinator for VICE desktop environment modes.

Modes are workflows over the existing VICE assistant and services, not separate
assistants. This module owns transition/session state only; platform actions stay
in their existing services and are injected by the desktop UI.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


MODE_IDS = frozenset({"standard", "gaming", "work", "study", "coding", "relax"})

# Stable identifiers make mode workflow coverage reviewable and testable.
MODE_STEPS = {
    "standard": ("shared_conversation", "capability_aware_actions"),
    "gaming": ("checkpoint_scheduler", "unload_models", "launch_selected_game", "verify_game_window"),
    "work": ("open_chatgpt", "open_vscode", "arrange_or_explain_layout"),
    "study": ("preserve_focus_timer", "start_or_resume_focus_timer"),
    "coding": ("enable_reasoning", "open_vscode", "select_project_context"),
    "relax": ("apply_reversible_power_profile", "open_videos_folder", "expose_installed_media_controls"),
}


@dataclass(frozen=True)
class ModeTransition:
    previous_mode: str
    target_mode: str
    previous_session: dict[str, Any] | None
    restore_snapshot: dict[str, Any] | None
    changed: bool


class ModeWorkflowCoordinator:
    """Keep one shared mode session and make transitions reversible.

    The first non-standard mode captures the user's prior environment. Switching
    between non-standard modes retains that original snapshot. Returning to
    Standard returns the snapshot to the caller for restoration.
    """

    def __init__(self, active_mode: str = "standard", session: dict | None = None):
        value = str(active_mode or "standard").strip().casefold()
        self.active_mode = value if value in MODE_IDS else "standard"
        self._session = dict(session) if isinstance(session, dict) else None

    @property
    def session(self):
        return dict(self._session) if self._session is not None else None

    def begin_transition(self, target_mode: str, snapshot: dict | None = None) -> ModeTransition:
        target = str(target_mode or "").strip().casefold()
        if target not in MODE_IDS:
            raise ValueError("Unsupported VICE desktop mode.")
        previous_mode = self.active_mode
        previous_session = self.session
        if target == previous_mode:
            return ModeTransition(previous_mode, target, previous_session, None, False)

        restore_snapshot = None
        if target == "standard":
            restore_snapshot = self.session
            self._session = None
        elif self._session is None:
            self._session = dict(snapshot) if isinstance(snapshot, dict) else {}
        self.active_mode = target
        return ModeTransition(
            previous_mode, target, previous_session, restore_snapshot, True
        )

    def rollback(self, transition: ModeTransition) -> None:
        """Restore coordinator state when a transition's required step fails."""
        if not isinstance(transition, ModeTransition):
            raise TypeError("A valid mode transition token is required.")
        self.active_mode = transition.previous_mode
        self._session = (
            dict(transition.previous_session)
            if transition.previous_session is not None else None
        )

    def reset_to_standard(self) -> dict[str, Any] | None:
        """Clear a stale in-memory mode and return any recoverable session snapshot."""
        snapshot = self.session
        self.active_mode = "standard"
        self._session = None
        return snapshot
