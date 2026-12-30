"""Canonical application discovery, identity, approval, and window-operation facade.

ApplicationManager is the single application-facing boundary used by the desktop
backend. It delegates policy decisions to the existing PolicyBroker and routes
approved side effects through VICE's established executor and cancellation token.
"""
from __future__ import annotations

from typing import Iterable

from .app_catalog import (
    add_application_alias,
    discover_applications,
    get_application_aliases,
    remove_application_alias,
    resolve_application,
    resolve_application_identity,
)
from .policy import PolicyBroker


class ApplicationManager:
    """Own canonical app/game lookup and approved app/window operation routing."""

    def __init__(self, policy: PolicyBroker | None = None, *, coordinator=None):
        if policy is not None and coordinator is not None and policy.coordinator is not coordinator:
            raise ValueError("ApplicationManager and PolicyBroker must share one cancellation coordinator.")
        self.policy = policy or PolicyBroker(coordinator=coordinator)
        self.coordinator = self.policy.coordinator

    def discover(self, *, refresh: bool = False, progress_callback=None) -> list[dict]:
        """Return defensive canonical records for installed apps and games."""
        return discover_applications(refresh=refresh, progress_callback=progress_callback)

    def resolve(self, query: str, records: Iterable[dict] | None = None):
        """Resolve an app/game name, alias, or bounded fuzzy query without guessing."""
        return resolve_application(query, list(records) if records is not None else None)

    def resolve_identity(self, identity: str, records: Iterable[dict] | None = None):
        """Resolve a stable catalog identity or return a stale result."""
        return resolve_application_identity(identity, list(records) if records is not None else None)

    def add_alias(self, record: dict, alias: str, records: Iterable[dict]) -> bool:
        return add_application_alias(record, alias, list(records))

    def get_aliases(self, record: dict) -> tuple[str, ...]:
        return get_application_aliases(record)

    def remove_alias(self, record: dict, alias: str) -> bool:
        return remove_application_alias(record, alias)

    def propose_launch(self, query: str, records: Iterable[dict] | None = None):
        """Resolve one unique installed target and create an approval-bound proposal."""
        resolution = self.resolve(query, records)
        if resolution.status != "matched" or not resolution.application:
            return resolution, None
        application = resolution.application
        return resolution, self.propose_launch_record(application, query)

    def propose_launch_record(self, application: dict, query: str = ""):
        """Create an approval proposal from one already-resolved catalog record."""
        if not isinstance(application, dict):
            raise ValueError("A resolved application record is required.")
        raw = application.get("cmd", application.get("command", ()))
        command = (
            [str(value).strip() for value in raw if str(value).strip()]
            if isinstance(raw, (list, tuple)) else [str(raw).strip()] if raw else []
        )
        if not command or not command[0]:
            return None
        return self.policy.propose_open(
            str(application.get("name") or query or "Application").strip(), command
        )

    def propose_window_action(self, action: str, query: str, window_identity=None):
        """Create an approval bound to one live HWND/PID/process/AUMID identity."""
        return self.policy.propose_window_action(
            action, query, window_identity=window_identity
        )

    def visible_windows(self):
        from .system_controls import list_visible_windows
        return list_visible_windows()

    def resolve_window(self, query: str, preferred_identity=None):
        from .system_controls import resolve_visible_window
        return resolve_visible_window(query, preferred_identity=preferred_identity)

    def execute_approved(self, proposal, cancel_token=None, *, executor=None):
        """Execute only a proposal from this manager's policy generation."""
        if proposal is None:
            raise ValueError("An approved application proposal is required.")
        if proposal.operation not in {"open_application", "window_action"}:
            raise PermissionError("ApplicationManager only executes application and window operations.")
        if proposal.generation != self.coordinator.generation or self.coordinator.stopped:
            raise InterruptedError("The approved application action was invalidated by Emergency Stop.")
        token = cancel_token or self.coordinator.execution_token(generation=proposal.generation)
        if token.is_set():
            raise InterruptedError("The approved application action was cancelled.")
        # Import lazily to avoid coupling the application catalog to the broad
        # action executor during module initialization.
        if executor is None:
            from .agent import execute_approved as executor
        return executor(proposal, cancel_event=token)
