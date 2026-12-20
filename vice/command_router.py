"""Small shared slash-command front door for the supplied desktop UI.

Commands are normalized into the same natural-language broker path used by Chat
and Voice. Unsupported legacy commands are rejected explicitly rather than
being sent to the language model as ordinary prose.
"""
from __future__ import annotations

import re
from urllib.parse import quote_plus


_COMMANDS = {
    "help": ("/help", "Show commands available in the supplied VICE interface."),
    "apps": ("/apps", "List installed applications."),
    "backups": ("/backups", "List local VICE backups."),
    "startup": ("/startup", "Show Windows sign-in startup status."),
    "open": ("/open <app>", "Prepare an installed application launch for approval."),
    "plan": ("/plan <steps>", "Prepare a multi-step task plan for approval."),
    "copy": ("/copy <source> | <destination>", "Prepare a file copy within configured roots."),
    "move": ("/move <source> | <destination>", "Prepare a file move within configured roots."),
    "find": ("/find <filename>", "Search configured folders."),
    "read": ("/read <path>", "Read an allowed local document."),
    "summarize": ("/summarize <path>", "Summarize an allowed local document."),
    "readweb": ("/readweb <https-url>", "Read a supported public webpage."),
    "web": ("/web <query>", "Open a Google search for the query in the approved browser."),
    "remind": ("/remind <time> to <task>", "Create a one-time reminder."),
    "reminders": ("/reminders", "List pending one-time and recurring reminders."),
    "cancelreminder": ("/cancelreminder <id>", "Cancel one pending reminder."),
    "volume": ("/volume <0-100>", "Set Windows master volume after approval."),
    "brightness": ("/brightness <0-100>", "Set display brightness after approval."),
    "windows": ("/windows", "List visible windows."),
    "window": ("/window", "List visible windows (alias for /windows)."),
    "wifi": ("/wifi", "Show Wi-Fi/network connection status."),
    "battery": ("/battery", "Show battery status."),
    "storage": ("/storage", "Show storage status."),
    "network": ("/network", "Show network status."),
    "system": ("/system", "Show PC system information."),
    "inspectbackup": ("/inspectbackup <file>", "Inspect a local VICE ZIP backup by filename."),
    "inspectsecurebackup": ("/inspectsecurebackup <file>", "Inspect a local encrypted VICE backup by filename."),
    "privacy": ("/privacy", "Summarize VICE-managed local storage without revealing paths."),
    "permissions": ("/permissions", "Explain VICE action approval rules."),
    "notifications": ("/notifications [errors|warnings]", "Show recent VICE notification history."),
    "toaststatus": ("/toast-status", "Show the Windows toast notification opt-in setting."),
    "self": ("/self", "List supported VICE self-interface controls."),
    "security": ("/security", "Show a read-only local security status report."),
    "audit": ("/audit", "Show a read-only local security status report."),
    "diagnostics": ("/diagnostics", "Run local VICE diagnostics."),
    "processes": ("/processes", "Show running processes and resource usage."),
    "gpu": ("/gpu", "Show GPU and VRAM status."),
    "time": ("/time", "Show the PC's local date and time."),
    "windowaction": ("/windowaction <action> <window>", "Prepare a verified window action."),
    "screenshot": ("/screenshot <path>", "Capture a screenshot to an approved path."),
    "ocr": ("/ocr <image-path>", "Extract text from an approved image."),
    "tile": ("/tile ...", "Not available in the supplied interface yet."),
    "remember": ("/remember <category> | <text>", "Save an explicitly requested local memory."),
    "memories": ("/memories", "List explicitly saved local memories."),
    "recall": ("/recall <keywords>", "Search explicitly saved local memories."),
    "forget": ("/forget <memory-id>", "Delete one saved memory; clearing all requires the Memory workspace."),
    "editmemory": ("/edit-memory <id> | <new content> [| <category>]", "Edit one saved memory."),
    "folder": ("/folder <path>", "Prepare an approval-gated folder creation."),
    "rename": ("/rename <full path> | <new filename>", "Prepare an approval-gated file rename."),
    "recycle": ("/recycle <full path>", "Move a file to the Windows Recycle Bin after approval."),
    "type": ("/type <text>", "Prepare exact text entry into the focused window after approval."),
    "hotkey": ("/hotkey <allowlisted shortcut>", "Prepare an allowlisted keyboard shortcut after approval."),
    "repeatreminders": ("/repeatreminders", "List pending one-time and active recurring reminders."),
    "cancelrepeat": ("/cancelrepeat <id>", "Cancel one recurring reminder."),
    "repeatremind": ("/repeatremind <minutes> | <first_due_iso> | <text>", "Create a recurring reminder with a timezone-aware first due time."),
    "pauserepeat": ("/pauserepeat <id>", "Pause one recurring reminder."),
    "resumerepeat": ("/resumerepeat <id>", "Resume one recurring reminder."),
    "editrepeat": ("/editrepeat <id> | <minutes> | <next_due_iso> | <text>", "Review recurring reminder edits in the Reminders workspace."),
    "summary": ("/summary [on|off|status|show|edit <text>|clear]", "Manage the local conversation summary for this chat."),
    "tasks": ("/tasks", "List recent task runs."),
    "task": ("/task <id>", "Show one task run."),
    "recover": ("/recover <id>", "Assess whether a failed task can be safely resumed; does not retry it."),
    "browser": ("/browser", "Workspace route: Browser."),
    "voice": ("/voice", "Workspace route: Voice."),
    "dbsecurity": ("/dbsecurity", "Workspace route: Security."),
    "exportkey": ("/exportkey", "Workspace route: Security."),
    "importkey": ("/importkey", "Workspace route: Security."),
    "encryptdb": ("/encryptdb", "Workspace route: Security."),
    "rotatekey": ("/rotatekey", "Workspace route: Security."),
    "backup": ("/backup", "Use Tools > Data Protection; encrypted backup is the default and plaintext export requires explicit opt-in."),
    "securebackup": ("/securebackup", "Create an encrypted backup in Tools > Data Protection; a passphrase is required."),
    "securebackups": ("/securebackups", "List encrypted backups in Tools > Data Protection."),
    "restoresafebackup": ("/restoresafebackup", "Restore a selected encrypted backup in Tools > Data Protection after confirmation."),
    "restorebackup": ("/restorebackup", "Restore a legacy ZIP in Tools > Data Protection; an encrypted pre-restore backup passphrase is required."),
    "exportdata": ("/exportdata", "Workspace route: Data Management."),
    "importdata": ("/importdata", "Workspace route: Data Management."),
    "data": ("/data", "Workspace route: Data Management."),
    "deletedata": ("/delete-data", "Workspace route: Files."),
    "bluetooth": ("/bluetooth", "Workspace route: System."),
    "preview": ("/preview", "Workspace route: Documents."),
    "batchcopy": ("/batchcopy", "Workspace route: Files."),
    "download": ("/download", "Workspace route: Browser."),
    "batchmove": ("/batchmove", "Workspace route: Files."),
    "archive": ("/archive", "Workspace route: Files."),
    "appwatch": ("/appwatch", "Workspace route: Applications."),
    "inventory": ("/inventory", "Workspace route: Applications."),
    "duplicates": ("/duplicates", "Workspace route: Files."),
    "vision": ("/vision", "Workspace route: Documents."),
    "monitors": ("/monitors", "Workspace route: System."),
    "calendar": ("/calendar", "Workspace route: Connectors."),
    "emaildraft": ("/emaildraft", "Workspace route: Connectors."),
    "workflow": ("/workflow [list|show|create|schedule|enable|pause|run|delete] ...", "Manage saved workflows and schedules."),
}

