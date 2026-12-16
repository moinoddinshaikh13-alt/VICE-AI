"""Deterministic runtime capability facts for VICE's local conversation model."""
from __future__ import annotations

import re


_CAPABILITY_QUESTION = re.compile(
    r"\b(?:what can you do|what are your capabilities|what can vice do|"
    r"what can i ask you to do|what features do you have|what functions are available|"
    r"how can you help me|what can (?:you|vice) help (?:me )?with|what features are available|"
    r"what do you support|what is vice capable of|what are you able to do|"
    r"do you use (?:the )?(?:microphone|mic)|"
    r"are you using (?:(?:the|my) )?(?:microphone|mic)|are you listening|"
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

    return (
        "RUNTIME CAPABILITY FACTS — authoritative application state; never contradict these facts.\n"
        f"- Local language model: Ollama model {str(cfg.get('model') or 'configured local model')}; "
        "model responses do not themselves execute computer actions.\n"
        f"- Microphone input: wake-word state is {wake_state} {input_state} "
        "Never claim VICE does not use a microphone when wake-word or push-to-talk capture is active.\n"
        f"- File access: bounded to configured roots for supported file search/read/change actions: {root_text} "
        "This is not unrestricted access to every system file.\n"
        "- Desktop folders: VICE can propose creating a new folder in the actual Windows Desktop known-folder "
        "location when the user explicitly requests Desktop; approval is required. Other file operations "
        "remain constrained to configured roots.\n"
        "- Applications: VICE can discover installed applications and propose launching a discovered app. "
        "Launches go through the action policy; a launch request is not proof that a window appeared.\n"
        "- File actions: supported operations include bounded search/read, create folder, copy, move, rename "
        "and Recycle Bin actions. Policy checks and path validation always apply; file-modifying actions require explicit approval.\n"
        "- Reminders: VICE can save confirmed one-time reminders from clear natural-language times "
        "or the /remind command. Ordinary reminders are checked while the foreground VICE application is running. "
        f"{reminder_background} {notifications}\n"
        f"{browser_facts}"
        f"{voice_ui_fact}"
        f"- Emergency Stop: {emergency}\n"
        "- Never invent access, device state, completed actions, or unsupported abilities. If state is not "
        "confirmed, say it is not confirmed and ask the user to check VICE's live status."
    )


def resolve_capability_query(request: str, capability_context: str) -> str | None:
    """Answer direct capability/microphone questions from application facts, not model guesses."""
    text = str(request or "").strip()
    if not text or len(text) > 500 or not _CAPABILITY_QUESTION.search(text):
        return None
    return (
        "Here is VICE's current capability and device-state information:\n\n"
        + str(capability_context or "").strip()
    )
