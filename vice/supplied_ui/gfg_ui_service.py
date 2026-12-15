"""Thread-affine GFG UI service for the supplied replacement window.

All Playwright/browser operations run on one dedicated worker thread because
VICE's BrowserAutomation enforces single-thread ownership. The scheduled
attendance path remains vice.gfg_wake_task -> vice.gfg_runner.
"""
from __future__ import annotations

import queue
import threading
from importlib.util import find_spec

from PySide6.QtCore import QThread, Signal

from vice.config import load_config, save_config_updates
from vice.browser_automation import BrowserAutomation
from vice.gfg_browser import GFGBrowserCompanion
from vice.gfg_orchestrator import prepare_scheduled_class
from vice.gfg_scheduler import schedule_gfg_class, list_gfg_schedules, cancel_gfg_schedule
from vice.gfg_wake_tasks import (
    enable_all_gfg_wake_tasks, disable_all_gfg_wake_tasks,
    register_gfg_wake_task, remove_gfg_wake_task,
)
from vice.gfg_audio import list_loopback_speakers
from vice.asr import get_asr_status
from vice.notification_settings import set_notifications_enabled
from vice.cancellation import EmergencyStopCoordinator


class GFGService:
    def __init__(self, coordinator=None):
        self.coordinator = coordinator or EmergencyStopCoordinator()
        self.browser = None
        self.companion = None
        self.session_verified = False

    def emergency_stop(self):
        """Cancel the active browser operation and invalidate the verified session."""
        self.coordinator.stop()
        self.session_verified = False
        if self.browser is not None:
            self.browser.cancel()
        return {"message": "GFG actions paused. Re-verify the sign-in session before preparing another class."}

    def resume(self):
        self.coordinator.resume()
        if self.browser is not None:
            self.browser.resume()
            self.browser.set_cancellation_event(self.coordinator.snapshot().event)
        # A stopped session is deliberately not trusted after resume.
        self.session_verified = False
        return {"message": "GFG worker resumed. Sign-in verification is required again."}

    def list_schedules(self):
        return list_gfg_schedules(1000)

    def schedule(self, course, title, start_at):
        schedule_id = schedule_gfg_class(course, title, start_at)
        cfg = load_config()
        if cfg.get("gfg_wake_to_run_enabled", False):
            item = next((x for x in list_gfg_schedules(1000) if int(x["id"]) == int(schedule_id)), None)
            if item is None:
                raise RuntimeError("Saved class could not be reloaded for WakeToRun registration.")
            try:
                register_gfg_wake_task(schedule_id, item["scheduled_start_utc"])
            except Exception:
                # Never leave a silently unscheduled class when WakeToRun was
                # requested but Windows Task Scheduler rejected registration.
                cancel_gfg_schedule(schedule_id)
                raise
        return {"schedule_id": schedule_id, "message": "GFG class schedule saved in VICE SQLite."}

    def cancel(self, schedule_id):
        if not cancel_gfg_schedule(int(schedule_id)):
            raise ValueError("This GFG schedule is no longer cancellable.")
        try:
            remove_gfg_wake_task(int(schedule_id))
        except Exception:
            # Keep the cancellation result; UI reports a stale task separately.
            pass
        return {"message": f"GFG schedule #{schedule_id} cancelled."}

    def prepare_signin(self):
        if self.browser is not None:
            raise RuntimeError("A VICE GFG browser session is already open.")
        # A newly opened sign-in attempt must never inherit an earlier in-memory
        # verification result from a different browser session.
        self.session_verified = False
        self.browser = BrowserAutomation(cancellation_event=self.coordinator.snapshot().event)
        self.companion = GFGBrowserCompanion(self.browser)
        self.companion.enable_persistent_session(confirmed=True)
        page = self.companion.open_dashboard()
        browser_engine = self.browser.status().get("browser_engine") or "unknown"
        engine_label = {
            "chrome": "Google Chrome (VICE profile)",
            "chromium-fallback": "Playwright Chromium fallback (VICE profile)",
            "chromium": "Playwright Chromium (VICE profile)",
        }.get(browser_engine, browser_engine)
        if page.get("state") != "DASHBOARD_OR_COURSES":
            # The current public homepage often renders without a login link.
            # Explicitly open GFG's first-party auth page rather than leaving
            # the user on an apparently idle homepage.
            login = self.companion.enable_manual_login()
            return {
                "state": "AUTHENTICATION_REQUIRED",
                "browser_engine": browser_engine,
                "message": f"{login.get('message', 'Sign in manually in the VICE browser.')} Browser: {engine_label}.",
            }
        return {
            "state": page.get("state", "PAGE_INSPECTED"),
            "browser_engine": browser_engine,
            "message": f"{page.get('message', 'GFG dashboard opened in the VICE-only profile.')} Browser: {engine_label}.",
        }

    def verify_signin(self):
        if self.companion is None:
            self.browser = BrowserAutomation(cancellation_event=self.coordinator.snapshot().event)
            self.companion = GFGBrowserCompanion(self.browser)
            if not self.browser._persistent:
                try:
                    self.browser.shutdown()
                finally:
                    self.browser = None
                    self.companion = None
                    self.session_verified = False
                raise RuntimeError("Enable the VICE-only persistent GFG profile and sign in manually first.")
            self.companion.open_dashboard()
        result = self.companion.inspect()
        if result.get("state") == "DASHBOARD_OR_COURSES":
            self.session_verified = True
            return {"state": "VERIFIED", "message": "GFG sign-in verified. Close the browser to release the profile before enabling unattended attendance."}
        self.session_verified = False
        return {"state": result.get("state", "NEEDS_USER_ACTION"), "message": result.get("message", "GFG sign-in could not be verified.")}

    def prepare_class(self, schedule_id):
        if self.companion is None or not self.browser or not self.browser._persistent:
            raise RuntimeError("Prepare the VICE-only GFG sign-in session first.")
        if not self.session_verified:
            raise RuntimeError("Verify the manually signed-in GFG session before preparing a class.")
        result = prepare_scheduled_class(int(schedule_id), self.companion)
        return result

    def close_browser(self):
        if self.browser is None:
            return {"message": "No VICE-managed GFG browser is open."}
        try:
            self.browser.shutdown()
        except Exception:
            self.session_verified = False
            raise
        finally:
            self.browser = None
            self.companion = None
        # A successful verification is retained only until the next sign-in
        # attempt; auto-join performs a fresh live profile check before opt-in.
        return {"message": "VICE GFG browser closed. The VICE-only persistent sign-in profile remains saved and released."}

    def set_wake_enabled(self, enabled):
        if enabled:
            created = enable_all_gfg_wake_tasks(list_gfg_schedules(1000))
            save_config_updates({"gfg_class_scheduler_enabled": True, "gfg_wake_to_run_enabled": True})
            return {"message": f"Windows WakeToRun enabled; {len(created)} new task(s) registered."}
        disable_all_gfg_wake_tasks(list_gfg_schedules(1000))
        save_config_updates({
            "gfg_wake_to_run_enabled": False,
            "gfg_auto_join_enabled": False,
            "gfg_class_audio_permitted": False,
            "gfg_class_audio_opted_in": False,
        })
        return {"message": "VICE GFG WakeToRun tasks removed. Automatic attendance was disabled too."}

    def set_auto_join_enabled(self, enabled):
        if not enabled:
            save_config_updates({
                "gfg_auto_join_enabled": False,
                "gfg_class_audio_permitted": False,
                "gfg_class_audio_opted_in": False,
            })
            return {"message": "Automatic attendance and lecture audio notes disabled. Scheduled tasks will show reminders only."}
        cfg = load_config()
        if not cfg.get("gfg_wake_to_run_enabled", False):
            raise RuntimeError("Enable Windows WakeToRun first.")
        if self.browser is not None:
            raise RuntimeError("Close the GFG browser and release its profile before enabling unattended attendance.")
        if not self.session_verified:
            raise RuntimeError("Prepare the VICE-only sign-in profile, verify the signed-in GFG dashboard, and close the browser first.")
        # session_verified is deliberately memory-only and is not sufficient on
        # its own: re-open the isolated persistent profile and re-check the live
        # dashboard immediately before enabling unattended attendance.
        probe = BrowserAutomation(cancellation_event=self.coordinator.snapshot().event)
        try:
            if not probe._persistent:
                raise RuntimeError("The VICE-only persistent GFG profile is not enabled.")
            live_session = GFGBrowserCompanion(probe).open_dashboard()
            if live_session.get("state") != "DASHBOARD_OR_COURSES":
                raise RuntimeError("The saved GFG sign-in is no longer valid; sign in manually and verify again.")
        except Exception as exc:
            self.session_verified = False
            raise RuntimeError(
                "The saved VICE-only GFG session could not be re-verified. "
                "Sign in manually and verify again; automatic attendance remains disabled."
            ) from exc
        finally:
            probe.shutdown()
        missing = [name for name in ("winotify", "reportlab") if find_spec(name) is None]
        if missing:
            raise RuntimeError("Run setup_gfg.bat to install: " + ", ".join(missing))
        if not cfg.get("windows_notifications_enabled", False):
            set_notifications_enabled(True)
        save_config_updates({"gfg_auto_join_enabled": True})
        return {"message": "Automatic attendance enabled. Camera/microphone remain blocked; lecture audio remains separately disabled."}

    def set_audio_enabled(self, enabled, *, engine="auto", language="auto", speaker_id=None):
        if not enabled:
            save_config_updates({"gfg_class_audio_permitted": False, "gfg_class_audio_opted_in": False})
            return {"message": "Lecture audio notes disabled. No new loopback audio will be captured."}
        cfg = load_config()
        if not cfg.get("gfg_auto_join_enabled", False) or not cfg.get("gfg_wake_to_run_enabled", False):
            raise RuntimeError("Enable WakeToRun and automatic attendance before opting into lecture audio notes.")
        missing = [name for name in ("soundcard", "numpy", "reportlab", "uharfbuzz") if find_spec(name) is None]
        if missing:
            raise RuntimeError("Run setup_gfg.bat to install: " + ", ".join(missing))
        normalized = str(engine or "auto").casefold().replace("_", "-")
        test_config = dict(load_config())
        test_config["gfg_asr_engine"] = normalized
        test_config["gfg_asr_language"] = str(language or "auto")
        from vice.gfg_runner import _asr_engine_ready
        ready, _status = _asr_engine_ready(test_config)
        if not ready:
            raise RuntimeError("The selected local ASR model is not ready. Download/setup the model before enabling audio notes.")
        save_config_updates({
            "gfg_class_audio_permitted": True,
            "gfg_class_audio_opted_in": True,
            "gfg_asr_engine": normalized,
            "gfg_asr_language": str(language or "auto"),
            "gfg_loopback_speaker_id": speaker_id or None,
        })
        return {"message": "Loopback audio notes enabled after explicit provider-permission confirmation."}

    def speakers(self):
        return list_loopback_speakers()

    def shutdown(self):
        self.session_verified = False
        if self.browser is not None:
            try:
                self.browser.shutdown()
            finally:
                self.browser = None
                self.companion = None


