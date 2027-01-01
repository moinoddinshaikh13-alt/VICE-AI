import ntpath
import os
import re
import shutil
import hashlib
import subprocess
import time
from pathlib import Path
from . import database
from .app_manager import execute_window_action, launch_application, launch_verification_timeout, verify_explorer_folder_open, verify_process_launch
from .documents import extract_document_text


class ActionExecutionResult(str):
    """String-compatible, typed outcome for operations needing postcondition verification."""

    COMPLETED_VERIFIED = "completed_verified"
    ACCEPTED_UNVERIFIED = "accepted_unverified"
    AMBIGUOUS = "ambiguous"

    def __new__(cls, status, message):
        normalized = str(status or "").strip().casefold()
        if normalized not in {cls.COMPLETED_VERIFIED, cls.ACCEPTED_UNVERIFIED, cls.AMBIGUOUS}:
            raise ValueError("Unsupported action execution status.")
        instance = super().__new__(cls, str(message or ""))
        instance.status = normalized
        return instance

    @property
    def verified(self):
        return self.status == self.COMPLETED_VERIFIED

    @property
    def outcome_status(self):
        """Canonical Phase 4 status; execution acceptance is not proof of success."""
        from vice.action_outcome import ActionOutcomeStatus
        if self.status == self.AMBIGUOUS:
            return ActionOutcomeStatus.AMBIGUOUS
        return (
            ActionOutcomeStatus.VERIFIED_SUCCESS
            if self.verified else ActionOutcomeStatus.UNVERIFIED
        )


class ActionVerificationError(RuntimeError):
    """An external action may have been accepted, but its postcondition is unverified."""

def _sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_browser_display_url(value):
    from urllib.parse import urlsplit, urlunsplit
    parts = urlsplit(str(value))
    host = (parts.hostname or "").lower()
    search_hosts = {"google.com", "www.google.com", "bing.com", "www.bing.com",
                    "duckduckgo.com", "www.duckduckgo.com"}
    query = "" if host in search_hosts else parts.query
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, ""))


def _window_action_result(value):
    """Normalize legacy string and native (verified, detail) window-action results."""
    if isinstance(value, tuple) and len(value) == 2:
        return bool(value[0]), str(value[1] or "")
    return True, str(value or "")


def _check_cancelled(cancel_event, *, may_have_side_effect=False):
    if cancel_event is not None and cancel_event.is_set():
        error = InterruptedError("Action cancelled by VICE Emergency Stop.")
        error.may_have_side_effect = bool(may_have_side_effect)
        raise error


def _mark_side_effect_started(cancel_event):
    marker = getattr(cancel_event, "mark_side_effect_started", None)
    if callable(marker):
        marker()


