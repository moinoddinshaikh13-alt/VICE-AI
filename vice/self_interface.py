"""Typed, allowlisted commands for operating VICE's own supplied UI.

This module only parses and validates intent. It never clicks coordinates, calls
Qt widgets, launches applications or performs an action. The canonical UI
executes validated command IDs on its GUI thread.
"""
from __future__ import annotations

import re


WORKSPACES = frozenset({
    "voice", "chats", "applications", "connectors", "skills", "reminders",
    "tools", "profile", "personalization", "settings", "browser", "documents",
})
MODES = frozenset({"standard", "gaming", "study", "coding", "work", "relax"})
RESPONSE_STYLES = frozenset({"concise", "balanced", "detailed"})
QUERY_TARGETS = frozenset({"mode", "voice", "think", "workspace", "orb", "all"})

# Every supported command has a stable ID, a closed parameter set and an
# explicit emergency-stop policy. Sensitive user-data deletion also requires
# a separate native confirmation dialog in the UI.
SELF_INTERFACE_ACTIONS = {
    "navigate_workspace": {"parameters": {"workspace"}, "allow_during_emergency_stop": True},
    "open_notifications": {"parameters": set(), "allow_during_emergency_stop": True},
    "set_think_mode": {"parameters": {"enabled"}, "allow_during_emergency_stop": True},
    "set_wake_word": {"parameters": {"enabled"}, "allow_during_emergency_stop": False},
    "set_capture_mode": {"parameters": {"mode"}, "allow_during_emergency_stop": True},
    "start_voice_capture": {"parameters": set(), "allow_during_emergency_stop": False},
    "stop_voice_capture": {"parameters": set(), "allow_during_emergency_stop": True},
    "stop_speaking": {"parameters": set(), "allow_during_emergency_stop": True},
    "stop_generation": {"parameters": set(), "allow_during_emergency_stop": True},
    "set_mode": {"parameters": {"mode"}, "allow_during_emergency_stop": False},
    "set_response_style": {"parameters": {"style"}, "allow_during_emergency_stop": True},
    "adjust_speech_rate": {"parameters": {"delta"}, "allow_during_emergency_stop": True},
    "set_speech_rate": {"parameters": {"rate"}, "allow_during_emergency_stop": True},
    "set_auto_speak": {"parameters": {"enabled"}, "allow_during_emergency_stop": True},
    "new_chat": {"parameters": set(), "allow_during_emergency_stop": True},
    "select_previous_chat": {"parameters": set(), "allow_during_emergency_stop": True},
    "rename_current_chat": {"parameters": {"title", "conversation_id"}, "allow_during_emergency_stop": True},
    "delete_current_chat": {"parameters": {"conversation_id"}, "allow_during_emergency_stop": True},
    "search_chats": {"parameters": {"query"}, "allow_during_emergency_stop": True},
    "show_chat_search_results": {"parameters": {"query", "matches"}, "allow_during_emergency_stop": True},
    "minimize_window": {"parameters": set(), "allow_during_emergency_stop": True},
    "restore_window": {"parameters": set(), "allow_during_emergency_stop": True},
    "hide_window_keep_orb": {"parameters": set(), "allow_during_emergency_stop": True},
    "show_window": {"parameters": set(), "allow_during_emergency_stop": True},
    "set_orb_enabled": {"parameters": {"enabled"}, "allow_during_emergency_stop": True},
    "set_orb_size": {"parameters": {"size"}, "allow_during_emergency_stop": True},
    "adjust_orb_size": {"parameters": {"delta"}, "allow_during_emergency_stop": True},
    "move_orb_bottom_right": {"parameters": set(), "allow_during_emergency_stop": True},
    "query_state": {"parameters": {"target"}, "allow_during_emergency_stop": True},
}

_WORKSPACE_ALIASES = {
    "home": "voice", "home screen": "voice", "main screen": "voice",
    "voice": "voice", "voice workspace": "voice",
    "voice settings": "personalization", "personalization": "personalization",
    "personalisation": "personalization", "settings": "settings", "settings page": "settings",
    "recent chats": "chats", "chat history": "chats", "chats": "chats", "conversations": "chats",
    "applications": "applications", "application page": "applications", "apps page": "applications",
    "connectors": "connectors", "skills": "skills", "reminders": "reminders",
    "tools": "tools", "profile": "profile",
    "browser": "browser", "browser workspace": "browser", "vice browser": "browser",
    "documents": "documents", "documents workspace": "documents", "document workspace": "documents",
}


def _clean(text):
    value = re.sub(r"^(?:hey\s+)?vice[\s,:-]+", "", str(text or "").strip(), flags=re.I)
    return re.sub(r"\s+", " ", value).strip(" \t\r\n.!?")


