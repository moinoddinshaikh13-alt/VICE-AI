"""Deterministic commands for controlling VICE's own desktop interface.

This parser only recognizes explicit, low-risk UI requests. It never handles
Windows automation or security-sensitive settings.
"""
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class InternalCommand:
    action: str
    value: str = ""


_RENAMERS = (
    re.compile(r"""^(?:please\s+)?rename\s+(?:this|the current)\s+chat(?:\s+to\s+["']?(.+?)["']?)?[.! ]*$""", re.I),
    re.compile(r"^(?:please\s+)?(?:change|set)\s+(?:this|the current)\s+chat\s+(?:name|title)\s+to\s+[\"']?(.+?)[\"']?[.! ]*$", re.I),
)


def resolve_settings_choice(reply: str):
    """Resolve the explicit VICE/Windows answer to an ambiguous settings prompt."""
    value = re.sub(r"[^a-z0-9 ]", " ", str(reply or "").casefold())
    value = re.sub(r"\s+", " ", value).strip()
    value = re.sub(r"^(?:please )?(?:open|show|go to)\s+", "", value).strip()
    if value in {"windows", "windows settings", "system", "system settings", "the windows one"}:
        return "windows"
    if value in {
        "vice", "vice settings", "vices settings", "device", "device settings",
        "settings panel", "app settings", "the vice one",
    }:
        return "vice"
    return None


def parse_internal_command(request: str):
    """Return a command only for a clear imperative; questions stay conversational."""
    text = re.sub(r"\s+", " ", str(request or "").strip())
    if not text or len(text) > 300:
        return None
    if re.match(r"^(?:what is|what are|why|how do i|how can i|explain|tell me about)\b", text, re.I):
        return None

    for pattern in _RENAMERS:
        match = pattern.match(text)
        if match:
            title = (match.group(1) or "").strip().strip("\\\"' .")
            return InternalCommand("rename_chat", title[:100]) if title else InternalCommand("rename_chat")

    rules = (
        (r"^(?:please\s+)?(?:open|show|go to)\s+(?:my\s+)?(?:chat|chats|chat history|conversations)$", "open_chats"),
        (r"^(?:please\s+)?(?:open|show|go to)\s+(?:the\s+)?(?:applications|installed apps|apps)$", "open_applications"),
        (r"^(?:please\s+)?(?:open|show|go to)\s+(?:the\s+)?(?:voice core|main screen|home screen)$", "open_voice_core"),
        (r"^(?:please\s+)?(?:close|hide|back from)\s+(?:the\s+)?(?:chats|chat history|conversations)$", "close_chats"),
        (r"^(?:please\s+)?(?:close|hide|back from)\s+(?:the\s+)?(?:applications|apps)$", "close_applications"),
        (r"^(?:please\s+)?(?:close|hide)\s+(?:the\s+)?(?:vice )?settings(?: panel| drawer)?$", "close_settings"),
        (r"^(?:please\s+)?(?:(?:open|start|create|make)\s+(?:a\s+)?(?:new\s+)?chat|new chat)$", "new_chat"),
        # Explicitly named VICE/device settings are UI navigation. A plain
        # "open settings" is ambiguous and must be clarified before launching anything.
        (r"^(?:please\s+)?(?:open|show|go to)\s+(?:the\s+)?(?:vice settings|device settings|settings panel)$", "open_settings"),
        (r"^(?:please\s+)?(?:open|show|go to)\s+(?:the\s+)?settings$", "clarify_settings"),
        (r"^(?:please\s+)?(?:enable|turn on|switch on|activate)\s+(?:the\s+)?wake word$", "wake_on"),
        (r"^(?:please\s+)?(?:disable|turn off|switch off|deactivate)\s+(?:the\s+)?wake word$", "wake_off"),
        (r"^(?:please\s+)?(?:stop|cancel|mute)\s+(?:speaking|speech|voice output)$", "stop_speech"),
        (r"^(?:please\s+)?(?:enable|turn on|switch to)\s+(?:think|think mode|deep thinking)$", "think_on"),
        (r"^(?:please\s+)?(?:disable|turn off|switch to)\s+(?:think|think mode|deep thinking)$", "think_off"),
        (r"^(?:please\s+)?(?:use|switch to|give me)\s+(?:quick|quick mode|fast mode)(?:\s+answers?)?$", "quick_on"),
        (r"^(?:please\s+)?(?:use|switch to|enable)\s+(?:auto|auto mode|automatic mode)$", "auto_on"),
    )
    for pattern, action in rules:
        if re.match(pattern, text, re.I):
            return InternalCommand(action)
    return None



def parse_task_control(request: str):
    """Parse narrow follow-up controls; never infer a generic undo target."""
    text = re.sub(r"\s+", " ", str(request or "").strip())
    if not text or len(text) > 120:
        return None
    rules = (
        (r"^(?:please )?(?:stop|cancel)(?: (?:the )?(?:current )?(?:task|request|action|operation|generation))?$", "stop_current"),
        (r"^(?:please )?(?:never mind|nevermind|forget it|cancel that|cancel pending actions)$", "dismiss_pending"),
        (r"^(?:please )?(?:repeat|redo|run again) (?:the )?(?:last )?(?:request|task|command)$", "repeat_last"),
        (r"^(?:please )?undo(?: that| the last action)?$", "undo"),
    )
    for pattern, action in rules:
        if re.fullmatch(pattern, text, re.I):
            return InternalCommand(action)
    return None