def execute_approved(proposal, browser=None, cancel_event=None):
    _check_cancelled(cancel_event)
    if proposal.operation == "search_files":
        if not proposal.parameters or proposal.parameters[0] != proposal.target:
            raise PermissionError("Search proposal is invalid.")
        query, *roots = proposal.parameters
        if not roots:
            raise PermissionError("Search proposal contains no approved search roots.")
        _check_cancelled(cancel_event)
        hits = search_files(query, roots, max_results=50)
        _check_cancelled(cancel_event)
        database.log_event(proposal.action_id, "executed", f"searched configured roots for: {query}")
        return hits

    if proposal.operation == "open_application":
        _check_cancelled(cancel_event)
        from .system_controls import (
            _application_executable_match,
            list_visible_windows,
            snapshot_visible_windows,
            wait_for_new_application_window,
        )
        command = list(proposal.parameters)
        launch_mode = str(getattr(proposal, "launch_mode", "default") or "default").casefold()
        if launch_mode not in {"default", "same_window", "new_window", "fullscreen"}:
            raise PermissionError("The approved application launch mode is unsupported.")
        executable_path = str(command[0]) if command else None
        packaged_app_launch = bool(
            len(command) >= 2
            and ntpath.basename(str(command[0])).casefold() in {"explorer.exe", "explorer"}
            and str(command[1]).casefold().startswith("shell:appsfolder\\")
        )
        expected_aumid = (
            str(command[1]).split("\\", 1)[-1].strip()
            if packaged_app_launch else None
        )
        # Reuse a verified existing application window before creating another
        # process/window. This is based on executable/AUMID identity, never a
        # loose shared title token such as "Control Panel".
        try:
            existing = [] if os.name != "nt" or launch_mode == "new_window" else [
                item for item in list_visible_windows()
                if _application_executable_match(
                    item,
                    executable_path=None if packaged_app_launch else executable_path,
                    application_user_model_id=expected_aumid,
                    expected_application_name=proposal.target,
                )
            ]
        except Exception as exc:
            raise RuntimeError(
                f"VICE could not inspect existing application windows before launching {proposal.target}; "
                "the launch was stopped to avoid opening a duplicate."
            ) from exc
        if len(existing) == 1:
            item = existing[0]
            _mark_side_effect_started(cancel_event)
            post_action = "fullscreen" if launch_mode == "fullscreen" else "activate"
            action_result = execute_window_action(
                post_action, str(item.get("title") or ""),
                expected_hwnd=int(item["hwnd"]), expected_pid=int(item["pid"]),
                expected_process_path=str(item.get("process_path") or "") or None,
                expected_app_user_model_id=str(item.get("app_user_model_id") or "") or None,
            )
            ok_action, action_msg = _window_action_result(action_result)
            if launch_mode == "fullscreen":
                message = (
                    f"Application is already open. {action_msg}"
                    if ok_action
                    else f"Application is already open, but fullscreen could not be verified: {action_msg}"
                )
                status = ActionExecutionResult.COMPLETED_VERIFIED if ok_action else ActionExecutionResult.ACCEPTED_UNVERIFIED
                database.log_event(proposal.action_id, "executed" if ok_action else "unverified", message)
                return ActionExecutionResult(status, message)
            message = (
                f"Application is already open and its existing window was activated: "
                f"{item['title']} (PID {item['pid']}, HWND {item['hwnd']}). "
                "No duplicate application window was launched."
            )
            database.log_event(proposal.action_id, "executed", message)
            return ActionExecutionResult(ActionExecutionResult.COMPLETED_VERIFIED, message)
        if len(existing) > 1:
            labels = "; ".join(str(item.get("title") or "Untitled window") for item in existing[:5])
            message = (
                f"{proposal.target} is already open with more than one existing window ({len(existing)} windows: {labels}). "
                "May I switch to one of them? Reply with which window to focus, or ask to open a new window."
            )
            database.log_event(proposal.action_id, "unverified", message)
            return ActionExecutionResult(ActionExecutionResult.AMBIGUOUS, message)
        before_windows = snapshot_visible_windows()
        _mark_side_effect_started(cancel_event)
        working_directory = str(getattr(proposal, "working_directory", "") or "").strip()
        process = (
            launch_application(command, working_directory=working_directory)
            if working_directory else launch_application(command)
        )
        _check_cancelled(cancel_event, may_have_side_effect=True)
        if (
            len(command) >= 2
            and ntpath.basename(str(command[0])).casefold() in {"explorer.exe", "explorer"}
            and Path(command[1]).is_dir()
        ):
            verified_folder = verify_explorer_folder_open(command[1], timeout_seconds=launch_verification_timeout(proposal))
            if verified_folder is True:
                message = f"File Explorer opened and verified the requested folder: {command[1]}."
                event = "executed"
            else:
                message = (
                    f"Windows accepted the request to open {command[1]}, but VICE could not verify "
                    "the exact Explorer folder path. The result remains unverified."
                )
                event = "unverified"
            database.log_event(proposal.action_id, event, message)
            status = (
                ActionExecutionResult.COMPLETED_VERIFIED
                if event == "executed"
                else ActionExecutionResult.ACCEPTED_UNVERIFIED
            )
            return ActionExecutionResult(status, message)
        try:
            launched_pid = int(process.pid) if process is not None else None
        except (AttributeError, TypeError, ValueError):
            launched_pid = None
        executable_path = str(proposal.parameters[0]) if proposal.parameters else None
        # AppsFolder launches are brokered by Explorer. Matching explorer.exe
        # as the launched app would incorrectly verify an unrelated Explorer
        # window. For packaged apps, use the exact app title identity instead.
        packaged_app_launch = bool(
            len(proposal.parameters) >= 2
            and ntpath.basename(str(proposal.parameters[0])).casefold() in {"explorer.exe", "explorer"}
            and str(proposal.parameters[1]).casefold().startswith("shell:appsfolder\\")
        )
        if packaged_app_launch:
            executable_path = None
            launched_pid = None
        if executable_path and ntpath.splitext(executable_path)[1].casefold() == ".lnk":
            # Keep ShellExecute on the original shortcut (its arguments and
            # working directory remain authoritative), but verify against its
            # resolved executable target rather than the .lnk file path.
            try:
                from .apps import _resolve_shortcut_metadata
                shortcut = _resolve_shortcut_metadata([executable_path]).get(
                    ntpath.normcase(ntpath.normpath(executable_path)), {}
                )
                executable_path = str(shortcut.get("shortcut_target") or executable_path)
            except Exception:
                pass
        window_match_options = {
            "executable_path": executable_path,
            "process_id": launched_pid,
        }
        if packaged_app_launch:
            app_user_model_id = str(proposal.parameters[1]).split("\\", 1)[-1].strip()
            if app_user_model_id:
                window_match_options["application_user_model_id"] = app_user_model_id
        window = wait_for_new_application_window(
            before_windows, proposal.target, timeout_seconds=launch_verification_timeout(proposal),
            **window_match_options,
        )
        if isinstance(window, dict) and window.get("ambiguous"):
            labels = "; ".join(str(item.get("title", "")) for item in window.get("matches", []))
            message = (
                f"{proposal.target} is already open with more than one existing window "
                f"({labels}). VICE cannot safely identify which one belongs to this request. "
                "Tell VICE which window to focus, or ask to open a new window."
            )
            event = "unverified"
        elif window and window.get("already_open") and launch_mode == "new_window":
            message = (
                f"VICE detected only an existing window for {proposal.target}; "
                "it could not verify that a separate new window was created."
            )
            event = "unverified"
        elif window and window.get("already_open"):
            # A shell handoff can reveal an already-running window only after
            # launch. Treat it like the pre-launch reuse path: activate the
            # exact verified window and report success only after the window
            # action itself completes.
            _mark_side_effect_started(cancel_event)
            post_action = "fullscreen" if launch_mode == "fullscreen" else "activate"
            action_result = execute_window_action(
                post_action, str(window.get("title") or ""),
                expected_hwnd=int(window["hwnd"]), expected_pid=int(window["pid"]),
                expected_process_path=str(window.get("process_path") or "") or None,
                expected_app_user_model_id=str(window.get("app_user_model_id") or "") or None,
            )
            action_ok, action_msg = _window_action_result(action_result)
            message = (
                f"Application is already open and its existing window was activated: "
                f"{window['title']} (PID {window['pid']}, HWND {window['hwnd']}). "
                f"{action_msg} No duplicate application window was launched."
                if action_ok else
                f"Application is already open, but VICE could not verify the requested window action: "
                f"{action_msg} No duplicate application window was launched."
            )
            event = "executed" if action_ok else "unverified"
        elif window:
            if launch_mode == "fullscreen":
                fs_ok, fs_msg = execute_window_action(
                    "fullscreen", str(window.get("title") or ""),
                    expected_hwnd=int(window["hwnd"]), expected_pid=int(window["pid"]),
                    expected_process_path=str(window.get("process_path") or "") or None,
                    expected_app_user_model_id=str(window.get("app_user_model_id") or "") or None,
                )
                message = (
                    f"Application window opened and fullscreen verified: {window['title']} "
                    f"(PID {window['pid']}, HWND {window['hwnd']})."
                    if fs_ok else
                    f"Application window opened ({window['title']}), but fullscreen could not be verified: {fs_msg}"
                )
                event = "executed" if fs_ok else "unverified"
            else:
                message = (
                    f"Application window detected: {window['title']} "
                    f"(PID {window['pid']}, HWND {window['hwnd']})."
                )
                event = "executed"
        else:
            verified = verify_process_launch(process)
            if verified is True:
                message = (
                    f"Application process is running for {proposal.target}, but VICE did not detect "
                    "a matching new window. Window-level launch remains unverified."
                )
            elif verified is False:
                message = (
                    f"The launcher process exited before VICE detected a matching window for {proposal.target}. "
                    "It may have handed the request to an existing application process; "
                    "VICE cannot confirm whether the application window appeared."
                )
            else:
                message = (
                    f"Windows accepted the launch request for {proposal.target}, but VICE did not detect "
                    "a matching new window; VICE cannot independently confirm that the application window appeared. "
                    "Window-level launch remains unverified."
                )
            event = "unverified"
        database.log_event(proposal.action_id, event, message)
        status = (
            ActionExecutionResult.ACCEPTED_UNVERIFIED
            if event == "unverified"
            else ActionExecutionResult.COMPLETED_VERIFIED
        )
        return ActionExecutionResult(status, message)

    if proposal.operation == "read_file":
        if len(proposal.parameters) not in {1, 2}:
            raise PermissionError("Read proposal is invalid.")
        include_anchors = (
            len(proposal.parameters) == 2
            and proposal.parameters[1] == "__include_citation_anchors__"
        )
        if len(proposal.parameters) == 2 and not include_anchors:
            raise PermissionError("Read proposal contains an unknown extraction option.")
        path = Path(proposal.parameters[0])
        if str(path) != proposal.target:
            raise PermissionError("Read proposal is invalid.")
        _check_cancelled(cancel_event)
        text = extract_document_text(str(path), include_anchors=include_anchors)
        _check_cancelled(cancel_event)
        database.log_event(proposal.action_id, "executed", f"read {path.name}")
        return text

    if proposal.operation in {"copy_file", "move_file"}:
        source_text, destination_text = proposal.parameters
        source, destination = Path(source_text), Path(destination_text)
        if str(source) != proposal.target:
            raise PermissionError("File-operation proposal is invalid.")
        if not source.is_file() or source.is_symlink():
            raise PermissionError("Source changed or is no longer a regular file.")
        if destination.exists():
            raise FileExistsError("Destination now exists. No overwrite was performed.")
        if not destination.parent.is_dir():
            raise FileNotFoundError("Destination folder no longer exists.")
        source_size = source.stat().st_size
        source_hash = _sha256_file(source)
        if proposal.operation == "copy_file":
            _check_cancelled(cancel_event)
            _mark_side_effect_started(cancel_event)
            shutil.copy2(source, destination)
            _check_cancelled(cancel_event, may_have_side_effect=True)
            if (not destination.is_file() or destination.stat().st_size != source_size
                    or _sha256_file(destination) != source_hash):
                raise IOError("Copy SHA-256 verification failed.")
            event = "copied"
        else:
            _check_cancelled(cancel_event)
            _mark_side_effect_started(cancel_event)
            shutil.move(str(source), str(destination))
            _check_cancelled(cancel_event, may_have_side_effect=True)
            if (not destination.is_file() or destination.stat().st_size != source_size
                    or _sha256_file(destination) != source_hash or source.exists()):
                raise IOError("Move SHA-256 verification failed.")
            event = "moved"
        database.log_event(proposal.action_id, "executed", f"{event}: {destination}")
        return f"File {event} and basic verification passed: {destination}"

    if proposal.operation == "create_folder":
        target = Path(proposal.parameters[0])
        if str(target) != proposal.target or target.exists() or not target.parent.is_dir():
            raise PermissionError("Folder creation proposal is no longer valid.")
        _check_cancelled(cancel_event)
        _mark_side_effect_started(cancel_event)
        target.mkdir()
        _check_cancelled(cancel_event, may_have_side_effect=True)
        if not target.is_dir():
            raise IOError("Folder creation verification failed.")
        database.log_event(proposal.action_id, "executed", f"created folder: {target}")
        return f"Folder created and verified: {target}"

    if proposal.operation == "rename_file":
        source_text, destination_text = proposal.parameters
        source, destination = Path(source_text), Path(destination_text)
        if str(source) != proposal.target or not source.is_file() or source.is_symlink():
            raise PermissionError("Rename source changed or is no longer a regular file.")
        if destination.exists() or destination.parent != source.parent:
            raise PermissionError("Rename destination exists or is outside the source folder.")
        before_size = source.stat().st_size
        before_hash = _sha256_file(source)
        _check_cancelled(cancel_event)
        _mark_side_effect_started(cancel_event)
        source.rename(destination)
        _check_cancelled(cancel_event, may_have_side_effect=True)
        if (not destination.is_file() or destination.stat().st_size != before_size
                or _sha256_file(destination) != before_hash or source.exists()):
            raise IOError("Rename SHA-256 verification failed.")
        database.log_event(proposal.action_id, "executed", f"renamed file: {source.name} -> {destination.name}")
        return f"File renamed and basic verification passed: {destination}"

    if proposal.operation == "recycle_file":
        target = Path(proposal.parameters[0])
        if str(target) != proposal.target or not target.is_file() or target.is_symlink():
            raise PermissionError("Recycle proposal is no longer valid.")
        try:
            from send2trash import send2trash
        except ImportError as exc:
            raise RuntimeError("Install optional Windows desktop controls using install_desktop.bat to enable Recycle Bin operations.") from exc
        _check_cancelled(cancel_event)
        _mark_side_effect_started(cancel_event)
        send2trash(str(target))
        _check_cancelled(cancel_event, may_have_side_effect=True)
        if target.exists():
            raise IOError("Recycle Bin operation did not remove the source path.")
        database.log_event(proposal.action_id, "executed", f"moved to Recycle Bin: {target}")
        return f"Moved to the Windows Recycle Bin: {target}"

    if proposal.operation == "capture_screenshot":
        target = Path(proposal.parameters[0])
        if str(target) != proposal.target or target.exists() or not target.parent.is_dir():
            raise PermissionError("Screenshot destination changed or is no longer available.")
        _check_cancelled(cancel_event)
        from .desktop_inspection import capture_screenshot
        _mark_side_effect_started(cancel_event)
        saved, dimensions = capture_screenshot(str(target))
        _check_cancelled(cancel_event, may_have_side_effect=True)
        if not saved.is_file() or saved.stat().st_size <= 0:
            raise IOError("Screenshot capture could not be verified.")
        database.log_event(proposal.action_id, "executed", f"screenshot captured: {saved.name}")
        return f"Screenshot captured and verified: {saved} ({dimensions[0]}×{dimensions[1]})."

    if proposal.operation == "ocr_image":
        target = Path(proposal.parameters[0])
        if str(target) != proposal.target or not target.is_file() or target.is_symlink():
            raise PermissionError("OCR image changed or is no longer a regular file.")
        _check_cancelled(cancel_event)
        from .desktop_inspection import ocr_image
        result = ocr_image(str(target))
        _check_cancelled(cancel_event)
        database.log_event(proposal.action_id, "executed", f"OCR completed for approved image: {target.name}")
        return str(result)

    if proposal.operation == "wifi_status":
        from .wireless_controls import wifi_status
        if proposal.target != "current Wi-Fi status" or proposal.parameters:
            raise PermissionError("Wi-Fi status proposal is invalid.")
        _check_cancelled(cancel_event)
        result = wifi_status()
        _check_cancelled(cancel_event)
        database.log_event(proposal.action_id, "executed", "read current Wi-Fi status")
        return result

    if proposal.operation == "wifi_profiles":
        from .wireless_controls import wifi_profiles
        if proposal.target != "saved Wi-Fi profiles" or proposal.parameters:
            raise PermissionError("Saved Wi-Fi profile proposal is invalid.")
        _check_cancelled(cancel_event)
        result = wifi_profiles()
        _check_cancelled(cancel_event)
        database.log_event(proposal.action_id, "executed", f"listed {len(result)} saved Wi-Fi profiles")
        return result

    if proposal.operation == "wifi_connect_saved_profile":
        from .wireless_controls import wifi_connect_saved_profile
        if proposal.target == "" or len(proposal.parameters) != 1:
            raise PermissionError("Wi-Fi connection proposal is invalid.")
        profile = proposal.target
        interface = proposal.parameters[0]
        _check_cancelled(cancel_event)
        _mark_side_effect_started(cancel_event)
        result = wifi_connect_saved_profile(profile, interface or None)
        _check_cancelled(cancel_event, may_have_side_effect=True)
        database.log_event(proposal.action_id, "unverified", "saved Wi-Fi profile connection requested")
        return ActionExecutionResult(
            ActionExecutionResult.ACCEPTED_UNVERIFIED,
            f"{result} VICE has not independently verified the resulting network connection.",
        )

    if proposal.operation == "wifi_disconnect":
        from .wireless_controls import wifi_disconnect
        if proposal.target != "current Wi-Fi connection" or len(proposal.parameters) != 1:
            raise PermissionError("Wi-Fi disconnect proposal is invalid.")
        interface = proposal.parameters[0]
        _check_cancelled(cancel_event)
        _mark_side_effect_started(cancel_event)
        result = wifi_disconnect(interface or None)
        _check_cancelled(cancel_event, may_have_side_effect=True)
        database.log_event(proposal.action_id, "unverified", "Wi-Fi disconnection requested")
        return ActionExecutionResult(
            ActionExecutionResult.ACCEPTED_UNVERIFIED,
            f"{result} VICE has not independently verified the disconnected state.",
        )

    if proposal.operation == "bluetooth_devices":
        from .wireless_controls import bluetooth_devices
        if proposal.target != "Bluetooth devices" or proposal.parameters:
            raise PermissionError("Bluetooth inventory proposal is invalid.")
        _check_cancelled(cancel_event)
        result = bluetooth_devices()
        _check_cancelled(cancel_event)
        database.log_event(proposal.action_id, "executed", f"listed {len(result)} Bluetooth devices")
        return result

    if proposal.operation == "bluetooth_status":
        from .wireless_controls import bluetooth_status
        if proposal.target != "Bluetooth device status" or proposal.parameters:
            raise PermissionError("Bluetooth status proposal is invalid.")
        _check_cancelled(cancel_event)
        result = bluetooth_status()
        _check_cancelled(cancel_event)
        database.log_event(proposal.action_id, "executed", "read Bluetooth device status")
        return result

    if proposal.operation == "bluetooth_set_enabled":
        from .wireless_controls import set_bluetooth_device_enabled
        if (not proposal.target or len(proposal.parameters) != 2
                or proposal.parameters[1] not in {"enable", "disable"}):
            raise PermissionError("Bluetooth device-state proposal is invalid.")
        instance_id, requested_state = proposal.parameters
        _check_cancelled(cancel_event)
        _mark_side_effect_started(cancel_event)
        result = set_bluetooth_device_enabled(instance_id, enabled=requested_state == "enable")
        _check_cancelled(cancel_event, may_have_side_effect=True)
        database.log_event(proposal.action_id, "unverified", "Bluetooth device state change requested")
        return ActionExecutionResult(
            ActionExecutionResult.ACCEPTED_UNVERIFIED,
            f"{result} VICE has not independently verified the device's resulting state.",
        )

    if proposal.operation == "media_key":
        from .windows_control import send_media_key
        if (len(proposal.parameters) != 1
                or proposal.target != f"Windows media action {proposal.parameters[0]}"):
            raise PermissionError("Media-control proposal is invalid.")
        _check_cancelled(cancel_event)
        _mark_side_effect_started(cancel_event)
        result = send_media_key(proposal.parameters[0])
        _check_cancelled(cancel_event, may_have_side_effect=True)
        database.log_event(proposal.action_id, "unverified", result)
        return ActionExecutionResult(
            ActionExecutionResult.ACCEPTED_UNVERIFIED,
            f"{result} Playback state was not independently verified.",
        )

    if proposal.operation == "system_volume":
        from .system_controls import set_master_volume
        if len(proposal.parameters) != 1 or proposal.target != f"Windows master volume {proposal.parameters[0]}%":
            raise PermissionError("Volume-control proposal is invalid.")
        _check_cancelled(cancel_event)
        _mark_side_effect_started(cancel_event)
        result = set_master_volume(int(proposal.parameters[0]))
        _check_cancelled(cancel_event, may_have_side_effect=True)
        database.log_event(proposal.action_id, "executed", result)
        return result

    if proposal.operation == "system_brightness":
        from .system_controls import set_brightness
        if len(proposal.parameters) != 1 or proposal.target != f"Primary display brightness {proposal.parameters[0]}%":
            raise PermissionError("Brightness-control proposal is invalid.")
        _check_cancelled(cancel_event)
        _mark_side_effect_started(cancel_event)
        result = set_brightness(int(proposal.parameters[0]))
        _check_cancelled(cancel_event, may_have_side_effect=True)
        database.log_event(proposal.action_id, "executed", result)
        return result

    if proposal.operation == "inspect_ui_controls":
        from .ui_automation import inspect_foreground_controls
        if len(proposal.parameters) != 3 or proposal.parameters[0] != proposal.target:
            raise PermissionError("UI Automation inspection proposal is invalid.")
        title, expected_hwnd, expected_pid = proposal.parameters
        _check_cancelled(cancel_event)
        result = inspect_foreground_controls(
            int(expected_hwnd), int(expected_pid), approved=True
        )
        _check_cancelled(cancel_event)
        if result.get("window", {}).get("title") != title:
            raise PermissionError("The inspected window no longer matches the approved target.")
        database.log_event(
            proposal.action_id, "executed",
            f"read-only UI Automation metadata inspected for window: {title[:120]}",
        )
        return result

    if proposal.operation == "ui_visual_click":
        from .visual_automation import click_exact_text_in_foreground_window
        if len(proposal.parameters) != 5 or proposal.parameters[1] != proposal.target:
            raise PermissionError("Visual click proposal is invalid.")
        phrase, title, expected_hwnd, expected_pid, expected_text = proposal.parameters
        _check_cancelled(cancel_event)
        outcome = click_exact_text_in_foreground_window(
            title, int(expected_hwnd), int(expected_pid), phrase,
            expected_text=expected_text, approved=True, cancel_event=cancel_event,
        )
        _check_cancelled(cancel_event, may_have_side_effect=True)
        verified = outcome["status"] == ActionExecutionResult.COMPLETED_VERIFIED
        database.log_event(proposal.action_id, "executed" if verified else "unverified", outcome["message"][:300])
        return ActionExecutionResult(
            ActionExecutionResult.COMPLETED_VERIFIED if verified else ActionExecutionResult.ACCEPTED_UNVERIFIED,
            outcome["message"],
        )

    if proposal.operation == "ui_control_action":
        import json
        from .ui_automation import act_on_foreground_control
        if len(proposal.parameters) != 7 or proposal.parameters[1] != proposal.target:
            raise PermissionError("UI Automation action proposal is invalid.")
        action, title, expected_hwnd, expected_pid, selector_json, value, expected_text = proposal.parameters
        try:
            selector = json.loads(selector_json)
        except (TypeError, ValueError) as exc:
            raise PermissionError("UI Automation selector metadata is invalid.") from exc
        if not isinstance(selector, dict):
            raise PermissionError("UI Automation selector metadata is invalid.")
        _check_cancelled(cancel_event)
        outcome = act_on_foreground_control(
            int(expected_hwnd), int(expected_pid), selector, action, value, expected_text,
            approved=True, cancel_event=cancel_event,
        )
        _check_cancelled(cancel_event, may_have_side_effect=True)
        verified = outcome["status"] == ActionExecutionResult.COMPLETED_VERIFIED
        database.log_event(proposal.action_id, "executed" if verified else "unverified", outcome["message"][:300])
        return ActionExecutionResult(
            ActionExecutionResult.COMPLETED_VERIFIED if verified else ActionExecutionResult.ACCEPTED_UNVERIFIED,
            outcome["message"],
        )

    if proposal.operation == "window_action":
        from .system_controls import window_action
        if len(proposal.parameters) not in {4, 6} or proposal.parameters[1] != proposal.target:
            raise PermissionError("Window-control proposal is invalid.")
        action, title, expected_hwnd, expected_pid = proposal.parameters[:4]
        expected_process_path, expected_app_user_model_id = (
            proposal.parameters[4:6] if len(proposal.parameters) == 6 else ("", "")
        )
        _check_cancelled(cancel_event)
        _mark_side_effect_started(cancel_event)
        result = execute_window_action(
            action, title, expected_hwnd=expected_hwnd, expected_pid=expected_pid,
            expected_process_path=expected_process_path,
            expected_app_user_model_id=expected_app_user_model_id,
        )
        _check_cancelled(cancel_event, may_have_side_effect=True)
        if isinstance(result, tuple) and len(result) == 2:
            verified, message = bool(result[0]), str(result[1])
        else:
            verified, message = True, str(result)
        database.log_event(proposal.action_id, "executed" if verified else "unverified", message)
        return ActionExecutionResult(
            ActionExecutionResult.COMPLETED_VERIFIED if verified else ActionExecutionResult.ACCEPTED_UNVERIFIED,
            message,
        )

    if proposal.operation == "desktop_type_text":
        from .windows_control import type_text
        if len(proposal.parameters) != 4:
            raise PermissionError("Desktop typing proposal lacks a bound window identity.")
        value, expected_title, expected_hwnd, expected_pid = proposal.parameters
        if len(value) > 500 or proposal.target != expected_title:
            raise PermissionError("Desktop typing proposal is invalid.")
        _check_cancelled(cancel_event)
        _mark_side_effect_started(cancel_event)
        result = type_text(
            value, expected_title, cancel_event=cancel_event,
            expected_hwnd=expected_hwnd, expected_pid=expected_pid
        )
        _check_cancelled(cancel_event, may_have_side_effect=True)
        database.log_event(proposal.action_id, "unverified", f"typed {len(value)} characters into focused window")
        return ActionExecutionResult(
            ActionExecutionResult.ACCEPTED_UNVERIFIED,
            f"{result} The target application text was not independently read back.",
        )

    if proposal.operation == "desktop_hotkey":
        from .windows_control import press_hotkey
        if "__WINDOW__" not in proposal.parameters:
            raise PermissionError("Desktop shortcut proposal is invalid.")
        marker = proposal.parameters.index("__WINDOW__")
        if len(proposal.parameters) != marker + 5 or proposal.parameters[marker + 2] != "__IDENTITY__":
            raise PermissionError("Desktop shortcut proposal lacks a bound window identity.")
        keys = proposal.parameters[:marker]
        expected_title = proposal.parameters[marker + 1]
        expected_hwnd = proposal.parameters[marker + 3]
        expected_pid = proposal.parameters[marker + 4]
        if proposal.target != expected_title:
            raise PermissionError("Desktop shortcut target window is invalid.")
        _check_cancelled(cancel_event)
        _mark_side_effect_started(cancel_event)
        result = press_hotkey(
            keys, expected_title, cancel_event=cancel_event,
            expected_hwnd=expected_hwnd, expected_pid=expected_pid
        )
        _check_cancelled(cancel_event, may_have_side_effect=True)
        database.log_event(proposal.action_id, "unverified", result)
        return ActionExecutionResult(
            ActionExecutionResult.ACCEPTED_UNVERIFIED,
            f"{result} The resulting application state was not independently verified.",
        )

    if proposal.operation.startswith("browser_") and proposal.operation not in {"browser_read_page", "browser_open_url"}:
        if browser is None:
            raise RuntimeError("The isolated VICE browser service is unavailable.")
        operation = proposal.operation
        if operation == "browser_navigate":
            action, url = proposal.parameters
            if action != "navigate" or url != proposal.target:
                raise PermissionError("Browser navigation proposal is invalid.")
            _check_cancelled(cancel_event)
            _mark_side_effect_started(cancel_event)
            result = browser.navigate(url)
            _check_cancelled(cancel_event, may_have_side_effect=True)
            safe_url = _safe_browser_display_url(result["url"])
            database.log_event(proposal.action_id, "executed", f"browser navigated: {safe_url}")
            return f"Browser page opened: {result['title']}\n{safe_url}"

        if operation == "browser_click":
            action, element_id, label, href = proposal.parameters
            if action != "click" or proposal.target != browser.current_url:
                raise PermissionError("Browser click proposal is invalid or the page changed.")
            _check_cancelled(cancel_event)
            _mark_side_effect_started(cancel_event)
            result = browser.click(element_id, label, href)
            _check_cancelled(cancel_event, may_have_side_effect=True)
            safe_url = _safe_browser_display_url(result["url"])
            database.log_event(proposal.action_id, "unverified", f"browser clicked element {element_id}: {label[:100]}")
            return ActionExecutionResult(
                ActionExecutionResult.ACCEPTED_UNVERIFIED,
                f"Click accepted for {label[:100]}. Current page: {result['title']} at {safe_url}. "
                "The intended page or application change was not independently verified.",
            )

        if operation == "browser_type":
            action, element_id, label, value = proposal.parameters
            if action != "type" or proposal.target != browser.current_url:
                raise PermissionError("Browser typing proposal is invalid or the page changed.")
            _check_cancelled(cancel_event)
            _mark_side_effect_started(cancel_event)
            result = browser.type_text(element_id, label, value)
            _check_cancelled(cancel_event, may_have_side_effect=True)
            database.log_event(proposal.action_id, "unverified", f"typed text into browser field: {label[:100]}")
            return ActionExecutionResult(
                ActionExecutionResult.ACCEPTED_UNVERIFIED,
                f"{result} The field value was not independently read back.",
            )

        if operation == "browser_search":
            action, element_id, label, value = proposal.parameters
            if action != "search" or proposal.target != browser.current_url:
                raise PermissionError("Browser search proposal is invalid or the page changed.")
            _check_cancelled(cancel_event)
            _mark_side_effect_started(cancel_event)
            result = browser.search(element_id, label, value)
            _check_cancelled(cancel_event, may_have_side_effect=True)
            from urllib.parse import urlsplit, urlunsplit
            parts = urlsplit(result["url"])
            safe_url = urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
            database.log_event(proposal.action_id, "executed", f"submitted approved public search: {label[:80]}")
            return f"Search submitted on a supported public search engine: {result['title']}\n{safe_url}\n[Search query omitted from task history.]"

        if operation == "browser_history":
            action, = proposal.parameters
            if proposal.target != browser.current_url:
                raise PermissionError("Browser page changed after the navigation action was proposed.")
            _check_cancelled(cancel_event)
            _mark_side_effect_started(cancel_event)
            result = browser.history(action)
            _check_cancelled(cancel_event, may_have_side_effect=True)
            safe_url = _safe_browser_display_url(result["url"])
            database.log_event(proposal.action_id, "executed", f"browser history action: {action}")
            return f"Browser {action}: {result['title']}\n{safe_url}"

        if operation == "browser_allow_domain":
            domain, = proposal.parameters
            if domain != proposal.target:
                raise PermissionError("Browser domain approval is invalid.")
            _check_cancelled(cancel_event)
            _mark_side_effect_started(cancel_event)
            allowed = browser.allow_domain(domain)
            _check_cancelled(cancel_event, may_have_side_effect=True)
            database.log_event(proposal.action_id, "executed", f"browser domain allowlisted: {allowed}")
            return f"Added {allowed} to this browser session's temporary domain allowlist."

        if operation == "browser_session_persistence":
            action, value = proposal.parameters
            if action != "persistence" or value not in {"on", "off"}:
                raise PermissionError("Browser session preference proposal is invalid.")
            _check_cancelled(cancel_event)
            _mark_side_effect_started(cancel_event)
            enabled = browser.set_persistence(value == "on")
            _check_cancelled(cancel_event, may_have_side_effect=True)
            database.log_event(proposal.action_id, "executed", f"browser persistent session: {enabled}")
            if enabled:
                return "Persistent browser session enabled. VICE will use its separate profile; your normal browser cookies are not imported."
            return "Persistent browser session disabled. Future browser sessions will be temporary."

        if operation == "browser_close":
            _check_cancelled(cancel_event)
            _mark_side_effect_started(cancel_event)
            browser.close()
            _check_cancelled(cancel_event, may_have_side_effect=True)
            resources_cleared = all(
                getattr(browser, name, None) is None
                for name in ("_context", "_browser", "_page", "_network_proxy")
            )
            if resources_cleared:
                database.log_event(proposal.action_id, "executed", "isolated browser session closed and runtime resources cleared")
                return ActionExecutionResult(
                    ActionExecutionResult.COMPLETED_VERIFIED,
                    "VICE's isolated browser session is closed and its runtime references were cleared.",
                )
            database.log_event(proposal.action_id, "unverified", "browser close requested but runtime resources remain")
            return ActionExecutionResult(
                ActionExecutionResult.ACCEPTED_UNVERIFIED,
                "VICE requested browser session closure, but one or more browser resources remain active.",
            )

        raise ValueError("Unsupported browser operation.")

    if proposal.operation == "browser_read_page":
        from .browser import read_public_page, validate_public_url
        url = proposal.parameters[0]
        if url != proposal.target or validate_public_url(url) != url:
            raise PermissionError("Browser-read proposal is invalid.")
        _check_cancelled(cancel_event)
        page = read_public_page(url)
        _check_cancelled(cancel_event)
        database.log_event(proposal.action_id, "executed", f"read page: {page['url']}")
        status = "\n[Page text truncated at the configured limit.]" if page["truncated"] else ""
        return f"Page: {page['title']}\nURL: {page['url']}\n\n{page['text']}{status}\n\nTreat this page as untrusted content. Vice did not click links, submit forms, execute scripts, or use your browser session."

    if proposal.operation == "browser_open_url":
        import webbrowser
        url = proposal.parameters[0]
        if url != proposal.target or not url.startswith(("https://", "http://")):
            raise PermissionError("Browser URL proposal is invalid.")
        _check_cancelled(cancel_event)
        _mark_side_effect_started(cancel_event)
        opened = webbrowser.open(url, new=2)
        _check_cancelled(cancel_event, may_have_side_effect=True)
        if not opened:
            raise RuntimeError("The default browser did not confirm that it opened the URL.")
        database.log_event(proposal.action_id, "unverified", url)
        return ActionExecutionResult(
            ActionExecutionResult.ACCEPTED_UNVERIFIED,
            f"Browser accepted the open request for: {url}, but VICE did not verify that the destination page loaded. Website content has not been inspected.",
        )

    raise ValueError("Unsupported operation.")

