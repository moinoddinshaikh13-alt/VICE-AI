"""Per-request, non-secret facts about VICE runtime capabilities and readiness."""
from __future__ import annotations

from datetime import datetime
import platform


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
