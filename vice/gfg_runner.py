"""Foreground-session GFG class runner.

The runner is invoked by an explicitly enabled per-user WakeToRun task. It
reuses VICE's isolated browser, fail-closed workflow, permission-gated
WASAPI/ASR companion, transcript-grounded notes and PDF exporter.
"""
from __future__ import annotations

import logging
import time
from importlib.util import find_spec
from datetime import datetime, timezone

from .browser_automation import BrowserAutomation, BrowserAutomationError
from .gfg_browser import GFGBrowserCompanion
from .gfg_companion import GFGClassWorkflow, TERMINAL
from .gfg_lecture import GFGLectureAudioSession
from .gfg_orchestrator import prepare_scheduled_class, _scheduled_datetime
from .gfg_scheduler import get_gfg_schedule, set_gfg_schedule_state
from .windows_notifications import show_windows_toast

logger = logging.getLogger(__name__)


def _notify(callback, title, message):
    try:
        return callback(title, message) is not False
    except Exception:
        logger.warning("GFG notification delivery failed.")
        return False


def _asr_engine_ready(config):
    from .asr import get_asr_status

    status = get_asr_status()
    engine = str(config.get("gfg_asr_engine", "auto") or "auto").casefold().replace("_", "-")
    if engine == "auto":
        return bool(status.get("qwen_ready") or status.get("faster_whisper_ready")), status
    if engine == "qwen3-asr":
        return bool(status.get("qwen_ready")), status
    if engine == "faster-whisper":
        return bool(status.get("faster_whisper_ready")), status
    if engine == "parakeet":
        language = str(config.get("gfg_asr_language", "auto") or "auto").casefold()
        return bool(status.get("parakeet_ready") and language not in {"auto", "automatic", ""}), status
    return False, status


def _open_dashboard_with_profile_retry(companion, deadline, sleep, monotonic, notify):
    warned = False
    while True:
        try:
            return companion.open_dashboard()
        except BrowserAutomationError as exc:
            message = str(exc).casefold()
            if "profile is already open in another process" not in message:
                raise
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise
            if not warned:
                _notify(
                    notify, "VICE GFG browser profile is busy",
                    "Close the VICE-managed browser with /gfg close. The scheduled helper is waiting briefly before giving up.",
                )
                warned = True
            sleep(min(10.0, remaining))


def _needs_user_action(schedule_id, workflow, message, notify, workflow_run_id=None):
    safe_message = str(message or "GFG automation needs your attention.")[:400]
    if workflow is not None and workflow.state not in TERMINAL and workflow.state != "NEEDS_USER_ACTION":
        workflow.require_user_action(safe_message)
    run_id = workflow.run_id if workflow is not None else workflow_run_id
    try:
        set_gfg_schedule_state(
            schedule_id, "needs_user_action", workflow_run_id=run_id
        )
    except Exception:
        logger.exception("Could not persist GFG needs-user-action state.")
    _notify(notify, "VICE GFG class needs attention", safe_message)
    return {
        "state": "NEEDS_USER_ACTION",
        "schedule_id": int(schedule_id),
        "workflow_run_id": run_id,
        "message": safe_message,
        "automatic_join": bool(workflow and workflow.join_verified),
    }


def _class_ended(evidence):
    return isinstance(evidence, dict) and any(
        evidence.get(key) is True
        for key in ("class_ended_message", "session_ended", "player_completed", "page_completed")
    )


def _joined_evidence(evidence):
    return isinstance(evidence, dict) and evidence.get("room_visible") is True and any(
        evidence.get(key) is True
        for key in ("session_indicator", "join_control_gone", "player_active")
    )


def _recover_browser(companion, workflow, class_title, class_url):
    """Reopen only the previously verified GFG room, with three bounded attempts."""
    while workflow.state not in TERMINAL and workflow.state != "NEEDS_USER_ACTION":
        attempt = workflow.start_recovery("The verified GFG classroom was no longer visible.")
        if attempt is None:
            return False
        try:
            companion.reopen_class_url(class_url)
            evidence = companion.inspect_session(class_title)
            if _joined_evidence(evidence):
                workflow.recovery_succeeded(
                    "The same verified GFG class room was reopened and attendance evidence remained visible."
                )
                return True
            workflow.recovery_failed("The reopened page did not prove that the same class room remained active.")
        except Exception as exc:
            workflow.recovery_failed(f"Browser recovery failed ({type(exc).__name__}).")
        if workflow.state == "NEEDS_USER_ACTION":
            return False
    return False


