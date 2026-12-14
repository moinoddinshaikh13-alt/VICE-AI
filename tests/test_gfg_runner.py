import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from vice.browser_automation import BrowserAutomationError
from vice.gfg_companion import GFGClassWorkflow
from vice.gfg_runner import run_scheduled_class, _open_dashboard_with_profile_retry


class FakeLectureSession:
    def __init__(self, workflow, **kwargs):
        self.workflow = workflow
        self.capture = None
        self.capture_started = False
        self.capture_error = ""
        self.segments = []

    def start(self):
        if self.workflow.state == "JOIN_VERIFIED":
            return self.workflow.authorize_audio_capture(
                class_audio_permitted=False, user_opted_in=False
            )
        if self.workflow.audio_capture_authorized and self.workflow.state in {
            "MONITORING", "AUDIO_CAPTURE_ACTIVE"
        }:
            self.workflow.revoke_audio_capture("test opt-in is disabled")
        return False

    def process_next(self, timeout=1.0):
        return None

    def finalize(self, evidence, *, output_dir=None):
        if not self.workflow.confirm_class_ended(evidence):
            return None
        self.workflow.begin_notes_processing()
        self.workflow.mark_notes_generated("test notes")
        self.workflow.mark_pdf_generated("notes.pdf")
        return {
            "markdown_path": Path("notes.md"),
            "pdf_path": Path("notes.pdf"),
        }

    def stop_capture(self):
        return None


class AudioFailureLectureSession(FakeLectureSession):
    def start(self):
        self.capture_error = "speaker endpoint unavailable"
        return False


class FakeCompanion:
    def __init__(self, *, persistent=True, privacy=None, session_evidence=None):
        self.browser = Mock()
        self.persistent = persistent
        self.privacy = privacy or {
            "camera_enabled": False, "microphone_muted": True,
            "media_access_blocked": True, "screen_capture_blocked": True,
        }
        self.session_evidence = list(session_evidence or [])
        self.join_scheduled_class = Mock(return_value={"clicked": True, "label": "Join Class"})
        self.reopen_class_url = Mock(return_value={"state": "PAGE_INSPECTED"})

    def open_dashboard(self):
        return {"state": "PAGE_INSPECTED", "persistent": self.persistent}

    def open_my_courses(self):
        return {"state": "PAGE_INSPECTED"}

    def open_course(self, _course):
        return {"state": "PAGE_INSPECTED"}

    def inspect_scheduled_class(self, _title, _start):
        return {"state": "CLASS_DETAILS_MATCHED"}

    def current_class_url(self):
        return "https://www.geeksforgeeks.org/classroom/123/"

    def verify_privacy(self):
        return dict(self.privacy)

    def inspect_session(self, _title):
        if self.session_evidence:
            evidence = self.session_evidence.pop(0)
            if isinstance(evidence, Exception):
                raise evidence
            return evidence
        return {"room_visible": True, "session_indicator": True}


def _workflow(state):
    workflow = GFGClassWorkflow(
        5, "Python DSA", "Queues - Live Class",
        "2026-12-15T18:00:00+05:30",
        event_writer=lambda *_args: None,
        finish_writer=lambda *_args: None,
    )
    path = [
        "PREPARING", "BROWSER_OPENING", "AUTHENTICATION_CHECK",
        "DASHBOARD_OPEN", "COURSE_FOUND", "CLASS_FOUND",
    ]
    for item in path:
        workflow.transition(item, "test setup")
    if state in {"JOIN_VERIFIED", "AUDIO_CAPTURE_ACTIVE", "MONITORING", "RECOVERING"}:
        workflow.transition("CLASS_OPENING", "test setup")
        workflow.transition("PRIVACY_CHECK", "test setup")
        workflow.verify_privacy(camera_enabled=False, microphone_muted=True, media_access_blocked=True, screen_capture_blocked=True)
        workflow.transition("JOINING", "test setup")
        workflow.verify_privacy(camera_enabled=False, microphone_muted=True, media_access_blocked=True, screen_capture_blocked=True)
        workflow.verify_joined({"room_visible": True, "session_indicator": True})
        workflow.record_class_url("https://www.geeksforgeeks.org/classroom/123/?token=discard")
        if state in {"AUDIO_CAPTURE_ACTIVE", "MONITORING", "RECOVERING"}:
            workflow.authorize_audio_capture(class_audio_permitted=True, user_opted_in=True)
            if state in {"MONITORING", "RECOVERING"}:
                workflow.begin_monitoring()
            if state == "RECOVERING":
                workflow.start_recovery("test recovery")
    return workflow