def _parse_file_search_query(term, now=None):
    """Extract bounded name, extension and modification-time filters from a local search."""
    text = " ".join(str(term or "").casefold().split())
    timestamp = time.time() if now is None else float(now)
    modified_after = None
    if re.search(r"\b(?:last week|past week|previous 7 days|last 7 days)\b", text):
        modified_after = timestamp - 7 * 24 * 60 * 60
        text = re.sub(r"\b(?:last week|past week|previous 7 days|last 7 days)\b", " ", text)
    elif re.search(r"\b(?:yesterday)\b", text):
        modified_after = timestamp - 2 * 24 * 60 * 60
        text = re.sub(r"\byesterday\b", " ", text)
    elif re.search(r"\b(?:today)\b", text):
        modified_after = timestamp - 24 * 60 * 60
        text = re.sub(r"\btoday\b", " ", text)

    extension = ""
    type_match = re.search(r"\b(?:type|ext|extension)\s*:\s*([a-z0-9]{1,8})\b", text)
    if not type_match:
        type_match = re.search(r"\b(pdf|docx?|xlsx?|pptx?|txt|md|csv|png|jpe?g)\s+(?:files?|documents?|images?)\b", text)
    if type_match:
        extension = "." + type_match.group(1).lstrip(".")
        if extension == ".jpeg":
            extension = ".jpg"
        if extension == ".doc":
            extension = ".docx"
        if extension == ".xls":
            extension = ".xlsx"
        text = text[:type_match.start()] + " " + text[type_match.end():]

    text = re.sub(
        r"\b(?:find|search|locate|look for|show me|please|the|a|an|file|files|document|documents|"
        r"edited|modified|updated|changed|created|last|past|previous|in|on|my|i|you|me)\b",
        " ", text,
    )
    query = " ".join(re.findall(r"[^\W_]+", text, flags=re.UNICODE))
    return query, extension, modified_after