class GFGTaskWorker(QThread):
    completed = Signal(str, object)
    failed = Signal(str, str)

    def __init__(self, parent=None, *, coordinator=None):
        super().__init__(parent)
        self._coordinator = coordinator or EmergencyStopCoordinator()
        self._queue = queue.Queue()
        self._service = None
        self._stopping = threading.Event()
        self._emergency_stop_requested = threading.Event()

    def submit(self, request_id, operation, **kwargs):
        if self._stopping.is_set():
            raise RuntimeError("GFG worker is stopping.")
        if self._emergency_stop_requested.is_set():
            raise PermissionError("GFG actions are paused by VICE Emergency Stop.")
        if str(operation) not in {"emergency_stop", "resume"}:
            self._coordinator.require_running()
        self._queue.put((str(request_id), str(operation), kwargs, self._coordinator.generation))

    def emergency_stop(self):
        self._coordinator.stop()
        self._emergency_stop_requested.set()
        service = self._service
        # BrowserAutomation.cancel() is explicitly thread-safe and is the
        # supported way to interrupt an active Playwright operation.
        if service is not None and service.browser is not None:
            service.browser.cancel()
        self._queue.put(("gfg-emergency-stop", "emergency_stop", {}, self._coordinator.generation))

    def resume_actions(self):
        self._queue.put(("gfg-resume", "resume", {}, self._coordinator.generation))

    def run(self):
        self._service = GFGService(self._coordinator)
        try:
            while not self._stopping.is_set():
                try:
                    item = self._queue.get(timeout=0.1)
                except queue.Empty:
                    continue
                if item is None:
                    break
                request_id, operation, kwargs, queued_generation = item
                try:
                    if operation == "emergency_stop":
                        result = self._service.emergency_stop()
                        self.completed.emit(request_id, result)
                        continue
                    if operation == "resume":
                        result = self._service.resume()
                        self._emergency_stop_requested.clear()
                        self.completed.emit(request_id, result)
                        continue
                    if queued_generation != self._coordinator.generation:
                        raise PermissionError("GFG request was invalidated by VICE Emergency Stop.")
                    self._coordinator.require_running()
                    if self._emergency_stop_requested.is_set():
                        raise PermissionError("GFG action cancelled or blocked by VICE Emergency Stop.")
                    method = getattr(self._service, operation, None)
                    if method is None or operation.startswith("_"):
                        raise ValueError("Unsupported GFG operation.")
                    operation_snapshot = self._coordinator.snapshot()
                    result = method(**kwargs)
                    if self._coordinator.is_cancelled(operation_snapshot) or self._emergency_stop_requested.is_set():
                        raise PermissionError("GFG result suppressed by VICE Emergency Stop.")
                    self.completed.emit(request_id, result)
                except Exception as exc:
                    self.failed.emit(request_id, f"{type(exc).__name__}: {exc}")
        finally:
            if self._service is not None:
                try:
                    self._service.shutdown()
                except Exception:
                    pass
                self._service = None

    def stop(self):
        """Stop queue intake and cancel an in-flight browser operation safely."""
        self._stopping.set()
        service = self._service
        browser = getattr(service, "browser", None) if service is not None else None
        if browser is not None:
            try:
                # BrowserAutomation.cancel() is the cross-thread cancellation
                # hook; service.shutdown() still owns final browser cleanup.
                browser.cancel()
            except Exception:
                pass
        self._queue.put(None)
