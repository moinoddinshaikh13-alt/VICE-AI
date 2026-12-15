"""Small shared slash-command front door for the supplied desktop UI.

Commands are normalized into the same natural-language broker path used by Chat
and Voice. Unsupported legacy commands are rejected explicitly rather than
being sent to the language model as ordinary prose.
"""
from __future__ import annotations

import re


_COMMANDS = {
    "help": ("/help", "Show commands available in the supplied VICE interface."),
    "apps": ("/apps", "List installed applications."),
    "open": ("/open <app>", "Prepare an installed application launch for approval."),
    "plan": ("/plan <steps>", "Prepare a multi-step task plan for approval."),
    "copy": ("/copy <source> | <destination>", "Prepare a file copy within configured roots."),
    "move": ("/move <source> | <destination>", "Prepare a file move within configured roots."),
    "find": ("/find <filename>", "Search configured folders."),
    "read": ("/read <path>", "Read an allowed local document."),
    "summarize": ("/summarize <path>", "Summarize an allowed local document."),
    "readweb": ("/readweb <https-url>", "Read a supported public webpage."),
    "remind": ("/remind <time> to <task>", "Create a one-time reminder."),
    "reminders": ("/reminders", "List pending one-time and recurring reminders."),
    "cancelreminder": ("/cancelreminder <id>", "Cancel one pending reminder."),
    "volume": ("/volume <0-100>", "Set Windows master volume after approval."),
    "brightness": ("/brightness <0-100>", "Set display brightness after approval."),
    "windows": ("/windows", "List visible windows."),
    "battery": ("/battery", "Show battery status."),
    "storage": ("/storage", "Show storage status."),
    "network": ("/network", "Show network status."),
    "system": ("/system", "Show PC system information."),
    "diagnostics": ("/diagnostics", "Run local VICE diagnostics."),
    "processes": ("/processes", "Show running processes and resource usage."),
    "gpu": ("/gpu", "Show GPU and VRAM status."),
    "time": ("/time", "Show the PC's local date and time."),
    "windowaction": ("/windowaction <action> <window>", "Prepare a verified window action."),
    "screenshot": ("/screenshot <path>", "Capture a screenshot to an approved path."),
    "ocr": ("/ocr <image-path>", "Extract text from an approved image."),
    "tile": ("/tile ...", "Not available in the supplied interface yet."),
}

def parse_slash_command(request: str):
    """Return None for ordinary prose, otherwise a normalized command result."""
    text = str(request or "").strip()
    if not text.startswith("/"):
        return None
    match = re.fullmatch(r"/([a-z][a-z0-9_-]{0,39})(?:\s+(.*))?", text, re.I | re.S)
    if not match:
        return {"kind": "unknown", "name": "", "argument": ""}
    name = match.group(1).casefold().replace("_", "").replace("-", "")
    argument = str(match.group(2) or "").strip()
    if name not in _COMMANDS:
        return {"kind": "unknown", "name": name, "argument": argument}
    if name == "help":
        lines = ["Commands available in this VICE interface:"]
        lines.extend(f"- {usage} — {description}" for usage, description in _COMMANDS.values())
        lines.append("Legacy commands not listed here are not migrated to this interface yet.")
        return {"kind": "reply", "reply": "\n".join(lines), "note": "Command help"}
    if name == "tile":
        return {"kind": "reply", "reply": "Window tiling is not available in the supplied interface yet.", "note": "Command unavailable"}
    if name in {"apps", "windows", "battery", "storage", "network", "system", "diagnostics", "reminders", "processes", "gpu", "time"}:
        if argument:
            return {"kind": "invalid", "name": name, "argument": argument}
        natural = {
            "apps": "list installed applications",
            "windows": "list open windows",
            "battery": "what is my battery status",
            "storage": "show storage status",
            "network": "show network status",
            "system": "show system information",
            "diagnostics": "run local diagnostics",
            "reminders": "what are my reminders",
            "processes": "show running processes",
            "gpu": "show GPU usage and VRAM status",
            "time": "what time is it",
        }[name]
        return {"kind": "rewrite", "request": natural}
    if not argument:
        return {"kind": "invalid", "name": name, "argument": ""}
    if name == "open":
        natural = f"open {argument}"
    elif name == "plan":
        natural = argument
    elif name in {"copy", "move"}:
        parts = [part.strip() for part in argument.split("|", 1)]
        if len(parts) != 2 or not all(parts):
            return {"kind": "invalid", "name": name, "argument": argument}
        natural = f"{name} {parts[0]} to {parts[1]}"
    elif name == "find":
        natural = f"find {argument}"
    elif name == "read":
        natural = f"read {argument}"
    elif name == "summarize":
        natural = f"summarize {argument}"
    elif name == "readweb":
        natural = f"read public webpage {argument}"
    elif name == "remind":
        natural = f"remind me {argument}"
    elif name == "cancelreminder":
        if not re.fullmatch(r"#?\d+", argument):
            return {"kind": "invalid", "name": name, "argument": argument}
        natural = f"cancel reminder {argument.lstrip('#')}"
    elif name == "volume":
        natural = f"set volume to {argument}"
    elif name == "brightness":
        natural = f"set brightness to {argument}"
    elif name == "windowaction":
        parts = argument.split(None, 1)
        if len(parts) != 2:
            return {"kind": "invalid", "name": name, "argument": argument}
        action, target = parts
        natural = f"{action} {target}"
    elif name in {"screenshot", "ocr"}:
        natural = f"{'take screenshot' if name == 'screenshot' else 'ocr image'} {argument}"
    else:
        return {"kind": "unknown", "name": name, "argument": argument}
    return {"kind": "rewrite", "request": natural}


def command_usage(name: str) -> str | None:
    item = _COMMANDS.get(str(name or "").casefold().replace("_", "").replace("-", ""))
    return item[0] if item else None