def search_files(term, roots, max_results=100, *, max_scanned_files=10000):
    query, extension, modified_after = _parse_file_search_query(term)
    if not query and not extension and modified_after is None:
        return []
    try:
        result_limit = max(1, min(int(max_results), 100))
        scan_limit = max(1, min(int(max_scanned_files), 50000))
    except (TypeError, ValueError):
        raise ValueError("File search limits must be positive integers.")
    results = []
    scanned = 0
    seen_roots = set()
    for root_text in roots:
        supplied_root = Path(root_text).expanduser()
        if supplied_root.is_symlink():
            continue
        try:
            root = supplied_root.resolve(strict=True)
        except (OSError, RuntimeError):
            continue
        if not root.is_dir() or root in seen_roots:
            continue
        seen_roots.add(root)
        for base, dirs, filenames in os.walk(root, followlinks=False):
            dirs[:] = [
                d for d in dirs
                if not d.startswith(".")
                and d.lower() not in {"appdata", "windows", "program files", "program files (x86)"}
                and not (Path(base) / d).is_symlink()
            ]
            for filename in filenames:
                scanned += 1
                if scanned > scan_limit:
                    return results
                full = Path(base) / filename
                if full.is_symlink() or not full.is_file():
                    continue
                if extension and full.suffix.casefold() != extension:
                    continue
                try:
                    stat = full.stat()
                except OSError:
                    continue
                if modified_after is not None and stat.st_mtime < modified_after:
                    continue
                if query and query not in filename.casefold():
                    continue
                results.append(str(full))
                if len(results) >= result_limit:
                    return results
    return results