_WORKSPACE_COMMANDS = {
    "browser": ("Browser", "Use the Browser workspace for tabs and browser automation; /web <query> opens a Google search."),
    "voice": ("Voice", "Use the Voice workspace to inspect microphone, wake-word, speech recognition and speech output status. No device state was changed."),
    "dbsecurity": ("Security", "Use the Security workspace for database protection and encryption status."),
    "exportkey": ("Security", "Key export is sensitive; use the Security workspace and its explicit confirmation flow."),
    "importkey": ("Security", "Key import is sensitive; use the Security workspace and its explicit confirmation flow."),
    "encryptdb": ("Security", "Database encryption is a sensitive migration; use the Security workspace and its explicit confirmation flow."),
    "rotatekey": ("Security", "Key rotation is sensitive; use the Security workspace and its explicit confirmation flow."),
    "backup": ("Tools > Data Protection", "Use Tools > Data Protection. Encrypted backups are the default; plaintext legacy ZIP export requires explicit opt-in and a warning."),
    "securebackup": ("Tools > Data Protection", "Create an encrypted backup in Tools > Data Protection with a passphrase."),
    "securebackups": ("Tools > Data Protection", "Use Tools > Data Protection to list local encrypted and legacy backups; no files were changed."),
    "restoresafebackup": ("Tools > Data Protection", "Restore is destructive; use Tools > Data Protection and its explicit confirmation flow."),
    "restorebackup": ("Tools > Data Protection", "Legacy ZIP restore is destructive; use Tools > Data Protection and provide a passphrase for the encrypted pre-restore backup."),
    "exportdata": ("Data Management", "Data export is available in Data Management and requires destination review."),
    "importdata": ("Data Management", "Data import is available in Data Management and requires a preview and confirmation."),
    "data": ("Data Management", "Use Data Management to inspect, export or import VICE data."),
    "deletedata": ("Files", "Permanent deletion is not supported. Use /recycle <path> to move an item to the Recycle Bin; nothing was deleted."),
    "tile": ("System", "Window tiling is not exposed through chat yet; use Windows Snap layouts. No window was changed."),
    "bluetooth": ("System", "Bluetooth status/control is not exposed through chat yet; use the System workspace."),
    "preview": ("Documents", "Use Documents to preview the selected file; this chat command did not open or read a file."),
    "batchcopy": ("Files", "Batch copy changes files; use Files to review the source and destination and approve the operation."),
    "download": ("Browser", "Downloads require a reviewed destination; use Browser or Downloads. No download was started."),
    "batchmove": ("Files", "Batch move changes files; use Files to review the source and destination and approve the operation."),
    "archive": ("Files", "Archive creation changes files; use Files to review the selected items and destination."),
    "appwatch": ("Applications", "Use Applications to configure and inspect app monitoring."),
    "inventory": ("Applications", "Use Applications to inspect the installed-app inventory."),
    "duplicates": ("Files", "Use Files to scan a selected allowed folder for duplicates; no files were changed."),
    "vision": ("Documents", "Use Documents for image/screen analysis; this chat command did not capture the screen."),
    "monitors": ("System", "Physical monitor inventory is not exposed through chat yet; use the System workspace."),
    "calendar": ("Connectors", "Connect a calendar provider in Connectors before using calendar actions."),
    "emaildraft": ("Connectors", "Connect an email provider in Connectors before creating an email draft."),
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
    if name == "tasks":
        if argument:
            return {"kind": "invalid", "name": name, "argument": argument}
        return {"kind": "workflow", "action": "list_runs"}
    if name in {"task", "recover"}:
        if not re.fullmatch(r"\d+", argument):
            return {"kind": "invalid", "name": name, "argument": argument}
        return {
            "kind": "workflow",
            "action": "show_run" if name == "task" else "recover_run",
            "run_id": int(argument),
        }
    if name == "workflow":
        parts = argument.split(maxsplit=1)
        action = parts[0].casefold() if parts else "list"
        value = parts[1].strip() if len(parts) > 1 else ""
        if action == "list" and not value:
            return {"kind": "workflow", "action": "list_definitions"}
        if action == "show" and re.fullmatch(r"\d+", value):
            return {"kind": "workflow", "action": "show_definition", "definition_id": int(value)}
        if action == "create":
            fields = [part.strip() for part in value.split("|", 2)]
            if len(fields) == 3 and fields[0] and fields[1] and fields[2] and len(fields[0]) <= 100 and len(fields[1]) <= 500 and len(fields[2]) <= 8000:
                return {"kind": "workflow", "action": "create_definition", "name": fields[0], "description": fields[1], "steps_json": fields[2]}
            return {"kind": "invalid", "name": name, "argument": argument}
        if action == "schedule":
            fields = [part.strip() for part in value.split("|")]
            if len(fields) == 3 and fields[0].isdigit() and fields[1].casefold() == "once" and fields[2]:
                return {"kind": "workflow", "action": "schedule_definition", "definition_id": int(fields[0]), "schedule_type": "once", "next_run_at": fields[2], "interval_minutes": None}
            if len(fields) == 4 and fields[0].isdigit() and fields[1].casefold() == "interval" and fields[2].isdigit() and 1 <= int(fields[2]) <= 525600 and fields[3]:
                return {"kind": "workflow", "action": "schedule_definition", "definition_id": int(fields[0]), "schedule_type": "interval", "interval_minutes": int(fields[2]), "next_run_at": fields[3]}
            return {"kind": "invalid", "name": name, "argument": argument}
        if action in {"enable", "pause", "run"} and re.fullmatch(r"\d+", value):
            return {"kind": "workflow", "action": {"enable": "enable_definition", "pause": "pause_definition", "run": "run_definition"}[action], "definition_id": int(value)}
        if action == "delete" and re.fullmatch(r"\d+", value):
            return {"kind": "reply", "reply": "Workflow deletion requires a review in Tools > Workflows. Nothing was deleted.", "note": "Workflow deletion needs review"}
        if action == "scheduler" and value.casefold() in {"on", "off"}:
            return {"kind": "workflow", "action": "scheduler_toggle", "enabled": value.casefold() == "on"}
        if action in {"pause-all", "resume-all"} and not value:
            return {"kind": "workflow", "action": "pause_all" if action == "pause-all" else "resume_all"}
        if action == "background" and value.casefold() == "status":
            return {"kind": "workflow", "action": "background_status"}
        if action == "background" and value.casefold() == "off":
            return {"kind": "workflow", "action": "background_off"}
        if action == "background" and value.casefold() == "on":
            return {"kind": "reply", "reply": "Enabling the Windows background worker requires a separate Windows confirmation. Use Tools > Workflows to review that permission. Nothing was enabled.", "note": "Background worker needs confirmation"}
        return {"kind": "invalid", "name": name, "argument": argument}
    if name in _WORKSPACE_COMMANDS:
        page, message = _WORKSPACE_COMMANDS[name]
        return {"kind": "workspace", "name": name, "page": page, "message": message}
    if name in {"inspectbackup", "inspectsecurebackup"}:
        filename = argument.strip().strip('"').strip("'")
        expected_suffix = ".zip" if name == "inspectbackup" else ".vicebackup"
        if not filename or any(separator in filename for separator in ("/", "\\")) or not filename.lower().endswith(expected_suffix):
            return {"kind": "invalid", "name": name, "argument": argument}
        return {"kind": "backup_inspect", "encrypted": name == "inspectsecurebackup", "filename": filename}
    if name == "permissions":
        if argument:
            return {"kind": "invalid", "name": name, "argument": argument}
        return {"kind": "permissions"}
    if name == "notifications":
        severity = {"errors": "error", "error": "error", "warnings": "warning", "warning": "warning"}.get(argument.casefold())
        if argument and severity is None:
            return {"kind": "invalid", "name": name, "argument": argument}
        return {"kind": "notifications_history", "limit": 10, "severity": severity}
    if name == "self":
        if argument:
            return {"kind": "invalid", "name": name, "argument": argument}
        return {"kind": "self_interface_inventory"}
    if name == "toaststatus":
        if argument:
            return {"kind": "invalid", "name": name, "argument": argument}
        return {"kind": "notifications_setting"}
    if name == "privacy":
        if argument:
            return {"kind": "invalid", "name": name, "argument": argument}
        return {"kind": "privacy"}
    if name in {"security", "audit"}:
        if argument:
            return {"kind": "invalid", "name": name, "argument": argument}
        return {"kind": "security"}
    if name == "summary":
        parts = argument.split(maxsplit=1)
        mode = parts[0].casefold() if parts else "status"
        edit_text = parts[1] if len(parts) > 1 else ""
        if mode not in {"on", "enable", "off", "disable", "status", "show", "edit", "clear"}:
            return {"kind": "invalid", "name": name, "argument": argument}
        if mode == "edit" and not edit_text.strip():
            return {"kind": "invalid", "name": name, "argument": argument}
        return {"kind": "summary", "mode": mode, "text": edit_text}
    if name == "repeatremind":
        parts = [part.strip() for part in argument.split("|", 2)]
        if len(parts) != 3 or not parts[0].isdigit() or not parts[1] or not parts[2]:
            return {"kind": "invalid", "name": name, "argument": argument}
        interval = int(parts[0])
        if not 1 <= interval <= 525600 or len(parts[2]) > 500:
            return {"kind": "invalid", "name": name, "argument": argument}
        return {
            "kind": "recurring", "action": "create", "interval_minutes": interval,
            "first_due_at": parts[1], "text": parts[2],
        }
    if name in {"pauserepeat", "resumerepeat"}:
        if not re.fullmatch(r"#?\d+", argument):
            return {"kind": "invalid", "name": name, "argument": argument}
        return {
            "kind": "recurring", "action": "pause" if name == "pauserepeat" else "resume",
            "reminder_id": int(argument.lstrip("#")),
        }
    if name == "editrepeat":
        parts = [part.strip() for part in argument.split("|", 3)]
        if len(parts) != 4 or not parts[0].isdigit() or not parts[1].isdigit() or not parts[2] or not parts[3]:
            return {"kind": "invalid", "name": name, "argument": argument}
        return {"kind": "recurring", "action": "edit", "reminder_id": int(parts[0]),
                "interval_minutes": int(parts[1]), "next_due_at": parts[2], "text": parts[3]}
    if name == "help":
        lines = ["Commands available in this VICE interface:"]
        lines.extend(f"- {usage} — {description}" for usage, description in _COMMANDS.values())
        lines.append("Commands marked 'Workspace route' open the relevant VICE workspace; approval-gated commands require review before changes.")
        return {"kind": "reply", "reply": "\n".join(lines), "note": "Command help"}
    if name == "tile":
        return {"kind": "reply", "reply": "Window tiling is not available in the supplied interface yet.", "note": "Command unavailable"}
    if name in {"apps", "backups", "startup", "windows", "window", "wifi", "battery", "storage", "network", "system", "diagnostics", "reminders", "processes", "gpu", "time", "repeatreminders", "memories"}:
        if argument:
            return {"kind": "invalid", "name": name, "argument": argument}
        natural = {
            "apps": "list installed applications",
            "backups": "list VICE backups",
            "startup": "show Windows startup status",
            "windows": "list open windows",
            "window": "list open windows",
            "wifi": "show network status",
            "battery": "what is my battery status",
            "storage": "show storage status",
            "network": "show network status",
            "system": "show system information",
            "diagnostics": "run local diagnostics",
            "reminders": "what are my reminders",
            "processes": "show running processes",
            "gpu": "show GPU usage and VRAM status",
            "time": "what time is it",
            "repeatreminders": "what are my reminders",
            "memories": "show my saved memories",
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
    elif name == "web":
        natural = f"open https://www.google.com/search?q={quote_plus(argument)}"
    elif name == "remind":
        natural = f"remind me {argument}"
    elif name == "remember":
        parts = [part.strip() for part in argument.split("|", 1)]
        if len(parts) != 2 or parts[0].casefold() not in {"note", "preference", "project", "goal"} or not parts[1]:
            return {"kind": "invalid", "name": name, "argument": argument}
        natural = f"remember {parts[1]} as {parts[0].casefold()}"
    elif name == "recall":
        natural = f"what do you remember about {argument}"
    elif name == "forget":
        if not re.fullmatch(r"#?\d+", argument):
            return {"kind": "reply", "reply": "Use /forget <memory-id> for one memory. Clearing all saved memories is available only through the Memory workspace with its explicit confirmation; nothing was deleted.", "note": "Memory clear requires workspace"}
        natural = f"forget memory {argument.lstrip('#')}"
    elif name == "editmemory":
        parts = [part.strip() for part in argument.split("|")]
        if len(parts) not in {2, 3} or not re.fullmatch(r"#?\d+", parts[0]) or not parts[1]:
            return {"kind": "invalid", "name": name, "argument": argument}
        category = parts[2].casefold() if len(parts) == 3 else ""
        if category and category not in {"note", "preference", "project", "goal"}:
            return {"kind": "invalid", "name": name, "argument": argument}
        natural = f"update memory #{parts[0].lstrip('#')} to {parts[1]}" + (f" as {category}" if category else "")
    elif name == "cancelrepeat":
        if not re.fullmatch(r"#?\d+", argument):
            return {"kind": "invalid", "name": name, "argument": argument}
        natural = f"cancel recurring reminder {argument.lstrip('#')}"
    elif name == "cancelreminder":
        if not re.fullmatch(r"#?\d+", argument):
            return {"kind": "invalid", "name": name, "argument": argument}
        natural = f"cancel reminder {argument.lstrip('#')}"
    elif name == "volume":
        natural = f"set volume to {argument}"
    elif name == "brightness":
        natural = f"set brightness to {argument}"
    elif name == "folder":
        natural = f"create folder {argument}"
    elif name == "rename":
        parts = [part.strip().strip('"') for part in argument.split("|", 1)]
        if len(parts) != 2 or not all(parts):
            return {"kind": "invalid", "name": name, "argument": argument}
        natural = f"rename {parts[0]} to {parts[1]}"
    elif name == "recycle":
        natural = f"recycle {argument}"
    elif name == "type":
        natural = f"type {argument}"
    elif name == "hotkey":
        natural = f"press {argument}"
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
