"""Deterministic runtime capability facts for VICE's local conversation model."""
from __future__ import annotations

import re

# Single source of truth for capability-question routing and concise user-facing
# summaries. Runtime-specific readiness is added from the live fact snapshot below.
CAPABILITY_REGISTRY = {
    "applications": {
        "keywords": ("app", "apps", "application", "applications", "program", "programs", "launch"),
        "prefixes": ("- Applications:",),
        "interfaces": ("chat", "voice", "supplied_ui"),
        "task_operations": ("open_app", "window_action"),
        "summary": "Discover installed Windows applications, resolve a unique match, launch it, and control verified windows.",
    },
    "files": {
        "keywords": ("file", "files", "folder", "folders", "document", "documents", "pdf", "desktop"),
        "prefixes": ("- File access:", "- Desktop folders:", "- File actions:"),
        "interfaces": ("chat", "voice", "supplied_ui"),
        "task_operations": ("search_files", "read_file", "summarize_file", "copy_file", "move_file", "rename_file", "create_folder", "recycle_file"),
        "summary": "Search and read files and perform bounded file operations only within configured or explicitly approved locations.",
    },
    "browser": {
        "keywords": ("browser", "internet", "website", "websites", "web", "webpage", "web page", "browse", "browsing"),
        "prefixes": ("- Browser:", "- Browser workspace worker:"),
        "interfaces": ("chat", "voice", "browser_workspace"),
        "task_operations": ("open_url", "read_public_webpage"),
        "summary": "Use the isolated browser workspace for supported public-page navigation and inspection; state-changing interactions are approval-gated.",
    },
    "voice": {
        "keywords": ("voice", "microphone", "mic", "listen", "listening", "wake word", "push to talk", "push-to-talk"),
        "prefixes": ("- Microphone input:", "- Voice controls:"),
        "interfaces": ("supplied_ui", "wake_word", "push_to_talk"),
        "task_operations": (),
        "summary": "Use opt-in local wake-word and push-to-talk controls; live capture is reported only when the audio stream is confirmed.",
    },
    "reminders": {
        "keywords": ("reminder", "reminders", "alarm", "timer"),
        "prefixes": ("- Reminders:", "- Local reminders:"),
        "interfaces": ("chat", "voice", "supplied_ui"),
        "task_operations": (),
        "summary": "Save and manage local reminders; background delivery depends on the configured scheduler and whether VICE is running.",
    },
    "notifications": {
        "keywords": ("notification", "notifications", "toast"),
        "prefixes": ("- Windows notifications:", "- Reminders:", "- Local reminders:"),
        "interfaces": ("supplied_ui",),
        "task_operations": (),
        "summary": "Show in-app notifications and, when enabled, Windows toast notifications.",
    },
    "system": {
        "keywords": ("volume", "brightness", "media", "wifi", "wi-fi", "bluetooth", "system control", "computer", "pc", "laptop"),
        "prefixes": ("- System controls:", "- Windows action broker:"),
        "interfaces": ("chat", "voice", "supplied_ui"),
        "task_operations": ("system_volume", "system_brightness", "media_key", "window_action", "wifi_status", "wifi_profiles", "wifi_connect_saved_profile", "wifi_disconnect", "bluetooth_devices", "bluetooth_status", "bluetooth_set_enabled"),
        "summary": "Windows volume/brightness/media and bounded Wi-Fi/Bluetooth controls; wireless state changes require approval.",
    },
    "screen": {
        "keywords": ("screen", "screenshot", "ocr", "see my screen", "watch my screen"),
        "prefixes": ("- Screen inspection:",),
        "interfaces": ("chat", "voice", "supplied_ui"),
        "task_operations": ("capture_screenshot", "ocr_image"),
        "summary": "VICE does not continuously watch the screen; screenshot capture and local image OCR are separate, approval-gated actions.",
    },
    "models": {
        "keywords": ("model", "models", "ollama", "qwen", "think", "quick", "auto", "reasoning"),
        "prefixes": ("- Local model routing:", "- Local Ollama inference:"),
        "interfaces": ("chat", "voice", "settings"),
        "task_operations": (),
        "summary": "Use installed local Ollama models with explicit Quick, Auto and Think routing; model discovery does not download or load models.",
    },
    "integrations": {
        "keywords": ("phone", "sms", "text message", "call", "calls", "contacts", "email", "whatsapp", "cloud account", "connector", "connectors"),
        "prefixes": ("- External integrations:", "- Connectors and Android companion:"),
        "interfaces": (),
        "task_operations": (),
        "summary": "Do not assume phone or external-account access; integrations are available only when a real connection and authorization are confirmed.",
    },
}