class GFGScheduledRunnerTests(unittest.TestCase):
    def setUp(self):
        self.schedule = {
            "id": 4, "enabled": True, "status": "due",
            "course_name": "Python DSA", "class_title": "Queues - Live Class",
            "scheduled_start_utc": "2026-12-15T12:30:00+00:00",
            "display_offset": "+0530", "workflow_run_id": None,
        }
        self.config = {
            "gfg_auto_join_enabled": True,
            "windows_notifications_enabled": True,
            "gfg_class_audio_permitted": False,
            "gfg_class_audio_opted_in": False,
            "gfg_login_wait_seconds": 0,
            "gfg_monitor_interval_seconds": 30,
            "gfg_max_session_minutes": 15,
        }




    def test_existing_workflow_restore_failure_never_creates_a_new_join_attempt(self):
        schedule = dict(self.schedule, status="needs_user_action", workflow_run_id=5)
        companion = FakeCompanion()
        companion.open_dashboard = Mock()
        with patch("vice.gfg_runner.get_gfg_schedule", return_value=schedule), \
             patch("vice.gfg_runner.set_gfg_schedule_state") as set_state:
            result = run_scheduled_class(
                4, config=self.config, browser_companion=companion,
                workflow_resumer=Mock(side_effect=RuntimeError("database unavailable")),
                notify=Mock(),
            )
        self.assertEqual(result["state"], "NEEDS_USER_ACTION")
        self.assertEqual(result["workflow_run_id"], 5)
        companion.open_dashboard.assert_not_called()
        companion.join_scheduled_class.assert_not_called()
        set_state.assert_called_with(4, "needs_user_action", workflow_run_id=5)

    def test_unverified_join_attempt_is_never_clicked_twice_after_resume(self):
        workflow = _workflow("CLASS_FOUND")
        workflow.transition("CLASS_OPENING", "test setup")
        workflow.transition("PRIVACY_CHECK", "test setup")
        workflow.verify_privacy(camera_enabled=False, microphone_muted=True, media_access_blocked=True, screen_capture_blocked=True)
        workflow.transition("JOINING", "one permitted Join attempt")
        workflow.require_user_action("join result was uncertain")
        schedule = dict(self.schedule, status="needs_user_action", workflow_run_id=5)
        companion = FakeCompanion()
        companion.open_dashboard = Mock()
        with patch("vice.gfg_runner.get_gfg_schedule", return_value=schedule), \
             patch("vice.gfg_runner.set_gfg_schedule_state"), \
             patch("vice.gfg_runner.prepare_scheduled_class") as prepare:
            result = run_scheduled_class(
                4, config=self.config, browser_companion=companion,
                workflow_resumer=lambda _run_id: workflow, notify=Mock(),
            )
        self.assertEqual(result["state"], "NEEDS_USER_ACTION")
        self.assertFalse(result["automatic_join"])
        companion.open_dashboard.assert_not_called()
        companion.join_scheduled_class.assert_not_called()
        prepare.assert_not_called()



    def test_loopback_start_failure_does_not_end_verified_attendance(self):
        workflow = _workflow("JOIN_VERIFIED")
        schedule = dict(self.schedule, status="class_found", workflow_run_id=5)
        companion = FakeCompanion(session_evidence=[
            {"room_visible": True, "session_indicator": True},
            {"session_ended": True},
        ])
        notify = Mock()
        cfg = dict(
            self.config,
            gfg_class_audio_permitted=True,
            gfg_class_audio_opted_in=True,
        )
        with patch("vice.gfg_runner.get_gfg_schedule", return_value=schedule), \
             patch("vice.gfg_runner.set_gfg_schedule_state"), \
             patch("vice.gfg_runner.GFGLectureAudioSession", AudioFailureLectureSession), \
             patch("vice.gfg_runner.find_spec", return_value=object()), \
             patch("vice.gfg_runner._asr_engine_ready", return_value=(True, "ready")):
            result = run_scheduled_class(
                4, config=cfg, browser_companion=companion,
                workflow_resumer=lambda _run_id: workflow,
                notify=notify, sleep=lambda _seconds: None,
            )
        self.assertEqual(result["state"], "COMPLETED")
        self.assertTrue(result["automatic_join"])
        self.assertFalse(result["audio_capture_used"])
        self.assertEqual(result["audio_capture_error"], "speaker endpoint unavailable")
        self.assertEqual(workflow.state, "COMPLETED")
        self.assertTrue(any(
            "Attendance monitoring will continue" in str(call)
            for call in notify.call_args_list
        ))

    def test_restarted_worker_after_class_end_never_reopens_or_rejoins(self):
        workflow = _workflow("MONITORING")
        self.assertTrue(workflow.confirm_class_ended({"session_ended": True}))
        schedule = dict(self.schedule, status="class_found", workflow_run_id=5)
        companion = FakeCompanion()
        companion.open_dashboard = Mock()
        with patch("vice.gfg_runner.get_gfg_schedule", return_value=schedule), \
             patch("vice.gfg_runner.set_gfg_schedule_state"):
            result = run_scheduled_class(
                4, config=self.config, browser_companion=companion,
                workflow_resumer=lambda _run_id: workflow, notify=Mock(),
            )
        self.assertEqual(result["state"], "NEEDS_USER_ACTION")
        self.assertTrue(result["automatic_join"])
        companion.open_dashboard.assert_not_called()
        companion.join_scheduled_class.assert_not_called()

    def test_runner_waits_for_vice_browser_profile_lock_to_be_released(self):
        companion = FakeCompanion()
        companion.open_dashboard = Mock(side_effect=[
            BrowserAutomationError(
                "The VICE-only GFG browser profile is already open in another process."
            ),
            {"state": "PAGE_INSPECTED", "persistent": True},
        ])
        clock = [0.0]
        notify = Mock()

        def monotonic():
            return clock[0]

        def sleep(seconds):
            clock[0] += seconds

        result = _open_dashboard_with_profile_retry(
            companion, deadline=20.0, sleep=sleep,
            monotonic=monotonic, notify=notify,
        )
        self.assertTrue(result["persistent"])
        self.assertEqual(companion.open_dashboard.call_count, 2)
        notify.assert_called_once()
        self.assertEqual(clock[0], 10.0)


    def _run_monitoring_evidence_sequence(self, evidence_sequence):
        workflow = _workflow("MONITORING")
        schedule = dict(self.schedule, status="class_found", workflow_run_id=5)
        companion = FakeCompanion(session_evidence=evidence_sequence)
        clock = [0.0]

        def monotonic():
            return clock[0]

        def sleep(seconds):
            clock[0] += float(seconds)

        with patch("vice.gfg_runner.get_gfg_schedule", return_value=schedule), \
             patch("vice.gfg_runner.set_gfg_schedule_state"), \
             patch("vice.gfg_runner.prepare_scheduled_class") as prepare, \
             patch("vice.gfg_runner.GFGLectureAudioSession", FakeLectureSession):
            result = run_scheduled_class(
                4, config=self.config, browser_companion=companion,
                workflow_resumer=lambda _run_id: workflow,
                notify=Mock(), sleep=sleep, monotonic=monotonic,
            )
        prepare.assert_not_called()
        return result, companion, workflow

    def test_one_transient_browser_inspection_failure_does_not_reload_live_class(self):
        joined = {"room_visible": True, "session_indicator": True}
        ended = {"session_ended": True}
        result, companion, workflow = self._run_monitoring_evidence_sequence(
            [joined, RuntimeError("temporary browser inspection failure"), joined, ended]
        )
        self.assertEqual(result["state"], "COMPLETED")
        self.assertTrue(workflow.join_verified)
        self.assertEqual(companion.reopen_class_url.call_count, 1)

    def test_two_consecutive_browser_inspection_failures_trigger_bounded_recovery(self):
        joined = {"room_visible": True, "session_indicator": True}
        ended = {"session_ended": True}
        result, companion, workflow = self._run_monitoring_evidence_sequence(
            [joined, RuntimeError("first inspection failure"),
             RuntimeError("second inspection failure"), joined, ended]
        )
        self.assertEqual(result["state"], "COMPLETED")
        self.assertTrue(workflow.join_verified)
        self.assertEqual(companion.reopen_class_url.call_count, 2)



    def test_audio_opt_in_requires_ready_local_asr_before_opening_class(self):
        companion = FakeCompanion()
        companion.open_dashboard = Mock()
        config = dict(
            self.config,
            gfg_class_audio_permitted=True,
            gfg_class_audio_opted_in=True,
            gfg_asr_engine="auto",
        )
        with patch("vice.gfg_runner.get_gfg_schedule", return_value=self.schedule), \
             patch("vice.gfg_runner.find_spec", return_value=object()), \
             patch("vice.gfg_runner._asr_engine_ready", return_value=(False, {})):
            result = run_scheduled_class(
                4, config=config, browser_companion=companion, notify=Mock()
            )
        self.assertEqual(result["state"], "NEEDS_USER_ACTION")
        companion.open_dashboard.assert_not_called()
        companion.join_scheduled_class.assert_not_called()

    def test_disabled_windows_notifications_are_not_bypassed_by_runner(self):
        companion = FakeCompanion()
        companion.open_dashboard = Mock()
        notify = Mock()
        config = dict(self.config, windows_notifications_enabled=False)
        with patch("vice.gfg_runner.get_gfg_schedule", return_value=self.schedule):
            result = run_scheduled_class(
                4, config=config, browser_companion=companion, notify=notify
            )
        self.assertEqual(result["state"], "NEEDS_USER_ACTION")
        notify.assert_not_called()
        companion.open_dashboard.assert_not_called()

    def test_emergency_stop_config_change_prevents_join_before_click(self):
        schedule = dict(self.schedule, status="class_found", workflow_run_id=5)
        workflow = _workflow("CLASS_FOUND")
        companion = FakeCompanion()
        disabled = dict(self.config, gfg_auto_join_enabled=False)
        with patch("vice.gfg_runner.get_gfg_schedule", return_value=schedule), \
             patch("vice.gfg_runner.set_gfg_schedule_state"), \
             patch("vice.config.load_config", return_value=disabled):
            result = run_scheduled_class(
                4, config=self.config, browser_companion=companion,
                workflow_resumer=lambda _run_id: workflow, notify=Mock(),
            )
        self.assertEqual(result["state"], "NEEDS_USER_ACTION")
        self.assertIn("before Join", result["message"])
        companion.join_scheduled_class.assert_not_called()

    def test_emergency_stop_during_monitoring_stops_active_attendance(self):
        schedule = dict(self.schedule, status="class_found", workflow_run_id=5)
        workflow = _workflow("MONITORING")
        companion = FakeCompanion()
        disabled = dict(self.config, gfg_auto_join_enabled=False)
        with patch("vice.gfg_runner.get_gfg_schedule", return_value=schedule), \
             patch("vice.gfg_runner.set_gfg_schedule_state"), \
             patch("vice.gfg_runner.GFGLectureAudioSession", FakeLectureSession), \
             patch("vice.config.load_config", return_value=disabled):
            result = run_scheduled_class(
                4, config=self.config, browser_companion=companion,
                workflow_resumer=lambda _run_id: workflow, notify=Mock(),
            )
        self.assertEqual(result["state"], "NEEDS_USER_ACTION")
        self.assertIn("disabled by VICE Emergency Stop", result["message"])
        self.assertEqual(workflow.state, "NEEDS_USER_ACTION")

    def test_auto_join_disabled_never_opens_browser(self):
        companion = FakeCompanion()
        companion.open_dashboard = Mock()
        config = dict(self.config, gfg_auto_join_enabled=False)
        with patch("vice.gfg_runner.get_gfg_schedule", return_value=self.schedule):
            result = run_scheduled_class(4, config=config, browser_companion=companion)
        self.assertEqual(result["state"], "AUTO_JOIN_DISABLED")
        companion.join_scheduled_class.assert_not_called()
        companion.open_dashboard.assert_not_called()

    def test_nonpersistent_browser_profile_pauses_before_class_actions(self):
        companion = FakeCompanion(persistent=False)
        with patch("vice.gfg_runner.get_gfg_schedule", return_value=self.schedule), \
             patch("vice.gfg_runner.set_gfg_schedule_state") as set_state:
            result = run_scheduled_class(
                4, config=self.config, browser_companion=companion, notify=Mock()
            )
        self.assertEqual(result["state"], "NEEDS_USER_ACTION")
        companion.join_scheduled_class.assert_not_called()
        set_state.assert_called_once_with(4, "needs_user_action", workflow_run_id=None)

    def test_full_class_lifecycle_joins_verifies_privacy_and_completes_notes(self):
        companion = FakeCompanion(session_evidence=[
            {"room_visible": True, "session_indicator": True, "join_control_gone": True},
            {"class_ended_message": True, "session_ended": True},
        ])
        workflow = _workflow("CLASS_FOUND")
        clock = [0.0]

        def monotonic():
            return clock[0]

        def sleep(seconds):
            clock[0] += seconds

        with patch("vice.gfg_runner.get_gfg_schedule", return_value=self.schedule), \
             patch("vice.gfg_runner.prepare_scheduled_class", return_value={
                 "state": "CLASS_FOUND", "workflow_run_id": 5,
             }), \
             patch("vice.gfg_runner.set_gfg_schedule_state") as set_state, \
             patch("vice.gfg_runner.GFGLectureAudioSession", FakeLectureSession):
            result = run_scheduled_class(
                4, config=self.config, browser_companion=companion,
                workflow_resumer=lambda _run_id: workflow,
                notify=Mock(), sleep=sleep, monotonic=monotonic,
            )
        self.assertEqual(result["state"], "COMPLETED")
        self.assertTrue(result["automatic_join"])
        self.assertFalse(result["audio_capture_used"])
        companion.join_scheduled_class.assert_called_once_with("Queues - Live Class")
        set_state.assert_called_with(4, "completed", workflow_run_id=5)
        self.assertEqual(workflow.state, "COMPLETED")

    def test_resumed_verified_session_does_not_click_join_again(self):
        schedule = dict(self.schedule, status="class_found", workflow_run_id=5)
        companion = FakeCompanion(session_evidence=[
            {"room_visible": True, "session_indicator": True, "join_control_gone": True},
            {"class_ended_message": True, "session_ended": True},
        ])
        workflow = _workflow("MONITORING")
        clock = [0.0]

        def monotonic():
            return clock[0]

        def sleep(seconds):
            clock[0] += seconds

        with patch("vice.gfg_runner.get_gfg_schedule", return_value=schedule), \
             patch("vice.gfg_runner.prepare_scheduled_class") as prepare, \
             patch("vice.gfg_runner.set_gfg_schedule_state") as set_state, \
             patch("vice.gfg_runner.GFGLectureAudioSession", FakeLectureSession):
            result = run_scheduled_class(
                4, config=self.config, browser_companion=companion,
                workflow_resumer=lambda _run_id: workflow,
                notify=Mock(), sleep=sleep, monotonic=monotonic,
            )
        self.assertEqual(result["state"], "COMPLETED")
        companion.join_scheduled_class.assert_not_called()
        companion.reopen_class_url.assert_called_once_with(workflow.class_url)
        prepare.assert_not_called()
        set_state.assert_called_with(4, "completed", workflow_run_id=5)

    def test_screen_capture_guard_is_rechecked_after_join(self):
        companion = FakeCompanion()
        companion.verify_privacy = Mock(side_effect=[
            {
                "camera_enabled": False, "microphone_muted": True,
                "media_access_blocked": True, "screen_capture_blocked": True,
            },
            {
                "camera_enabled": False, "microphone_muted": True,
                "media_access_blocked": True, "screen_capture_blocked": False,
            },
        ])
        companion.inspect_session = Mock()
        workflow = _workflow("CLASS_FOUND")
        with patch("vice.gfg_runner.get_gfg_schedule", return_value=self.schedule), \
             patch("vice.gfg_runner.prepare_scheduled_class", return_value={
                 "state": "CLASS_FOUND", "workflow_run_id": 5,
             }), \
             patch("vice.gfg_runner.set_gfg_schedule_state") as set_state:
            result = run_scheduled_class(
                4, config=self.config, browser_companion=companion,
                workflow_resumer=lambda _run_id: workflow, notify=Mock(),
            )
        self.assertEqual(result["state"], "NEEDS_USER_ACTION")
        self.assertEqual(workflow.state, "NEEDS_USER_ACTION")
        companion.join_scheduled_class.assert_called_once_with("Queues - Live Class")
        self.assertEqual(companion.verify_privacy.call_count, 2)
        companion.inspect_session.assert_not_called()
        set_state.assert_called_with(4, "needs_user_action", workflow_run_id=5)

    def test_privacy_failure_stops_before_attendance_is_verified(self):
        companion = FakeCompanion(privacy={
            "camera_enabled": True, "microphone_muted": True,
            "media_access_blocked": True, "screen_capture_blocked": True,
        })
        companion.inspect_session = Mock()
        workflow = _workflow("CLASS_FOUND")
        with patch("vice.gfg_runner.get_gfg_schedule", return_value=self.schedule), \
             patch("vice.gfg_runner.prepare_scheduled_class", return_value={
                 "state": "CLASS_FOUND", "workflow_run_id": 5,
             }), \
             patch("vice.gfg_runner.set_gfg_schedule_state") as set_state:
            result = run_scheduled_class(
                4, config=self.config, browser_companion=companion,
                workflow_resumer=lambda _run_id: workflow, notify=Mock(),
            )
        self.assertEqual(result["state"], "NEEDS_USER_ACTION")
        self.assertEqual(workflow.state, "NEEDS_USER_ACTION")
        companion.join_scheduled_class.assert_not_called()
        companion.inspect_session.assert_not_called()
        set_state.assert_called_with(4, "needs_user_action", workflow_run_id=5)


if __name__ == "__main__":
    unittest.main()