def run_scheduled_class(
    schedule_id,
    *,
    config=None,
    browser_companion=None,
    workflow_resumer=None,
    workflow_factory=None,
    capture_factory=None,
    transcriber=None,
    output_dir=None,
    notify=show_windows_toast,
    sleep=time.sleep,
    monotonic=time.monotonic,
    config_loader=None,
):
    """Join and accompany one saved class, failing closed at every uncertain step.

    Automatic joining requires the explicit gfg_auto_join_enabled setting.
    Audio transcription separately requires both provider permission and the
    user's opt-in. Raw lecture audio is never persisted by this workflow.
    """
    from .config import load_config

    cfg = dict(config) if isinstance(config, dict) else load_config()

    def live_config():
        if callable(config_loader):
            value = config_loader()
            return dict(value) if isinstance(value, dict) else {}
        if isinstance(config, dict):
            # Injected configs are deterministic test/embedding inputs. The
            # production WakeToRun entry point passes no snapshot so changes
            # made by Emergency Stop are observed on every safety checkpoint.
            return dict(config)
        value = load_config()
        return dict(value) if isinstance(value, dict) else {}
    if cfg.get("windows_notifications_enabled", False) is not True:
        notify = lambda *_args: False
    schedule = get_gfg_schedule(schedule_id)
    if not schedule:
        raise ValueError("GFG schedule was not found.")
    if not schedule["enabled"] or schedule["status"] in {"cancelled", "completed", "failed"}:
        raise ValueError("This GFG schedule is disabled or terminal.")
    if schedule["status"] == "scheduled":
        scheduled_utc = datetime.fromisoformat(
            str(schedule["scheduled_start_utc"]).replace("Z", "+00:00")
        )
        if scheduled_utc.tzinfo is None or scheduled_utc > datetime.now(timezone.utc):
            return {
                "state": "NOT_DUE", "schedule_id": int(schedule_id),
                "automatic_join": False, "message": "The saved class start time has not arrived.",
            }
    if not cfg.get("gfg_auto_join_enabled", False):
        _notify(
            notify, "VICE GFG class reminder",
            f"{schedule['course_name']} — {schedule['class_title']} is due. Automatic joining is disabled.",
        )
        return {
            "state": "AUTO_JOIN_DISABLED", "schedule_id": int(schedule_id),
            "automatic_join": False,
            "message": "Enable GFG automatic joining explicitly before scheduled attendance.",
        }

    if cfg.get("windows_notifications_enabled", False) is not True:
        return _needs_user_action(
            schedule_id, None,
            "Windows notifications are disabled. Re-enable them before scheduled GFG attendance so VICE can report completion or failures.",
            notify, workflow_run_id=schedule.get("workflow_run_id"),
        )

    if find_spec("reportlab") is None:
        return _needs_user_action(
            schedule_id, None,
            "PDF export is unavailable. Run setup_gfg.bat to install the GFG note-export dependencies.",
            notify, workflow_run_id=schedule.get("workflow_run_id"),
        )
    if notify is show_windows_toast and find_spec("winotify") is None:
        return _needs_user_action(
            schedule_id, None,
            "Windows toast support is missing. Run setup_gfg.bat before unattended GFG attendance.",
            notify, workflow_run_id=schedule.get("workflow_run_id"),
        )
    if (
        cfg.get("gfg_class_audio_permitted", False) is True
        and cfg.get("gfg_class_audio_opted_in", False) is True
        and (find_spec("soundcard") is None or find_spec("numpy") is None)
    ):
        return _needs_user_action(
            schedule_id, None,
            "Loopback dependencies are missing. Run setup_gfg.bat before enabling GFG lecture audio.",
            notify, workflow_run_id=schedule.get("workflow_run_id"),
        )

    if (
        cfg.get("gfg_class_audio_permitted", False) is True
        and cfg.get("gfg_class_audio_opted_in", False) is True
    ):
        asr_ready, _asr_status = _asr_engine_ready(cfg)
        if not asr_ready:
            return _needs_user_action(
                schedule_id, None,
                "The selected local ASR engine is not ready. Install/download the selected Qwen3-ASR, Faster-Whisper or configured Parakeet model before enabling GFG lecture audio.",
                notify, workflow_run_id=schedule.get("workflow_run_id"),
            )

    owned_browser = browser_companion is None
    companion = browser_companion
    workflow = None
    lecture = None
    result = None
    try:
        if companion is None:
            companion = GFGBrowserCompanion(BrowserAutomation())

        resume = workflow_resumer or GFGClassWorkflow.resume
        if schedule.get("workflow_run_id"):
            try:
                workflow = resume(schedule["workflow_run_id"])
            except Exception as exc:
                return _needs_user_action(
                    schedule_id, None,
                    "The existing GFG workflow could not be restored. VICE will not create a new Join attempt. "
                    f"Recovery error: {type(exc).__name__}.",
                    notify, workflow_run_id=schedule["workflow_run_id"],
                )
            if workflow is None:
                return _needs_user_action(
                    schedule_id, None,
                    "The existing GFG workflow record is missing. VICE will not create a new Join attempt.",
                    notify, workflow_run_id=schedule["workflow_run_id"],
                )
        if workflow is not None and workflow.join_attempted and not workflow.join_verified:
            return _needs_user_action(
                schedule_id, workflow,
                "A Join attempt was already made, but the joined state was not independently verified. "
                "VICE will not click Join again; inspect the class manually.",
                notify,
            )
        if workflow is not None and workflow.state == "NEEDS_USER_ACTION" and workflow.join_verified:
            return _needs_user_action(
                schedule_id, workflow,
                "The class was already joined, but its workflow needs manual recovery. VICE will not rejoin it.",
                notify,
            )

        if workflow is not None and workflow.state in {
            "CLASS_ENDED", "PROCESSING_NOTES", "PDF_GENERATED", "CLEANUP"
        }:
            return _needs_user_action(
                schedule_id, workflow,
                "The class had already ended before the worker restarted. VICE will not rejoin it; "
                "check the GFG output folder for an existing notes/PDF file.",
                notify,
            )

        # A scheduled task is a new process: only VICE's explicitly enabled
        # persistent profile can carry the user's manually authenticated session.
        login_wait = max(0, min(int(cfg.get("gfg_login_wait_seconds", 300)), 900))
        deadline = monotonic() + login_wait
        dashboard = _open_dashboard_with_profile_retry(
            companion, deadline, sleep, monotonic, notify
        )
        if dashboard.get("persistent") is not True:
            return _needs_user_action(
                schedule_id, workflow,
                "Enable the VICE-only persistent GFG session with /gfg session on, sign in manually, then retry.",
                notify,
            )

        active_states = {
            "JOIN_VERIFIED", "AUDIO_CAPTURE_ACTIVE", "MONITORING", "RECOVERING",
        }
        prejoin_states = {"CLASS_FOUND", "CLASS_OPENING", "PRIVACY_CHECK"}
        if workflow is None or workflow.state not in active_states | prejoin_states:
            while True:
                prepared = prepare_scheduled_class(
                    schedule_id, companion,
                    workflow_factory=workflow_factory,
                    workflow_resumer=workflow_resumer,
                )
                if prepared.get("state") == "CLASS_FOUND":
                    workflow_id = prepared.get("workflow_run_id")
                    if not workflow_id:
                        raise RuntimeError("Verified class discovery did not return a workflow run ID.")
                    try:
                        workflow = resume(workflow_id)
                    except Exception as exc:
                        return _needs_user_action(
                            schedule_id, None,
                            "The prepared GFG workflow could not be restored. VICE will not attempt Join. "
                            f"Recovery error: {type(exc).__name__}.",
                            notify, workflow_run_id=workflow_id,
                        )
                    if workflow is None:
                        return _needs_user_action(
                            schedule_id, None,
                            "The prepared GFG workflow record is missing; VICE will not attempt Join.",
                            notify, workflow_run_id=workflow_id,
                        )
                    break
                message = str(prepared.get("message") or "")
                if (
                    prepared.get("state") == "NEEDS_USER_ACTION"
                    and "sign in" in message.casefold()
                    and monotonic() < deadline
                ):
                    sleep(10)
                    continue
                workflow_id = prepared.get("workflow_run_id")
                if workflow_id:
                    try:
                        workflow = resume(workflow_id)
                    except Exception as exc:
                        return _needs_user_action(
                            schedule_id, None,
                            "The prepared GFG workflow could not be restored. VICE will not create another Join attempt. "
                            f"Recovery error: {type(exc).__name__}.",
                            notify, workflow_run_id=workflow_id,
                        )
                    if workflow is None:
                        return _needs_user_action(
                            schedule_id, None,
                            "The prepared GFG workflow record is missing; VICE will not create another Join attempt.",
                            notify, workflow_run_id=workflow_id,
                        )
                return _needs_user_action(schedule_id, workflow, message, notify)

        if workflow.state in prejoin_states:
            if workflow.class_url:
                page = companion.reopen_class_url(workflow.class_url)
                if page.get("state") in {"AUTHENTICATION_REQUIRED", "NEEDS_USER_ACTION", "BROWSER_CLOSED"}:
                    return _needs_user_action(
                        schedule_id, workflow, page.get("message") or "The saved GFG class page needs attention.", notify
                    )
            else:
                courses = companion.open_my_courses()
                if courses.get("state") in {"AUTHENTICATION_REQUIRED", "NEEDS_USER_ACTION", "BROWSER_CLOSED"}:
                    return _needs_user_action(
                        schedule_id, workflow, courses.get("message") or "My Courses needs attention.", notify
                    )
                course = companion.open_course(schedule["course_name"])
                if course.get("state") in {"AUTHENTICATION_REQUIRED", "NEEDS_USER_ACTION", "BROWSER_CLOSED"}:
                    return _needs_user_action(
                        schedule_id, workflow, course.get("message") or "The exact course could not be reopened.", notify
                    )
            class_result = companion.inspect_scheduled_class(
                schedule["class_title"], _scheduled_datetime(schedule)
            )
            if class_result.get("state") != "CLASS_DETAILS_MATCHED":
                return _needs_user_action(
                    schedule_id, workflow,
                    class_result.get("message") or "The class title, date and time could not be reverified.",
                    notify,
                )
            workflow.record_class_url(companion.current_class_url())
            if workflow.state == "CLASS_FOUND":
                workflow.transition("CLASS_OPENING", "Opening the exact class whose title, date and time were verified.")
                workflow.transition("PRIVACY_CHECK", "Checking enforced camera, microphone and screen-capture blocks before Join.")
            elif workflow.state == "CLASS_OPENING":
                workflow.transition("PRIVACY_CHECK", "Rechecking privacy before the one permitted Join attempt.")

            privacy = companion.verify_privacy()
            if not workflow.verify_privacy(
                camera_enabled=privacy.get("camera_enabled"),
                microphone_muted=privacy.get("microphone_muted"),
                media_access_blocked=privacy.get("media_access_blocked"),
                screen_capture_blocked=privacy.get("screen_capture_blocked"),
            ):
                return _needs_user_action(
                    schedule_id, workflow, "Camera, microphone, media-access or screen-capture protection could not be verified; attendance automation stopped.",
                    notify,
                )

            if not live_config().get("gfg_auto_join_enabled", False):
                return _needs_user_action(
                    schedule_id, workflow,
                    "Automatic GFG attendance was disabled by VICE Emergency Stop before Join. No Join action was attempted.",
                    notify,
                )
            workflow.transition("JOINING", "Using the dedicated one-use GFG Join operation after privacy verification.")
            joined = companion.join_scheduled_class(schedule["class_title"])
            if not isinstance(joined, dict) or joined.get("clicked") is not True:
                return _needs_user_action(
                    schedule_id, workflow, "VICE could not verify that the exact Join control was activated.", notify
                )

            privacy_after_join = companion.verify_privacy()
            if not workflow.verify_privacy(
                camera_enabled=privacy_after_join.get("camera_enabled"),
                microphone_muted=privacy_after_join.get("microphone_muted"),
                media_access_blocked=privacy_after_join.get("media_access_blocked"),
                screen_capture_blocked=privacy_after_join.get("screen_capture_blocked"),
            ):
                return _needs_user_action(
                    schedule_id, workflow,
                    "Media or screen privacy protection changed after Join; attendance automation stopped.",
                    notify,
                )

            evidence = companion.inspect_session(schedule["class_title"])
            if not workflow.verify_joined(evidence):
                return _needs_user_action(
                    schedule_id, workflow,
                    "The classroom and an independent joined-state signal were not both verified.",
                    notify,
                )
            workflow.record_class_url(companion.current_class_url())

        elif workflow.state in active_states and workflow.join_verified:
            if not workflow.class_url:
                return _needs_user_action(
                    schedule_id, workflow,
                    "The previous session has no sanitized recovery page. Open the same GFG class manually.",
                    notify,
                )
            page = companion.reopen_class_url(workflow.class_url)
            if page.get("state") in {"AUTHENTICATION_REQUIRED", "NEEDS_USER_ACTION", "BROWSER_CLOSED"}:
                return _needs_user_action(
                    schedule_id, workflow, page.get("message") or "The saved GFG classroom needs attention.", notify
                )
            privacy = companion.verify_privacy()
            if (
                not workflow.privacy_verified
                or privacy.get("camera_enabled") is not False
                or privacy.get("microphone_muted") is not True
                or privacy.get("media_access_blocked") is not True
                or privacy.get("screen_capture_blocked") is not True
            ):
                return _needs_user_action(
                    schedule_id, workflow, "Privacy safeguards could not be reverified after restart.", notify
                )
            evidence = companion.inspect_session(schedule["class_title"])
            if not _joined_evidence(evidence):
                if not _recover_browser(companion, workflow, schedule["class_title"], workflow.class_url):
                    return _needs_user_action(
                        schedule_id, workflow,
                        "VICE could not recover the previously verified GFG classroom after restart.",
                        notify,
                    )
            elif workflow.state == "RECOVERING":
                workflow.recovery_succeeded(
                    "The previously verified GFG room is visible again after worker restart."
                )
            workflow.record_class_url(companion.current_class_url())
        else:
            return _needs_user_action(
                schedule_id, workflow,
                f"Saved class workflow stopped in {workflow.state}; VICE will not repeat a possibly completed Join action.",
                notify,
            )

        class_url = workflow.class_url
        def current_audio_consent():
            current = live_config()
            return (
                current.get("gfg_class_audio_permitted", False) is True
                and current.get("gfg_class_audio_opted_in", False) is True
            )

        lecture = GFGLectureAudioSession(
            workflow,
            class_audio_permitted=cfg.get("gfg_class_audio_permitted", False) is True,
            user_opted_in=cfg.get("gfg_class_audio_opted_in", False) is True,
            speaker_id=cfg.get("gfg_loopback_speaker_id"),
            asr_engine=str(cfg.get("gfg_asr_engine", "auto")),
            language=cfg.get("gfg_asr_language"),
            capture_factory=capture_factory,
            transcriber=transcriber,
            consent_check=current_audio_consent,
        )
        lecture.start()
        audio_failure_notified = False
        if lecture.capture_error:
            _notify(
                notify,
                "VICE GFG audio warning",
                "VICE joined the class, but loopback audio capture failed. "
                "Attendance monitoring will continue without further lecture audio.",
            )
            audio_failure_notified = True
        if workflow.state in {"JOIN_VERIFIED", "AUDIO_CAPTURE_ACTIVE"}:
            workflow.begin_monitoring()

        interval = max(30, min(int(cfg.get("gfg_monitor_interval_seconds", 30)), 60))
        max_minutes = max(15, min(int(cfg.get("gfg_max_session_minutes", 240)), 300))
        session_started = monotonic()
        next_inspection = session_started
        end_evidence = None
        missing_room_checks = 0

        while monotonic() - session_started < max_minutes * 60:
            if not live_config().get("gfg_auto_join_enabled", False):
                if lecture.capture is not None:
                    lecture.stop_capture()
                    lecture.capture = None
                return _needs_user_action(
                    schedule_id, workflow,
                    "Automatic GFG attendance was disabled by VICE Emergency Stop. Lecture capture and attendance monitoring were stopped; inspect the session before retrying.",
                    notify,
                )
            if lecture.capture is not None:
                lecture.process_next(timeout=1.0)
                if lecture.capture_error and not audio_failure_notified:
                    _notify(
                        notify,
                        "VICE GFG audio warning",
                        "Loopback audio stopped after three recovery attempts. "
                        "Attendance monitoring will continue; the transcript may be incomplete.",
                    )
                    audio_failure_notified = True
            else:
                wait_until_inspection = max(0.0, next_inspection - monotonic())
                if wait_until_inspection:
                    sleep(min(float(interval), wait_until_inspection))

            if workflow.state == "NEEDS_USER_ACTION":
                return _needs_user_action(
                    schedule_id, workflow,
                    "The lecture companion exhausted its recovery budget or needs a device check.",
                    notify,
                )

            now = monotonic()
            if now < next_inspection:
                continue
            next_inspection = now + interval
            try:
                evidence = companion.inspect_session(schedule["class_title"])
            except Exception:
                evidence = None
                missing_room_checks += 1
            else:
                if _class_ended(evidence):
                    end_evidence = evidence
                    break
                if _joined_evidence(evidence):
                    missing_room_checks = 0
                else:
                    missing_room_checks += 1

            # One missing DOM snapshot or transient browser exception is not
            # enough to reload a live class. Recover after two consecutive misses.
            if missing_room_checks >= 2:
                if not _recover_browser(companion, workflow, schedule["class_title"], class_url):
                    return _needs_user_action(
                        schedule_id, workflow,
                        "VICE could not recover the same verified GFG classroom after three attempts.",
                        notify,
                    )
                missing_room_checks = 0

        if end_evidence is None:
            return _needs_user_action(
                schedule_id, workflow,
                "The maximum monitoring duration was reached without an explicit class-ended signal. "
                "VICE did not assume the class had finished.",
                notify,
            )

        result = lecture.finalize(end_evidence, output_dir=output_dir)
        if result is None:
            return _needs_user_action(
                schedule_id, workflow, "The platform did not provide reliable class-end evidence.", notify
            )

        workflow.begin_cleanup()
        if lecture.capture is not None:
            lecture.stop_capture()
            lecture.capture = None
        if owned_browser:
            companion.browser.shutdown()
            owned_browser = False
        workflow.mark_cleanup_completed(
            "Loopback capture stopped, buffered chunks processed, and the VICE browser session closed."
        )
        workflow.complete("Class ended, transcript notes and PDF were generated, and cleanup was verified.")
        set_gfg_schedule_state(
            schedule_id, "completed", workflow_run_id=workflow.run_id
        )
        pdf_path = str(result["pdf_path"])
        audio_used = bool(lecture.capture_started)
        if lecture.capture_error and audio_used and lecture.segments:
            completion_message = (
                f"Partial timestamped lecture notes are ready; loopback capture stopped after a device error. "
                f"Review the PDF for the transcript boundary: {result['pdf_path'].name}"
            )
        elif lecture.capture_error:
            completion_message = (
                f"Attendance completed, but loopback audio capture failed; no lecture transcript was captured. "
                f"Session report: {result['pdf_path'].name}"
            )
        elif audio_used and lecture.segments:
            completion_message = (
                f"Timestamped lecture notes are ready: {result['pdf_path'].name}"
            )
        elif audio_used:
            completion_message = (
                f"Attendance completed. Loopback ran, but no speech was transcribed. "
                f"Review the session report: {result['pdf_path'].name}"
            )
        else:
            completion_message = (
                f"Attendance completed. Audio capture was not enabled, so this PDF is a "
                f"session report without lecture transcript notes: {result['pdf_path'].name}"
            )
        notification_delivered = _notify(
            notify, "VICE GFG class completed", completion_message,
        )
        return {
            "state": "COMPLETED",
            "schedule_id": int(schedule_id),
            "workflow_run_id": workflow.run_id,
            "markdown_path": str(result["markdown_path"]),
            "pdf_path": pdf_path,
            "audio_capture_used": audio_used,
            "audio_capture_error": lecture.capture_error or None,
            "transcript_segments": len(lecture.segments),
            "notification_delivered": notification_delivered,
            "automatic_join": True,
        }
    except Exception as exc:
        logger.exception("GFG scheduled class workflow stopped safely.")
        return _needs_user_action(
            schedule_id, workflow,
            f"Scheduled GFG workflow stopped safely ({type(exc).__name__}). Inspect VICE and retry.",
            notify,
        )
    finally:
        if lecture is not None and lecture.capture is not None:
            try:
                lecture.stop_capture()
            except Exception:
                logger.warning("GFG loopback cleanup reported an error.")
        if owned_browser and companion is not None:
            try:
                companion.browser.shutdown()
            except Exception:
                logger.warning("GFG browser cleanup reported an error.")