_CAPABILITY_QUESTION = re.compile(
    r"\b(?:what can you do|what are your capabilities|what can vice do|"
    r"what can i ask you to do|what features do you have|what functions are available|"
    r"how can you help me|what can (?:you|vice) help (?:me )?with|what features are available|"
    r"what do you support|what is vice capable of|what are you able to do|"
    r"do you use (?:the )?(?:microphone|mic)|"
    r"are you using (?:(?:the|my) )?(?:microphone|mic)|are you listening|"
    r"what (?:model|models) (?:are you using|do you use)|which model|"
    r"are you using (?:qwen|ollama)|"
    r"(?:do you have access to|can you access) (?:my )?(?:phone|contacts|calls|sms|email|whatsapp)|"
    r"is (?:the )?wake word (?:on|active)|"
    r"do you have access to (?:(?:my|any|the) )?(?:system )?(?:files|desktop|computer)|"
    r"can you access (?:(?:my|any|the) )?(?:system )?(?:files|desktop|computer)|"
    r"what files can you access|where can you access files|"
    r"tum kya kar sakte ho|aap kya kar sakte ho|kya kya kar sakte ho|"
    r"mere (?:files|computer|desktop) access kar sakte ho|"
    r"mic use kar rahe ho|microphone use kar rahe ho|sun rahe ho|"
    r"(?:can|could|do|does|are|is)\s+(?:you|vice)\b.{0,100}\b"
    r"(?:able\s+to|capable of|support|provide|offer|open|launch|close|control|manage|operate|use|take|capture|read|summari[sz]e|"
    r"browse|search|files?|folders?|documents?|pdfs?|microphone|mic|listen|listening|"
    r"remind(?:ers?)?|screen|internet|camera|volume|brightness|windows?|apps?|applications?)|"
    r"(?:kya\s+(?:tum|aap|vice)|(?:tum|aap|vice))\b.{0,100}\b(?:kar\s+sakte|kar\s+sakti|kar\s+paate|"
    r"use\s+kar|open\s+kar|control\s+kar|chala\s+sakte|kar\s+sakta\s+hai|kar\s+sakti\s+hai|"
    r"support\s+karte\s+ho|support\s+karta\s+hai|support\s+karti\s+hai))\b",
    re.I,
)


