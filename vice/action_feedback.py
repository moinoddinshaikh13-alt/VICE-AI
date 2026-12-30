"""Consistent, reason-coded feedback for VICE action failures."""

import json
import logging
import re

_FAILURES = {
    "emergency_stop": (
        "Emergency Stop is active.",
        "Press Resume in VICE before requesting another action.",
    ),
    "confirmation_required": (
        "VICE needs your explicit confirmation before this action can run.",
        "Review the exact target and approve the action in VICE.",
    ),
    "not_understood": (
        "VICE could not understand the requested computer action.",
        "Restate the operation and name the exact target.",
    ),
    "target_not_found": (
        "VICE could not find a unique matching target.",
        "Use the application's or file's exact displayed name.",
    ),
    "policy_blocked": (
        "VICE blocked the action because it did not pass the safety policy.",
        "Review the target and permissions, then submit a new request.",
    ),
    "preparation_failed": (
        "VICE could not prepare a safe action plan.",
        "No action was executed; clarify the target and try again.",
    ),
    "execution_failed": (
        "VICE could not complete the approved action.",
        "Completion has not been confirmed; inspect the target before retrying.",
    ),
    "verification_failed": (
        "VICE could not verify that the requested action completed.",
        "Check the target's current state before asking VICE to try again.",
    ),
    "unsupported": (
        "That operation is not currently supported by VICE.",
        "Ask for a supported operation or use the relevant VICE page.",
    ),
    "local_report_failed": (
        "VICE could not retrieve the requested local system information.",
        "Check that the relevant Windows service or permission is available.",
    ),
    "reminder_failed": (
        "VICE could not save the reminder.",
        "Check the date and time, then try again.",
    ),
    "workflow_failed": (
        "VICE could not complete the requested workflow operation.",
        "Check the workflow and scheduler status; no successful completion is confirmed.",
    ),
    "summary_failed": (
        "VICE could not update the conversation summary.",
        "Your existing conversation history is unchanged; check local storage and try again.",
    ),
}


def build_action_failure(reason_code, *, detail="", suggestion=None, diagnostic_detail=""):
    """Build a concise failure message; diagnostic details stay in local logs."""
    if diagnostic_detail:
        logging.getLogger(__name__).debug(
            "Suppressed action diagnostic detail."
        )
    code = str(reason_code or "").strip().casefold()
    heading, default_suggestion = _FAILURES.get(
        code, _FAILURES["execution_failed"]
    )
    parts = [heading]
    safe_detail = str(detail or "").strip()
    if safe_detail and not _INTERNAL_DIAGNOSTIC.search(safe_detail):
        parts.append(safe_detail[:500])
    next_step = str(suggestion or default_suggestion).strip()
    if next_step:
        parts.append(next_step[:300])
    return " ".join(parts)


# These descriptions are presentation-only. They are built from the exact
# operation/target already approved by the broker; they never choose or execute
# an operation and never expose proposal IDs, inventory data or executor logs.
_INTERNAL_DIAGNOSTIC = re.compile(
    r"\b(?:action_id|proposal_id|conversation_id|task_id|hwnd|pid)\s*[:=]|"
    r"\b(?:password|passwd|token|api[_-]?key|secret|authorization|cookie)\s*[:=]|"
    r"\bBearer\s+\S+|https?://[^/\s:@]+:[^/@\s]+@|"
    r"(?<![\w])(?:[A-Z]:[\\/]|\\\\|/(?:home|Users)/)|"
    r"\b0x[0-9a-f]{6,}\b|Traceback|File \".+\", line \d+",
    re.IGNORECASE,
)

