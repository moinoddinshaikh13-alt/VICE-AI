"""Structured capability contract derived from the canonical capability registry.

The product registry says what VICE implements. This module adds explicit
prerequisites, dependencies, policy gates and verification requirements, then
combines them with live evidence without treating missing evidence as readiness.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Mapping

from vice.capabilities import CAPABILITY_REGISTRY


class CapabilityState(str, Enum):
    SUPPORTED = "supported"
    AVAILABLE = "available"
    DEGRADED = "degraded"
    PERMISSION_REQUIRED = "permission_required"
    TEMPORARILY_UNAVAILABLE = "temporarily_unavailable"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True, slots=True)
class CapabilityContract:
    category: str
    implementation_status: str
    interfaces: tuple[str, ...]
    dependencies: tuple[str, ...]
    prerequisites: tuple[str, ...]
    permission_requirement: str
    verification_method: str


# Explicit metadata for every category in CAPABILITY_REGISTRY. Keep this map
# exhaustive: tests fail when a new category is added without a contract.
_CONTRACT_METADATA = {
    "applications": ("implemented", ("windows_app_discovery", "windows_window_control"),
        ("windows_desktop_session", "application_identity_resolved"), "risk_based_action_policy",
        "new_or_matching_window_identity"),
    "files": ("implemented", ("filesystem", "configured_search_roots"),
        ("validated_path_within_allowed_roots",), "path_scope_and_risk_based_policy",
        "path_and_content_hash_or_operation_postcondition"),
    "browser": ("implemented", ("isolated_browser_worker", "network"),
        ("supported_public_page", "browser_workspace_ready"), "explicit_approval_for_state_changes",
        "current_url_and_page_state_or_explicit_unverified"),
    "voice": ("implemented", ("audio_capture", "wake_word_or_push_to_talk"),
        ("user_opted_in", "capture_stream_confirmed"), "user_opt_in_and_privacy_controls",
        "live_listener_health_and_audio_frame_state"),
    "reminders": ("implemented", ("local_reminder_store", "foreground_scheduler"),
        ("valid_time_and_persisted_reminder",), "explicit_user_request",
        "database_record_and_scheduler_status"),
    "notifications": ("implemented", ("in_app_notification_service", "optional_windows_toast"),
        ("notification_service_ready",), "notification_settings_and_user_consent",
        "notification_record_and_delivery_result"),
    "system": ("implemented", ("windows_system_controls", "windows_device_inventory"),
        ("supported_windows_version", "target_device_available"), "risk_based_policy_and_approval_for_mutations",
        "read_back_system_state_or_mark_unverified"),
    "screen": ("implemented", ("screenshot_capture", "local_ocr"),
        ("explicit_capture_request", "capture_provider_ready"), "explicit_approval_for_capture",
        "captured_image_metadata_and_ocr_result"),
    "models": ("implemented", ("ollama_client", "installed_model_inventory"),
        ("ollama_reachable", "selected_model_installed"), "explicit_model_selection_and_cloud_consent_if_applicable",
        "server_inventory_and_successful_inference"),
    "integrations": ("deferred", ("authorized_external_connection",), ("authorized_external_connection",),
        "explicit_external_account_authorization", "provider_connection_and_scoped_response"),
}


def capability_contracts() -> dict[str, CapabilityContract]:
    """Return immutable per-entry descriptors for the live product registry."""
    if set(_CONTRACT_METADATA) != set(CAPABILITY_REGISTRY):
        missing = sorted(set(CAPABILITY_REGISTRY) - set(_CONTRACT_METADATA))
        stale = sorted(set(_CONTRACT_METADATA) - set(CAPABILITY_REGISTRY))
        raise RuntimeError(f"Capability contract mismatch; missing={missing}, stale={stale}")
    result = {}
    for name, item in CAPABILITY_REGISTRY.items():
        status, dependencies, prerequisites, permission, verification = _CONTRACT_METADATA[name]
        result[name] = CapabilityContract(
            category=name,
            implementation_status=status,
            interfaces=tuple(item["interfaces"]),
            dependencies=tuple(dependencies),
            prerequisites=tuple(prerequisites),
            permission_requirement=permission,
            verification_method=verification,
        )
    return result


def resolve_capability_state(
    category: str,
    *,
    interface: str | None = None,
    dependency_states: Mapping[str, bool | None] | None = None,
    prerequisite_states: Mapping[str, bool | None] | None = None,
    permission_required: bool = False,
) -> CapabilityState:
    """Resolve a live state from explicit evidence; absent evidence means supported, not ready."""
    contract = capability_contracts().get(str(category or "").strip().casefold())
    if contract is None or contract.implementation_status != "implemented":
        return CapabilityState.UNSUPPORTED
    if interface is not None and interface not in contract.interfaces:
        return CapabilityState.UNSUPPORTED

    dependencies = dependency_states or {}
    prerequisites = prerequisite_states or {}
    dependency_values = [dependencies.get(name) for name in contract.dependencies]
    prerequisite_values = [prerequisites.get(name) for name in contract.prerequisites]

    if any(value is False for value in dependency_values + prerequisite_values):
        if any(value is True for value in dependency_values + prerequisite_values):
            return CapabilityState.DEGRADED
        return CapabilityState.TEMPORARILY_UNAVAILABLE
    if permission_required:
        return CapabilityState.PERMISSION_REQUIRED
    if all(value is True for value in dependency_values + prerequisite_values):
        return CapabilityState.AVAILABLE
    return CapabilityState.SUPPORTED