def build_runtime_capability_context(
    config,
    *,
    wake_enabled=None,
    wake_listener_alive=False,
    wake_listener_listening=False,
    wake_word_stopping=False,
    push_to_talk_active=False,
    push_to_talk_starting=False,
    emergency_stopped=False,
    desktop_ui=False,
    supplied_ui=False,
):
    """Describe only capabilities and states that the application can substantiate."""
    cfg = config if isinstance(config, dict) else {}
    roots = [
        str(root).strip()
        for root in cfg.get("search_roots", [])
        if isinstance(root, (str, bytes)) and str(root).strip()
    ]
    if wake_enabled and wake_listener_alive and wake_listener_listening:
        wake_state = "ON; listener thread is alive and its microphone stream is open."
    elif wake_enabled and wake_listener_alive:
        wake_state = "ENABLED; listener thread is alive, but an active capture stream is not currently confirmed."
    elif wake_enabled:
        wake_state = "ENABLED in settings, but no live listener thread is confirmed."
    elif wake_enabled is False:
        wake_state = "OFF; no continuous wake-word microphone capture is intended."
    else:
        wake_state = "UNKNOWN; this entry point did not supply the wake-word setting."

    if emergency_stopped:
        input_state = "Emergency Stop is active; VICE has requested microphone capture shutdown and will discard any late speech result."
    elif wake_word_stopping:
        input_state = "Wake-word listening is stopping; the microphone stream remains open only until its capture thread releases the device."
    elif wake_enabled and wake_listener_alive and wake_listener_listening:
        input_state = "Wake-word listener is actively capturing from the microphone."
    elif wake_enabled and wake_listener_alive:
        input_state = "Wake-word listener is starting or recovering; active microphone capture is not yet confirmed."
    elif wake_enabled:
        input_state = "Wake-word is enabled in settings, but microphone capture is not currently confirmed."
    elif push_to_talk_active:
        input_state = "Push-to-talk capture is currently active and audio frames are arriving."
    elif push_to_talk_starting:
        input_state = "Push-to-talk was requested; the microphone stream is opening and audio frames are not yet confirmed."
    elif wake_enabled is False:
        input_state = "Wake-word listening is OFF; microphone capture may still occur when the user activates push-to-talk."
    else:
        input_state = "Microphone capture state was not supplied to this entry point; treat it as unknown."

    root_text = ", ".join(roots) if roots else "No configured search roots are currently available."
    reminder_background = (
        "The optional background workflow worker is enabled for saved workflows."
        if cfg.get("workflow_scheduler_background_enabled")
        else "The optional background workflow worker is disabled."
    )
    notifications = (
        "Windows toast notifications are enabled."
        if cfg.get("windows_notifications_enabled")
        else "Windows toast notifications are disabled; in-app reminders can still appear while VICE is open."
    )
    emergency = "ACTIVE; new approved actions are blocked." if emergency_stopped else "not active."
    if supplied_ui:
        voice_ui_fact = (
            "- Voice controls: the supplied desktop interface provides opt-in wake-word enable/disable "
            "and push-to-talk controls. Wake-word readiness is reported from the live listener health "
            "snapshot; the button state alone is not treated as proof of microphone capture.\n"
        )
        browser_facts = (
            "- Browser: VICE provides a dedicated isolated Browser Automation workspace for supported "
            "public-page navigation, inspection and approval-gated interactions. Sensitive or unsupported "
            "website actions are not executed automatically.\n"
        )
    elif desktop_ui:
        voice_ui_fact = (
            "- Voice controls: wake-word listener state is reported from the backend, but wake-word "
            "start/stop controls are not yet migrated to this interface.\n"
        )
        browser_facts = (
            "- Browser: PySide6 can open validated URLs and read supported public-page text. "
            "General-purpose interactive browsing, arbitrary page clicking and form submission "
            "are not available in this interface.\n"
        )
    else:
        voice_ui_fact = ""
        browser_facts = (
            "- Browser: VICE has an isolated browser workflow for supported public pages; state-changing website "
            "actions require explicit approval.\n"
        )

    registry_summary = "\n".join(
        f"- {key}: {item['summary']} Interfaces: {', '.join(item['interfaces']) or 'none currently exposed'}."
        for key, item in CAPABILITY_REGISTRY.items()
    )
    from vice.capability_contract import capability_contracts
    structured_contract_summary = "\n".join(
        f"- {name}: implementation={contract.implementation_status}; "
        f"interfaces={', '.join(contract.interfaces) or 'none'}; "
        f"dependencies={', '.join(contract.dependencies)}; "
        f"prerequisites={', '.join(contract.prerequisites)}; "
        f"permission={contract.permission_requirement}; "
        f"verification={contract.verification_method}."
        for name, contract in capability_contracts().items()
    )
    return (
        "RUNTIME CAPABILITY FACTS — authoritative application state; never contradict these facts.\n"
        "SUPPORTED CAPABILITY REGISTRY (product scope; runtime readiness follows):\n"
        f"{registry_summary}\n"
        "STRUCTURED CAPABILITY REQUIREMENTS (requirements are not live health or authorization):\n"
        f"{structured_contract_summary}\n"
        f"- Local language model: Ollama model {str(cfg.get('model') or 'configured local model')}; "
        "model responses do not themselves execute computer actions.\n"
        f"- Microphone input: wake-word state is {wake_state} {input_state} "
        "Never claim VICE does not use a microphone when wake-word or push-to-talk capture is active.\n"
        f"- File access: bounded to configured roots for supported file search/read/change actions: {root_text} "
        "This is not unrestricted access to every system file.\n"
        "- Desktop folders: VICE can propose creating a new folder in the actual Windows Desktop known-folder "
        "location when the user explicitly requests Desktop, subject to path validation and the same "
        "risk-based policy; other file operations remain constrained to configured roots.\n"
        "- Applications: VICE can discover installed applications, resolve a unique match, and launch a discovered app. "
        "Ordinary explicit local launches and verified window controls do not receive redundant confirmation; "
        "a launch request is not proof that a window appeared.\n"
        "- File actions: supported operations include bounded search/read, create folder, copy, move, rename "
        "and Recycle Bin actions. Configured-root/path validation and no-overwrite rules always apply; "
        "explicitly requested routine bounded local changes do not receive redundant confirmation, while "
        "Recycle Bin, destructive or sensitive actions remain approval-gated.\n"
        "- Reminders: VICE can save confirmed one-time reminders from clear natural-language times "
        "or the /remind command. Ordinary reminders are checked while the foreground VICE application is running. "
        f"{reminder_background} {notifications}\n"
        "- Windows notifications: in-app notifications are available while VICE is open; Windows toast delivery follows the setting above.\n"
        "- System controls: Windows volume/brightness/media; read-only Wi-Fi/Bluetooth inventory. Wireless state changes require approval and may be unverified; pairing/radio toggles are unsupported.\n"
        "- Screen inspection: VICE does not continuously watch the screen; screenshot capture and local OCR are explicit, approval-gated actions.\n"
        "- External integrations: this desktop session does not report a connected phone or external-account integration. Do not claim access to phone notifications, contacts, calls, SMS, email or cloud accounts unless a real authorized connection is confirmed.\n"
        f"- Local model routing: configured model {str(cfg.get('model') or 'unknown')}; Quick uses configured fast model {str(cfg.get('fast_model') or 'default')}; Think uses configured reasoning model {str(cfg.get('reasoning_model') or 'default')}; Auto selects according to request complexity and installed models. Model discovery does not load or download models.\n"
        "- Capability state: product support, current-interface exposure, service connectivity/readiness, policy permission, and verified completion are separate states. Unknown or stale state is never treated as available or complete.\n"
        f"{browser_facts}"
        f"{voice_ui_fact}"
        f"- Emergency Stop: {emergency}\n"
        "- Never invent access, device state, completed actions, or unsupported abilities. If state is not "
        "confirmed, say it is not confirmed and ask the user to check VICE's live status."
    )