_PROGRESS_VERBS = {
    "open_app": ("open", "opened"),
    "open_application": ("open", "opened"),
    "close_app": ("close", "closed"),
    "close_window": ("close", "closed"),
    "minimize_window": ("minimize", "minimized"),
    "maximize_window": ("maximize", "maximized"),
    "restore_window": ("restore", "restored"),
    "focus_window": ("switch to", "switched to"),
    "activate_window": ("switch to", "switched to"),
    "open_url": ("open", "opened"),
    "search_files": ("search for", "searched for"),
    "read_file": ("read", "read"),
    "summarize_file": ("summarize", "summarized"),
    "copy_file": ("copy", "copied"),
    "move_file": ("move", "moved"),
    "rename_file": ("rename", "renamed"),
    "recycle_file": ("move to the Recycle Bin", "moved to the Recycle Bin"),
    "create_folder": ("create", "created"),
    "system_volume": ("set system volume to", "set system volume to"),
    "system_brightness": ("set screen brightness to", "set screen brightness to"),
    "media_key": ("control media playback", "controlled media playback"),
    "desktop_type_text": ("type the requested text in the active window", "typed the requested text in the active window"),
    "desktop_hotkey": ("send the requested keyboard shortcut", "sent the requested keyboard shortcut"),
    "capture_screenshot": ("capture a screenshot", "captured a screenshot"),
    "ocr_image": ("extract text from", "extracted text from"),
    "read_public_webpage": ("read", "read"),
}


def _describe_plan_step(item, *, past=False):
    if not isinstance(item, dict):
        return ""
    operation = str(item.get("operation") or "").strip().casefold()
    action = str(item.get("action") or "").strip().casefold()
    if operation == "window_action" and action:
        verbs = {
            "close": ("close", "closed"),
            "minimize": ("minimize", "minimized"),
            "maximize": ("maximize", "maximized"),
            "restore": ("restore", "restored"),
            "activate": ("focus", "focused"),
            "focus": ("focus", "focused"),
        }.get(action)
    else:
        verbs = _PROGRESS_VERBS.get(operation)
    target = str(item.get("target") or "").strip()
    destination = str(item.get("destination") or "").strip()
    if not verbs or not target or len(target) > 180:
        return ""
    phrase = f"{verbs[1 if past else 0]} {target}"
    if operation in {"copy_file", "move_file", "rename_file"} and destination:
        phrase += f" to {destination}"
    return phrase


def _app_launch_details(action_note):
    """Read legacy name-only and identity-bound application launch notes."""
    note = str(action_note or "")
    if not note.startswith("APP_LAUNCH:"):
        return "", ""
    payload = note.split(":", 1)[1].strip()
    identity, separator, name = payload.partition(":")
    if separator and re.fullmatch(r"[a-f0-9]{64}", identity, re.I) and name.strip():
        return name.strip(), identity.casefold()
    return payload, ""


def build_action_progress(action_note, *, user_request=""):
    """Create concise user-facing progress from a broker-owned control result."""
    note = str(action_note or "")
    if note.startswith("APP_LAUNCH:"):
        target, _identity = _app_launch_details(note)
        if target and len(target) <= 180:
            return f"Opening {target}."
        return "I'm preparing the application you requested."
    if not note.startswith("TASK_PLAN:"):
        return None
    try:
        plan = json.loads(note.split(":", 1)[1])
    except (TypeError, ValueError):
        return "I have the requested steps ready for review."
    if not isinstance(plan, list) or not plan or any(not isinstance(item, dict) for item in plan):
        return "I have the requested steps ready for review."
    descriptions = [_describe_plan_step(item) for item in plan]
    if any(not value for value in descriptions):
        return "I have the requested steps ready for review."
    if len(descriptions) == 1:
        return f"I'll {descriptions[0]}."
    if len(descriptions) == 2:
        return f"I'll {descriptions[0]} and then {descriptions[1]}."
    return f"I'll carry out the {len(descriptions)} requested steps in order."