def _command(action_id, **parameters):
    return {"kind": "command", "action_id": action_id, "parameters": parameters}


def is_self_interface_inventory_request(request):
    text = _clean(request).casefold()
    return bool(re.search(
        r"\b(?:what\s+can\s+you\s+control\s+in\s+your\s+(?:own\s+)?interface|"
        r"what\s+can\s+you\s+do\s+inside\s+vice|show\s+(?:your\s+)?self[- ]interface\s+commands|"
        r"list\s+(?:your\s+)?interface\s+controls|what\s+parts\s+of\s+yourself\s+can\s+you\s+control)\b",
        text,
    ))


def format_self_interface_inventory():
    return (
        "VICE can operate its own supplied interface through typed, local commands:\n"
        "• Workspaces: Voice, Chats, Applications, Connectors, Skills, Reminders, Tools, "
        "Profile, Personalization, Settings, Browser and Documents.\n"
        "• Notifications: open the history panel; notification-history queries use the shared history store.\n"
        "• Chats: create a chat, select the most recent other chat, rename or delete the current chat "
        "(deletion requires confirmation), and search local conversation titles and messages.\n"
        "• Modes: Standard, Gaming, Study, Coding, Work and Relax through the existing mode coordinator.\n"
        "• Voice: start/stop push-to-talk capture, enable/disable wake-word listening, stop speech output "
        "or generation, and switch between push-to-talk and wake-word capture.\n"
        "• Preferences: Think mode, concise/balanced/detailed response style, speech rate and automatic speech output.\n"
        "• Window and Orb: minimize/restore/hide the main window, show/hide/resize/reposition the Floating Orb.\n"
        "• State: report the active workspace, mode, Think setting, voice/listener state and Orb visibility.\n"
        "These controls use stable command IDs and verified UI state; VICE does not use arbitrary coordinate clicks. "
        "Changing its voice identity, arbitrary settings keys, signing out or exiting the application through chat "
        "is not exposed."
    )


