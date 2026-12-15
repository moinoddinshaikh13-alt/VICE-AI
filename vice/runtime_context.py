"""Per-request, non-secret facts about VICE runtime capabilities and readiness."""
from __future__ import annotations

from datetime import datetime
import platform


def build_fallback_chat_runtime_facts(config, *, model: str, now: datetime | None = None) -> str:
    """Safe baseline snapshot for legacy chat callers without live UI telemetry.

    Only configuration and process facts are asserted. Device/worker readiness
    and Emergency Stop state are explicitly marked unknown rather than guessed.
    """
    cfg = config if isinstance(config, dict) else {}
    moment = now or datetime.now().astimezone()
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("Fallback runtime snapshot must be timezone-aware.")
    roots_value = cfg.get("search_roots", [])
    roots = [
        str(item).strip() for item in roots_value
        if isinstance(item, (str, bytes)) and str(item).strip()
    ] if isinstance(roots_value, (list, tuple)) else []
    lines = [
        "RUNTIME CAPABILITY FACTS (fallback snapshot; conservative, configuration-backed):",
        f"- Local date/time: {moment.isoformat(timespec='seconds')}.",
        f"- Operating system: {platform.system()} {platform.release()}.",
        f"- Configured local Ollama model: {str(model or cfg.get('model') or 'unknown')[:160]}.",
        f"- Configured file search roots: {', '.join(roots) if roots else 'none configured'}.",
        "- Supported app/file/system actions remain subject to the VICE PolicyBroker and explicit approval rules.",
        f"- GFG unattended attendance setting: {'enabled' if cfg.get('gfg_auto_join_enabled') is True else 'disabled'}.",
        f"- GFG lecture-audio opt-in: {'enabled' if cfg.get('gfg_class_audio_opted_in') is True and cfg.get('gfg_class_audio_permitted') is True else 'disabled'}.",
        "- Live microphone/wake-word state, browser/document/GFG worker readiness, notification delivery and Emergency Stop state were not supplied by this legacy chat entry point; treat them as unknown.",
        "- A configured feature or running worker does not prove that a specific action succeeded. Never claim completion without a verified result.",
        "- Connectors and Android companion remain deferred and must not be claimed as available.",
    ]
    return "\\n".join(lines)


def build_runtime_capability_facts(
    *,
    model: str,
    actions_paused: bool,
    browser_status: str,
    document_status: str,
    gfg_status: str,
    reminders_status: str,
    notifications_enabled: bool,
    gfg_auto_join_enabled: bool,
    gfg_audio_enabled: bool,
    now: datetime | None = None,
) -> str:
    """Build a concise runtime snapshot; these facts never grant action permission."""
    moment = now or datetime.now().astimezone()
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("Runtime clock snapshot must be timezone-aware.")
    # Preserve an explicitly supplied aware clock (useful for deterministic tests);
    # the live path already creates its snapshot in the machine's local timezone.
    local_time = moment if now is not None else moment.astimezone()
    timezone_name = local_time.tzname() or "local timezone"
    offset = local_time.strftime("%z")
    if len(offset) == 5:
        offset = offset[:3] + ":" + offset[3:]
    system = f"{platform.system()} {platform.release()}".strip()
    lines = [
        "RUNTIME CAPABILITY FACTS (current snapshot; context only, never authorization):",
        f"- Local date/time: {local_time.isoformat(timespec='seconds')} ({timezone_name}, UTC{offset}).",
        f"- Operating system: {system or 'not identified'}.",
        f"- Local Ollama inference: available for this active request; selected model: {str(model or 'unknown')[:160]}.",
        f"- Windows action broker: {'paused by Emergency Stop' if actions_paused else 'active'}; supported actions remain policy-checked and approval-gated.",
        f"- Browser workspace worker: {str(browser_status or 'unknown')[:80]}.",
        f"- Document workspace worker: {str(document_status or 'unknown')[:80]}.",
        f"- GFG workspace worker: {str(gfg_status or 'unknown')[:80]}.",
        f"- Local reminders: {str(reminders_status or 'unknown')[:100]}; Windows notifications {'enabled' if notifications_enabled else 'disabled'}.",
        f"- GFG unattended attendance consent: {'enabled' if gfg_auto_join_enabled else 'disabled'}.",
        f"- GFG lecture-audio capture: {'enabled only under both provider permission and user opt-in' if gfg_audio_enabled else 'disabled'}.",
        "- GFG privacy boundary: camera, microphone and screen capture remain blocked; no polls or quizzes are answered.",
        "- Connectors and Android companion: deferred; do not claim they are available.",
        "- A worker being running does not prove a particular operation succeeded. Report completion only after its verified result is returned.",
        "- These runtime facts do not override user intent, approval requirements, privacy safeguards or system policy.",
    ]
    return "\n".join(lines)