def build_voice_response(response, *, action_note="", user_request=""):
    """Apply shared response and risk policy before automatic text-to-speech output."""
    raw_source = str(response or "")
    # Check the private record separator before strip(): Python treats \x1e as
    # whitespace, so strip() would otherwise erase the leading marker and let
    # an internal executor record reach the speech engine.
    if "\x1eVICE_STEP_" in raw_source:
        logging.getLogger(__name__).debug("Suppressed internal voice response metadata.")
        return ""
    raw = raw_source.strip()
    if raw.startswith(("TASK_PLAN:", "APP_LAUNCH:")):
        logging.getLogger(__name__).debug("Suppressed internal voice response metadata.")
        return ""
    if _INTERNAL_DIAGNOSTIC.search(raw) or re.match(
        r"^(?:Traceback|[\w.]+(?:Error|Exception):)", raw, re.IGNORECASE
    ):
        return safe_user_error(raw)

    # Keep an explicit safety/approval explanation from the broker. Do not
    # replace it with a generic progress sentence at the voice boundary.
    if raw and re.search(
        r"\b(?:approval (?:is )?required|needs? (?:your )?(?:explicit )?approval|"
        r"requires? (?:your )?(?:explicit )?confirmation|explicit confirmation|"
        r"please (?:review|approve|confirm)|confirmation required)\b",
        raw,
        re.IGNORECASE,
    ):
        return raw

    note = str(action_note or "")
    if note.startswith("APP_LAUNCH:"):
        target, _identity = _app_launch_details(note)
        if target:
            try:
                from vice.permission_policy import requires_confirmation_for_request
                if requires_confirmation_for_request(user_request, "open_app", target):
                    return (
                        f"Opening {target} needs your approval. "
                        "Please review the confirmation in VICE."
                    )
            except Exception as exc:
                logging.getLogger(__name__).warning(
                    "Could not evaluate voice launch confirmation policy (%s).",
                    type(exc).__name__,
                )
                return "The application launch is ready for confirmation in VICE."

    if note.startswith("TASK_PLAN:"):
        try:
            plan = json.loads(note.split(":", 1)[1])
            if not isinstance(plan, list) or not plan or any(
                not isinstance(item, dict) for item in plan
            ):
                raise ValueError("Invalid task plan")
            from vice.permission_policy import requires_confirmation_for_request
            for item in plan:
                operation = str(item.get("operation") or "")
                target = str(item.get("target") or "")
                action = str(
                    item.get("action") or item.get("destination")
                    or item.get("input_text") or item.get("shortcut") or ""
                )
                authorization_request = str(item.get("authorization_request") or user_request)
                if requires_confirmation_for_request(
                    authorization_request, operation, target, action=action
                ):
                    preview = str(
                        item.get("preview") or target or operation or "Requested action"
                    ).strip()[:180]
                    return (
                        f"This step needs your approval: {preview}. "
                        "Please review it in VICE before I continue."
                    )
        except Exception as exc:
            logging.getLogger(__name__).warning(
                "Could not evaluate voice task-plan confirmation policy (%s).",
                type(exc).__name__,
            )
            return "The requested steps are ready for review in VICE."

    progress = build_action_progress(action_note, user_request=user_request)
    value_source = str(progress if progress is not None else raw)
    if "\x1eVICE_STEP_" in value_source:
        logging.getLogger(__name__).debug("Suppressed internal voice response metadata.")
        return ""
    value = value_source.strip()
    if not value:
        return ""
    if value.startswith(("TASK_PLAN:", "APP_LAUNCH:")):
        logging.getLogger(__name__).debug("Suppressed internal voice response metadata.")
        return ""
    if _INTERNAL_DIAGNOSTIC.search(value) or re.match(
        r"^(?:Traceback|[\w.]+(?:Error|Exception):)", value, re.IGNORECASE
    ):
        return safe_user_error(value)
    return value

def wants_detailed_response(user_request):
    """Detect an explicit request for a detailed explanation or report."""
    return bool(re.search(
        r"\b(?:explain|details?|detailed|step[- ]by[- ]step|what happened|what did you do|"
        r"why did|how did|show (?:me )?(?:the )?(?:steps|logs|report|breakdown)|full report|breakdown)\b",
        str(user_request or ""),
        re.IGNORECASE,
    ))