def _matching_capability_categories(text: str) -> list[str]:
    normalized = " ".join(str(text or "").casefold().split())
    selected = []
    for key, item in CAPABILITY_REGISTRY.items():
        if any(
            re.search(r"(?<![a-z0-9])" + re.escape(word) + r"(?![a-z0-9])", normalized)
            for word in item["keywords"]
        ):
            selected.append(key)
    if re.search(r"\b(?:pc|computer|desktop)\b", normalized):
        for key in ("applications", "files", "system"):
            if key not in selected:
                selected.append(key)
    return selected


def _current_action_state_summary(context_lines):
    """Convert the authoritative emergency-stop fact into concise user-facing status."""
    raw = next((line for line in context_lines if line.startswith("- Emergency Stop:")), "")
    if not raw:
        return ""
    status = raw.split(":", 1)[1].strip().casefold()
    if status.startswith("active"):
        return "Current action state: Emergency Stop is active; new approved actions are blocked until resumed."
    if status.startswith("not active"):
        return "Current action state: Emergency Stop is not active."
    return "Current action state: Emergency Stop status is unknown."


def resolve_capability_query(request: str, capability_context: str) -> str | None:
    """Answer capability questions concisely from the authoritative runtime snapshot."""
    text = str(request or "").strip()
    if not text or len(text) > 500 or not _CAPABILITY_QUESTION.search(text):
        return None

    context_lines = [line.strip() for line in str(capability_context or "").splitlines() if line.strip()]
    categories = _matching_capability_categories(text)
    broad_question = bool(re.search(
        r"\b(?:what can you do|what can vice do|what are your capabilities|what features|"
        r"how can you help me|what do you support|what functions are available|"
        r"tum kya kar sakte ho|aap kya kar sakte ho|kya kya kar sakte ho)\b",
        text, re.I,
    ))

    if broad_question or not categories:
        summaries = [CAPABILITY_REGISTRY[key]["summary"] for key in (
            "applications", "files", "browser", "voice", "reminders", "system"
        )]
        answer = (
            "I can help with conversation and coding, installed Windows apps, bounded file work, "
            "the isolated browser workspace, opt-in voice controls, local reminders, and supported "
            "Windows controls.\n\n"
            + "\n".join(f"- {item}" for item in summaries)
        )
        action_state = _current_action_state_summary(context_lines)
        if action_state:
            answer += "\n\n" + action_state
        answer += (
            "\n\nSensitive, destructive, privacy-impacting or external actions remain approval-gated. "
            "I report completion only when the relevant result is verified."
        )
        return answer

    selected_lines = []
    summaries = []
    for key in categories:
        item = CAPABILITY_REGISTRY[key]
        summaries.append(item["summary"])
        for line in context_lines:
            if any(line.startswith(prefix) for prefix in item["prefixes"]) and line not in selected_lines:
                selected_lines.append(line)
    answer = " ".join(summaries)
    if selected_lines:
        answer += "\n\n" + "\n".join(selected_lines)
    else:
        answer += "\n\nThe live runtime details for this capability were not supplied, so its current readiness is unknown."
    action_state = _current_action_state_summary(context_lines)
    if action_state:
        answer += "\n\n" + action_state
    answer += "\n\nCapability does not imply permission or successful completion; VICE checks policy and verifies results separately."
    return answer