def validate_self_interface_command(payload):
    if not isinstance(payload, dict):
        raise ValueError("Self-interface command must be an object.")
    action_id = str(payload.get("action_id") or "").strip()
    if action_id not in SELF_INTERFACE_ACTIONS:
        raise ValueError("Unknown self-interface command.")
    parameters = payload.get("parameters", {})
    if not isinstance(parameters, dict):
        raise ValueError("Self-interface parameters must be an object.")
    allowed = SELF_INTERFACE_ACTIONS[action_id]["parameters"]
    if set(parameters) - allowed:
        raise ValueError("Self-interface command contains unsupported parameters.")
    result = {"action_id": action_id, "parameters": dict(parameters)}

    if action_id == "navigate_workspace":
        workspace = str(parameters.get("workspace") or "").casefold()
        if workspace not in WORKSPACES:
            raise ValueError("That VICE workspace is not in the supported navigation inventory.")
        result["parameters"]["workspace"] = workspace
    elif action_id in {"set_think_mode", "set_wake_word", "set_auto_speak", "set_orb_enabled"}:
        if not isinstance(parameters.get("enabled"), bool):
            raise ValueError("The enabled parameter must be a boolean.")
    elif action_id == "set_capture_mode":
        mode = str(parameters.get("mode") or "").casefold()
        if mode not in {"push_to_talk", "wake_word"}:
            raise ValueError("Unsupported microphone capture mode.")
        result["parameters"]["mode"] = mode
    elif action_id == "set_mode":
        mode = str(parameters.get("mode") or "").casefold()
        if mode not in MODES:
            raise ValueError("Unsupported VICE mode.")
        result["parameters"]["mode"] = mode
    elif action_id == "set_response_style":
        style = str(parameters.get("style") or "").casefold()
        if style not in RESPONSE_STYLES:
            raise ValueError("Unsupported response style.")
        result["parameters"]["style"] = style
    elif action_id == "adjust_speech_rate":
        try:
            delta = int(parameters.get("delta"))
        except (TypeError, ValueError):
            raise ValueError("Speech-rate adjustment must be an integer step.")
        if delta not in {-2, -1, 1, 2}:
            raise ValueError("Speech-rate adjustment is outside the supported range.")
        result["parameters"]["delta"] = delta
    elif action_id == "set_speech_rate":
        try:
            rate = float(parameters.get("rate"))
        except (TypeError, ValueError):
            raise ValueError("Speech rate must be numeric.")
        if not 0.7 <= rate <= 1.5:
            raise ValueError("Speech rate must be between 0.7 and 1.5.")
        result["parameters"]["rate"] = rate
    elif action_id == "rename_current_chat":
        title = str(parameters.get("title") or "").strip()
        if not title or len(title) > 100 or any(ord(char) < 32 for char in title):
            raise ValueError("Chat title must contain 1 to 100 printable characters.")
        result["parameters"]["title"] = title
        conversation_id = parameters.get("conversation_id")
        if conversation_id is not None:
            if not str(conversation_id).isdigit() or int(conversation_id) <= 0:
                raise ValueError("Conversation identity is invalid.")
            result["parameters"]["conversation_id"] = str(int(conversation_id))
    elif action_id == "delete_current_chat":
        conversation_id = parameters.get("conversation_id")
        if conversation_id is not None:
            if not str(conversation_id).isdigit() or int(conversation_id) <= 0:
                raise ValueError("Conversation identity is invalid.")
            result["parameters"]["conversation_id"] = str(int(conversation_id))
    elif action_id == "search_chats":
        query = str(parameters.get("query") or "").strip()
        if not query or len(query) > 120 or any(ord(char) < 32 for char in query):
            raise ValueError("Chat search must contain 1 to 120 printable characters.")
        result["parameters"]["query"] = query
    elif action_id == "show_chat_search_results":
        query = str(parameters.get("query") or "").strip()
        matches = parameters.get("matches")
        if not query or len(query) > 120 or not isinstance(matches, list) or not 1 <= len(matches) <= 10:
            raise ValueError("Chat search results are invalid.")
        safe_matches = []
        for item in matches:
            if not isinstance(item, dict):
                raise ValueError("A chat search result is invalid.")
            try:
                conversation_id = int(item.get("id"))
            except (TypeError, ValueError):
                raise ValueError("A chat search result has an invalid conversation ID.")
            title = str(item.get("title") or "").strip()[:100]
            snippet = str(item.get("snippet") or "").strip()[:220]
            if conversation_id <= 0 or not title:
                raise ValueError("A chat search result is incomplete.")
            safe_matches.append({"id": conversation_id, "title": title, "snippet": snippet})
        result["parameters"] = {"query": query, "matches": safe_matches}
    elif action_id == "query_state":
        target = str(parameters.get("target") or "").casefold()
        if target not in QUERY_TARGETS:
            raise ValueError("Unsupported VICE state query.")
        result["parameters"]["target"] = target
    elif action_id == "set_orb_size":
        try:
            size = int(parameters.get("size"))
        except (TypeError, ValueError):
            raise ValueError("Orb size must be an integer.")
        if not 44 <= size <= 104:
            raise ValueError("Orb size must be between 44 and 104 pixels.")
        result["parameters"]["size"] = size
    elif action_id == "adjust_orb_size":
        try:
            delta = int(parameters.get("delta"))
        except (TypeError, ValueError):
            raise ValueError("Orb size adjustment must be an integer.")
        if delta not in {-20, -10, -8, 8, 10, 20}:
            raise ValueError("Orb size adjustment is outside the supported range.")
        result["parameters"]["delta"] = delta
    elif action_id in {"rename_current_chat", "delete_current_chat"}:
        conversation_id = parameters.get("conversation_id")
        if conversation_id is not None:
            result["parameters"]["conversation_id"] = str(int(conversation_id))
    return result


def is_safe_during_emergency_stop(payload):
    command = validate_self_interface_command(payload)
    action_id = command["action_id"]
    parameters = command["parameters"]
    if action_id == "set_wake_word":
        return parameters.get("enabled") is False
    if action_id == "set_capture_mode":
        return parameters.get("mode") == "push_to_talk"
    return bool(SELF_INTERFACE_ACTIONS[action_id]["allow_during_emergency_stop"])