def safe_user_error(error, *, fallback="I couldn't complete that request. Please try again."):
    """Keep exception internals out of chat and voice while retaining safe explanations."""
    raw = str(error or "").strip()
    if not raw:
        return fallback
    if "Technical detail:" in raw:
        safe_part, diagnostic_part = raw.split("Technical detail:", 1)
        logging.getLogger(__name__).debug(
            "Suppressed user-facing technical detail."
        )
        raw = safe_part.strip()
    if (
        re.match(r"^(?:Traceback|[\w.]+(?:Error|Exception):)", raw, re.IGNORECASE)
        or _INTERNAL_DIAGNOSTIC.search(raw)
    ):
        logging.getLogger(__name__).debug("Suppressed user-facing exception detail.")
        return fallback
    lowered = raw.casefold()
    if any(token in lowered for token in ("timed out", "timeout expired", "deadline exceeded")):
        return "That request took too long to finish. You can try again."
    if any(token in lowered for token in ("connection refused", "could not connect", "ollama is unavailable", "failed to connect")):
        return "VICE couldn't reach the local AI service. Check that Ollama is running and try again."
    if any(token in lowered for token in ("cancelled by user", "canceled by user", "request was cancelled")):
        return "The request was cancelled. No further steps were run."
    if len(raw) <= 280 and not re.search(r"Traceback|File \".+\", line \d+", raw):
        return raw
    return fallback


def build_action_outcome(operation, target, *, success, verified=False, user_request="", detail="", reason="", action=""):
    """Render one action from its outcome, not from internal executor messages."""
    item = {"operation": str(operation or ""), "target": str(target or ""), "action": str(action or "")}
    infinitive = _describe_plan_step(item, past=False)
    past = _describe_plan_step(item, past=True)
    if success and verified:
        if wants_detailed_response(user_request) and detail:
            safe_detail = str(detail).strip()
            if safe_detail and not re.match(r"^(?:Traceback|[\w.]+(?:Error|Exception):)", safe_detail, re.IGNORECASE):
                return f"Done — {past}.\n\n{safe_detail[:4000]}"
        return f"Done — {past}."
    if not success:
        safe_reason = safe_user_error(reason, fallback="")
        if safe_reason:
            return f"I couldn't {infinitive}. {safe_reason}"
        if str(operation or "").casefold() == "open_app" and not verified:
            return f"I couldn't verify that {str(target or 'the application')} actually opened. The launch wasn't confirmed."
        return f"I couldn't {infinitive}. The action wasn't confirmed."
    return f"I attempted to {infinitive}, but I couldn't verify that it completed."


def _extract_plan_step_results(raw):
    matches = list(re.finditer(r"(?m)^\x1eVICE_STEP_(\d+)\x1e", raw))
    parsed = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(raw)
        parsed[int(match.group(1))] = raw[match.end():end].strip()
    return parsed


def _step_result_is_unverified(value):
    """Recognize executor wording that explicitly says a side effect was not verified."""
    lowered = str(value or "").casefold()
    return any(marker in lowered for marker in (
        "unverified", "could not verify", "couldn't verify",
        "not verified", "not independently verified",
        "verification failed", "could not be confirmed",
        "couldn't be confirmed", "result was not confirmed",
        "not independently read back", "was not read back", "not read back",
        "not observed", "could not observe", "couldn't observe",
    ))


def build_task_plan_outcome(plan, result, *, user_request=""):
    """Summarize outcomes while preserving requested file/web content and explicit detail."""
    if not isinstance(plan, list) or not plan:
        return safe_user_error(result)
    # Keep the leading record-separator byte intact; str.strip() treats it as whitespace.
    raw = str(result or "")
    if not raw.strip():
        return "No task steps were completed."
    step_results = _extract_plan_step_results(raw)
    completed_count = len(step_results)
    total = len(plan)
    unverified_steps = [
        index for index, item in enumerate(plan, start=1)
        if index in step_results
        and isinstance(item, dict)
        and str(item.get("operation") or "").casefold() not in {
            "read_file", "search_files", "summarize_file", "read_public_webpage", "ocr_image"
        }
        and _step_result_is_unverified(step_results[index])
    ]
    verified_count = completed_count - len(unverified_steps)
    lowered = raw.casefold()
    content_requested = any(
        str(item.get("operation") or "").casefold() in {
            "read_file", "search_files", "summarize_file", "read_public_webpage", "ocr_image"
        }
        for item in plan if isinstance(item, dict)
    )
    detailed = wants_detailed_response(user_request) or content_requested
    failed_match = re.search(r"Plan step (\d+) could not be completed", raw, re.IGNORECASE)
    stopped = any(token in lowered for token in (
        "emergency stop activated", "task cancellation received", "task was cancelled",
    ))

    if detailed:
        sections = []
        for index, item in enumerate(plan, start=1):
            if index not in step_results:
                continue
            operation = str(item.get("operation") or "").casefold()
            value = step_results[index]
            content_operation = operation in {"read_file", "search_files", "summarize_file", "read_public_webpage", "ocr_image"}
            unverified = not content_operation and _step_result_is_unverified(value)
            description = _describe_plan_step(item, past=not unverified) or "completed the requested action"
            if unverified:
                attempted = _describe_plan_step(item, past=False) or "complete the requested action"
                section = f"{index}. Attempted to {attempted}."
            else:
                section = f"{index}. {description[:1].upper() + description[1:]}."
            # Content operations are the requested deliverable. For other
            # operations, keep the action summary and never expose executor logs.
            if content_operation:
                section += "\n" + value[:12000]
            elif wants_detailed_response(user_request) and value and not re.match(
                r"^(?:[\w.]+(?:Error|Exception):|Traceback)", value, re.IGNORECASE
            ):
                section += "\n" + value[:2000]
            sections.append(section)
        if failed_match:
            failed_index = max(0, int(failed_match.group(1)) - 1)
            failed_step = plan[failed_index] if failed_index < total else {}
            failed_action = _describe_plan_step(failed_step, past=False)
            if failed_action:
                sections.append(f"I couldn't {failed_action}; the remaining steps were not run.")
            else:
                sections.append("The next action could not be completed; the remaining steps were not run.")
        elif stopped:
            sections.append("The task was stopped; remaining steps were not run.")
        return "\n\n".join(sections) if sections else safe_user_error(raw)

    if failed_match:
        failed_index = max(0, int(failed_match.group(1)) - 1)
        failed_step = plan[failed_index] if failed_index < total else {}
        infinitive = _describe_plan_step(failed_step, past=False) or "complete the next action"
        reason = safe_user_error(raw, fallback="")
        message = f"Completed {verified_count} of {total} steps with verification. I couldn't {infinitive}; the remaining steps were not run."
        if unverified_steps:
            message += f" {len(unverified_steps)} earlier step(s) were attempted but remain unverified."
        return f"{message} {reason}" if reason and reason not in raw else message
    if stopped:
        if verified_count:
            message = f"Stopped after {verified_count} of {total} steps (verified). The remaining steps were not run."
            if unverified_steps:
                message += f" {len(unverified_steps)} earlier step(s) remain unverified."
            return message
        if unverified_steps:
            return f"Stopped after attempting {len(unverified_steps)} of {total} steps; none of those attempts was verified."
        return f"Stopped before any of the {total} steps ran."
    if unverified_steps:
        return (
            f"VICE attempted the requested task, but could not verify "
            f"{len(unverified_steps)} of {total} steps. Check the current state before retrying."
        )
    if any(token in lowered for token in ("could not complete", "not confirmed", "failed", "error:")):
        return f"VICE couldn't confirm completion of the requested task. Check the current state before retrying."
    if completed_count == total:
        descriptions = [_describe_plan_step(item, past=True) for item in plan]
        if any(not value for value in descriptions):
            return f"Completed all {total} requested steps."
        if len(descriptions) == 1:
            return f"Done — {descriptions[0]}."
        if len(descriptions) == 2:
            return f"Done — {descriptions[0]}, then {descriptions[1]}."
        return f"Done — all {total} requested steps are complete."
    if completed_count:
        return f"Completed {completed_count} of {total} steps. The remaining steps were not run."
    return safe_user_error(raw)