def parse_self_interface_request(request):
    text = _clean(request)
    lowered = text.casefold()
    if not lowered:
        return None

    if is_self_interface_inventory_request(text):
        return {"kind": "inventory"}

    if re.fullmatch(r"(?:start|create|open)\s+(?:a\s+)?new\s+(?:chat|conversation)", lowered):
        return _command("new_chat")
    if re.fullmatch(r"(?:open|show|switch to)\s+(?:the\s+)?previous\s+(?:chat|conversation)", lowered):
        return _command("select_previous_chat")
    match = re.fullmatch(
        r"(?:rename|change the name of)\s+(?:this|the current|my current)\s+chat\s+to\s+(.{1,100})",
        text, flags=re.I,
    )
    if match:
        return _command("rename_current_chat", title=match.group(1).strip().strip("\"'"))
    if re.fullmatch(r"(?:delete|remove)\s+(?:this|the current|my current)\s+(?:chat|conversation)", lowered):
        return _command("delete_current_chat")
    match = re.fullmatch(
        r"(?:find|search for|locate|show)\s+(?:the\s+)?(?:chat|conversation)\s+"
        r"(?:where\s+(?:we\s+)?(?:discussed|mentioned|talked about)|about|that mentions|mentioning)\s+(.{1,120})",
        text, flags=re.I,
    )
    if match:
        return _command("search_chats", query=match.group(1).strip().strip("\"'"))

    if re.fullmatch(r"(?:open|show)\s+(?:the\s+)?(?:notifications?|notification panel|notification history panel)", lowered):
        return _command("open_notifications")
    if re.fullmatch(r"(?:open|show|go to|navigate to|take me to)\s+(?:your\s+|vice'?s\s+|the\s+)?(.+?)(?:\s+workspace)?", text, flags=re.I):
        target = re.sub(r"\s+", " ", re.sub(r"\s+workspace$", "", match.group(1), flags=re.I)).strip().casefold() if False else None
        # Re-run the expression explicitly to keep the target extraction local.
        nav_match = re.fullmatch(
            r"(?:open|show|go to|navigate to|take me to)\s+(?:your\s+|vice'?s\s+|the\s+)?(.+?)(?:\s+workspace)?",
            text, flags=re.I,
        )
        target = re.sub(r"\s+", " ", nav_match.group(1)).strip().casefold() if nav_match else ""
        workspace = _WORKSPACE_ALIASES.get(target)
        if workspace:
            if workspace in {"browser", "documents"} and "workspace" not in lowered and "vice" not in lowered:
                return None
            return _command("navigate_workspace", workspace=workspace)
        if target in {"notifications", "notification panel", "notification history panel"}:
            return _command("open_notifications")

    if re.fullmatch(r"go back to (?:the )?(?:home|home screen|main screen)", lowered):
        return _command("navigate_workspace", workspace="voice")

    mode_match = re.fullmatch(r"(?:switch to|activate|start)\s+(standard|gaming|study|coding|work|relax)(?:\s+mode)?", lowered)
    if mode_match:
        return _command("set_mode", mode=mode_match.group(1))

    think_match = re.fullmatch(r"(?:turn|switch|set)\s+(?:the\s+)?think(?:ing)?\s+mode\s+(on|off)", lowered)
    if think_match:
        return _command("set_think_mode", enabled=think_match.group(1) == "on")
    if re.fullmatch(r"(?:enable|turn on)\s+(?:think|thinking)(?:\s+mode)?", lowered):
        return _command("set_think_mode", enabled=True)
    if re.fullmatch(r"(?:disable|turn off)\s+(?:think|thinking)(?:\s+mode)?", lowered):
        return _command("set_think_mode", enabled=False)

    if re.fullmatch(r"(?:enable|turn on|start)\s+(?:the\s+)?wake[- ]word(?:\s+listening)?", lowered):
        return _command("set_wake_word", enabled=True)
    if re.fullmatch(r"(?:disable|turn off|stop)\s+(?:the\s+)?wake[- ]word(?:\s+listening)?", lowered):
        return _command("set_wake_word", enabled=False)
    if re.fullmatch(r"(?:switch to|use)\s+push[- ]to[- ]talk", lowered):
        return _command("set_capture_mode", mode="push_to_talk")
    if re.fullmatch(r"(?:switch to|use)\s+wake[- ]word(?:\s+mode)?", lowered):
        return _command("set_capture_mode", mode="wake_word")
    if re.fullmatch(r"(?:start|begin)\s+(?:push[- ]to[- ]talk|voice|microphone)\s+(?:capture|input)", lowered):
        return _command("start_voice_capture")
    if re.fullmatch(r"(?:stop|end)\s+(?:listening|microphone capture|voice capture|dictation)", lowered):
        return _command("stop_voice_capture")
    if re.fullmatch(r"(?:stop|mute)\s+(?:speaking|your speech|voice output)", lowered):
        return _command("stop_speaking")
    if re.fullmatch(r"(?:stop|cancel)\s+(?:generating|the response|generation)", lowered):
        return _command("stop_generation")
    if lowered in {"start listening", "listen to me", "begin listening"}:
        return {
            "kind": "clarification",
            "message": "Do you want me to enable wake-word listening, or start a push-to-talk microphone capture?",
        }
    if lowered in {"mute yourself", "mute vice", "mute the microphone"}:
        return {
            "kind": "clarification",
            "message": "Do you mean stop VICE speaking aloud, or stop microphone listening?",
        }

    if re.fullmatch(r"(?:make|set)\s+(?:your\s+)?(?:answers|responses)\s+(?:shorter|more concise)|be more concise", lowered):
        return _command("set_response_style", style="concise")
    if re.fullmatch(r"(?:make|set)\s+(?:your\s+)?(?:answers|responses)\s+more detailed|give me detailed answers", lowered):
        return _command("set_response_style", style="detailed")
    if re.fullmatch(r"(?:use|set)\s+(?:a\s+)?balanced\s+(?:response\s+)?style", lowered):
        return _command("set_response_style", style="balanced")
    if re.fullmatch(r"speak faster", lowered):
        return _command("adjust_speech_rate", delta=1)
    if re.fullmatch(r"speak slower", lowered):
        return _command("adjust_speech_rate", delta=-1)
    if re.fullmatch(r"(?:turn on|enable)\s+(?:automatic\s+)?(?:voice\s+)?responses?", lowered):
        return _command("set_auto_speak", enabled=True)
    if re.fullmatch(r"(?:turn off|disable)\s+(?:automatic\s+)?(?:voice\s+)?responses?", lowered):
        return _command("set_auto_speak", enabled=False)
    if re.search(r"\b(?:change|switch)\s+(?:your\s+)?voice(?:\s+to)?\b", lowered):
        return {
            "kind": "unsupported",
            "message": "This VICE interface does not expose voice-identity selection yet. I won't pretend to change the speech voice.",
        }

    if re.fullmatch(r"(?:minimize|minimise)\s+(?:vice|your window|the window)", lowered):
        return _command("minimize_window")
    if re.fullmatch(r"(?:restore|show|bring back)\s+(?:vice|your window|the window)", lowered):
        return _command("restore_window")
    if re.fullmatch(r"hide\s+(?:vice|the main window)\s+(?:but\s+)?keep\s+(?:the\s+)?orb\s+visible", lowered):
        return _command("hide_window_keep_orb")
    if re.fullmatch(r"show\s+(?:vice|the main window)", lowered):
        return _command("show_window")
    if re.fullmatch(r"(?:show|enable)\s+(?:the\s+)?(?:floating\s+)?orb", lowered):
        return _command("set_orb_enabled", enabled=True)
    if re.fullmatch(r"(?:hide|disable)\s+(?:the\s+)?(?:floating\s+)?orb", lowered):
        return _command("set_orb_enabled", enabled=False)
    if re.fullmatch(r"move\s+(?:the\s+)?(?:floating\s+)?orb\s+to\s+(?:the\s+)?bottom[- ]right", lowered):
        return _command("move_orb_bottom_right")
    if re.fullmatch(r"(?:make|set)\s+(?:the\s+)?orb\s+smaller", lowered):
        return _command("adjust_orb_size", delta=-10)
    if re.fullmatch(r"(?:make|set)\s+(?:the\s+)?orb\s+(?:bigger|larger)", lowered):
        return _command("adjust_orb_size", delta=10)
    size_match = re.fullmatch(r"set\s+(?:the\s+)?orb\s+size\s+to\s+(\d{2,3})(?:\s*px)?", lowered)
    if size_match:
        return _command("set_orb_size", size=int(size_match.group(1)))

    if re.fullmatch(r"(?:close|exit|quit)\s+(?:vice|yourself|the application)", lowered):
        return {
            "kind": "clarification",
            "message": "Do you want me to minimize VICE, or exit the application completely? I won't close the app based on an ambiguous request.",
        }

    if re.search(r"\b(?:what|which)\s+(?:mode|mode is active)\b", lowered) or lowered in {"what mode are you in", "which mode are you in"}:
        return _command("query_state", target="mode")
    if re.search(r"\b(?:are you listening|is the microphone active|is my microphone active|what is the voice status)\b", lowered):
        return _command("query_state", target="voice")
    if re.search(r"\b(?:is think mode on|is thinking enabled|is think enabled)\b", lowered):
        return _command("query_state", target="think")
    if re.search(r"\b(?:which workspace is open|what page is open|what screen is open)\b", lowered):
        return _command("query_state", target="workspace")
    if re.search(r"\b(?:is the orb visible|is floating orb visible)\b", lowered):
        return _command("query_state", target="orb")
    if re.search(r"\b(?:what is your status|what's your status|give me your interface status)\b", lowered):
        return _command("query_state", target="all")
    return None


__all__ = [
    "SELF_INTERFACE_ACTIONS", "WORKSPACES", "MODES", "RESPONSE_STYLES",
    "parse_self_interface_request", "validate_self_interface_command",
    "is_safe_during_emergency_stop", "is_self_interface_inventory_request",
    "format_self_interface_inventory",
]
