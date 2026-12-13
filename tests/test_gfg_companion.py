import json
import sqlite3
import unittest
from contextlib import contextmanager
from unittest.mock import patch

from vice.gfg_companion import (
    GFGClassWorkflow, GFGWorkflowError, DuplicateClassInstance, class_instance_id
)


class GFGClassWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.events, self.finishes = [], []
        self.workflow = GFGClassWorkflow(
            7, "Python DSA", "Arrays - Live Class 1", "2026-12-15T18:00:00+05:30",
            event_writer=lambda *args: self.events.append(args),
            finish_writer=lambda *args: self.finishes.append(args),
        )

    def reach_privacy(self):
        for state in ("PREPARING", "BROWSER_OPENING", "AUTHENTICATION_CHECK",
                      "DASHBOARD_OPEN", "COURSE_FOUND", "CLASS_FOUND",
                      "CLASS_OPENING", "PRIVACY_CHECK"):
            self.workflow.transition(state, "test")

    def reach_joined(self):
        self.reach_privacy()
        self.assertTrue(self.workflow.verify_privacy(camera_enabled=False, microphone_muted=True, media_access_blocked=True, screen_capture_blocked=True))
        self.workflow.transition("JOINING", "single permitted Join attempt")
        self.assertTrue(self.workflow.verify_privacy(camera_enabled=False, microphone_muted=True, media_access_blocked=True, screen_capture_blocked=True))
        self.assertTrue(self.workflow.verify_joined({"room_visible": True, "session_indicator": True}))

    def test_happy_path_requires_privacy_notes_pdf_and_cleanup(self):
        self.reach_joined()
        self.assertTrue(self.workflow.authorize_audio_capture(class_audio_permitted=True, user_opted_in=True))
        self.workflow.begin_monitoring()
        self.assertFalse(self.workflow.confirm_class_ended({"silence_detected": True}))
        self.assertTrue(self.workflow.confirm_class_ended({"session_ended": True}))
        self.workflow.begin_notes_processing()
        self.workflow.mark_notes_generated()
        self.workflow.mark_pdf_generated("notes.pdf")
        self.workflow.begin_cleanup()
        self.workflow.mark_cleanup_completed()
        self.workflow.complete()
        self.assertEqual(self.workflow.state, "COMPLETED")
        self.assertEqual(self.finishes[-1][1], "completed")


    def test_privacy_requires_all_media_and_screen_capture_guards(self):
        self.reach_privacy()
        with self.assertRaisesRegex(ValueError, "media-access and screen-capture"):
            self.workflow.verify_privacy(camera_enabled=False, microphone_muted=True)
        self.assertFalse(self.workflow.privacy_verified)
        self.assertFalse(self.workflow.verify_privacy(
            camera_enabled=False, microphone_muted=True,
            media_access_blocked=True, screen_capture_blocked=False,
        ))
        self.assertEqual(self.workflow.state, "NEEDS_USER_ACTION")

    def test_join_cannot_be_attempted_until_privacy_is_verified(self):
        self.reach_privacy()
        with self.assertRaisesRegex(GFGWorkflowError, "must be verified before clicking Join"):
            self.workflow.transition("JOINING", "attempt too early")
        self.assertFalse(self.workflow.join_attempted)
        self.assertEqual(self.workflow.state, "PRIVACY_CHECK")

    def test_privacy_failure_stops_workflow(self):
        self.reach_privacy()
        self.assertFalse(self.workflow.verify_privacy(camera_enabled=True, microphone_muted=True, media_access_blocked=True, screen_capture_blocked=True))
        self.assertEqual(self.workflow.state, "NEEDS_USER_ACTION")
        self.assertEqual(self.finishes[-1][1], "needs_attention")

    def test_join_click_alone_does_not_verify_attendance(self):
        self.reach_privacy()
        self.workflow.verify_privacy(camera_enabled=False, microphone_muted=True, media_access_blocked=True, screen_capture_blocked=True)
        self.workflow.transition("JOINING", "single permitted Join attempt")
        self.assertFalse(self.workflow.verify_joined({"room_visible": False, "join_clicked": True}))
        self.assertEqual(self.workflow.state, "NEEDS_USER_ACTION")

    def test_join_requires_room_and_independent_signal(self):
        self.reach_privacy()
        self.workflow.verify_privacy(camera_enabled=False, microphone_muted=True, media_access_blocked=True, screen_capture_blocked=True)
        self.workflow.transition("JOINING", "single permitted Join attempt")
        self.assertFalse(self.workflow.verify_joined({"room_visible": True}))
        self.assertEqual(self.workflow.state, "NEEDS_USER_ACTION")

    def test_audio_requires_provider_permission_and_user_opt_in(self):
        self.reach_joined()
        self.assertFalse(self.workflow.authorize_audio_capture(class_audio_permitted=True, user_opted_in=False))
        self.assertEqual(self.workflow.state, "MONITORING")
        self.assertFalse(self.workflow.audio_capture_authorized)

    def test_recovery_is_bounded_to_three_attempts(self):
        self.reach_joined()
        self.workflow.begin_monitoring()
        for attempt in (1, 2, 3):
            self.assertEqual(self.workflow.start_recovery("player disconnected"), attempt)
            self.workflow.recovery_failed("reconnect did not restore player")
        self.assertEqual(self.workflow.state, "NEEDS_USER_ACTION")
        self.assertEqual(self.workflow.recovery_attempts, 3)

    def test_successful_recovery_returns_to_monitoring(self):
        self.reach_joined()
        self.workflow.begin_monitoring()
        self.assertEqual(self.workflow.start_recovery("temporary freeze"), 1)
        self.assertEqual(self.workflow.state, "RECOVERING")
        self.workflow.recovery_succeeded("player resumed")
        self.assertEqual(self.workflow.state, "MONITORING")
        self.assertEqual(self.workflow.recovery_attempts, 0)

    def test_audio_capture_recovery_transitions_and_restores_capture_state(self):
        self.reach_joined()
        self.workflow.authorize_audio_capture(class_audio_permitted=True, user_opted_in=True)
        self.assertEqual(self.workflow.state, "AUDIO_CAPTURE_ACTIVE")
        self.assertEqual(self.workflow.start_recovery("speaker endpoint changed"), 1)
        self.assertEqual(self.workflow.state, "RECOVERING")
        self.workflow.recovery_succeeded("loopback stream reopened")
        self.assertEqual(self.workflow.state, "AUDIO_CAPTURE_ACTIVE")
        self.assertEqual(self.workflow.recovery_attempts, 0)

    def test_audio_capture_recovery_stops_after_three_failures(self):
        self.reach_joined()
        self.workflow.authorize_audio_capture(class_audio_permitted=True, user_opted_in=True)
        for attempt in (1, 2, 3):
            self.assertEqual(self.workflow.start_recovery("loopback stream stopped"), attempt)
            self.workflow.recovery_failed("output device unavailable")
        self.assertEqual(self.workflow.state, "NEEDS_USER_ACTION")
    def test_audio_capture_requires_notes_and_pdf_before_completion(self):
        self.reach_joined()
        self.workflow.authorize_audio_capture(class_audio_permitted=True, user_opted_in=True)
        self.workflow.begin_monitoring()
        self.workflow.confirm_class_ended({"player_completed": True})
        self.workflow.begin_notes_processing()
        self.workflow.mark_notes_generated()
        self.workflow.begin_cleanup()
        self.workflow.mark_cleanup_completed()
        with self.assertRaisesRegex(GFGWorkflowError, "notes and a PDF"):
            self.workflow.complete()

    def test_invalid_transition_is_rejected(self):
        with self.assertRaises(GFGWorkflowError):
            self.workflow.transition("JOIN_VERIFIED")

    def test_event_log_redacts_secrets(self):
        self.workflow.transition("PREPARING", "auth token=abc123")
        self.assertNotIn("abc123", self.events[-1][4])
        self.workflow.transition("BROWSER_OPENING", "Authorization: Bearer secret-token")
        self.assertNotIn("secret-token", self.events[-1][4])

    def test_instance_id_is_timezone_stable(self):
        a = class_instance_id("Python", "Lecture 1", "2026-12-15T18:00:00+05:30")
        b = class_instance_id(" python ", "lecture 1", "2026-12-15T12:30:00+00:00")
        self.assertEqual(a, b)

    def test_duplicate_scheduler_wakeup_is_rejected(self):
        conn = sqlite3.connect(":memory:")
        conn.execute("""CREATE TABLE task_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, description TEXT NOT NULL,
            source TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL, max_steps INTEGER NOT NULL)""")
        conn.commit()

        @contextmanager
        def fake_db():
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise

        with patch("vice.gfg_companion.database._db", fake_db):
            create_run = __import__("vice.gfg_companion", fromlist=["create_class_run"]).create_class_run
            run_id, instance = create_run("Python", "Lecture 1", "2026-12-15T18:00:00+05:30")
            self.assertGreater(run_id, 0)
            self.assertEqual(len(instance), 24)
            with self.assertRaises(DuplicateClassInstance):
                create_run("Python", "Lecture 1", "2026-12-15T12:30:00+00:00")
        conn.close()

    def test_resume_replays_recovery_state_and_resets_retry_budget(self):
        events = [
            {"operation": "gfg_state", "result": json.dumps({
                "event": "created", "state": "SCHEDULED", "course_name": "Python",
                "class_title": "Lecture 1", "scheduled_start": "2026-12-15T12:30:00+00:00",
                "instance_id": "abc123", "recovery_attempt": 0})},
            {"operation": "gfg_state", "result": json.dumps({
                "event": "privacy_verified", "state": "PRIVACY_CHECK", "recovery_attempt": 0})},
            {"operation": "gfg_state", "result": json.dumps({
                "event": "transition", "state": "JOIN_VERIFIED", "recovery_attempt": 0})},
            {"operation": "gfg_state", "result": json.dumps({
                "event": "transition", "state": "AUDIO_CAPTURE_ACTIVE", "recovery_attempt": 0})},
            {"operation": "gfg_state", "result": json.dumps({
                "event": "transition", "state": "MONITORING", "recovery_attempt": 0})},
            {"operation": "gfg_state", "result": json.dumps({
                "event": "transition", "state": "RECOVERING", "recovery_attempt": 1})},
            {"operation": "gfg_state", "result": json.dumps({
                "event": "recovery_failed", "state": "RECOVERING", "recovery_attempt": 1})},
        ]
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE task_runs (id INTEGER PRIMARY KEY, status TEXT, updated_at TEXT, source TEXT)")
        conn.execute("INSERT INTO task_runs VALUES(7,'needs_attention','old','gfg_class')")
        conn.commit()

        @contextmanager
        def fake_db():
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise

        def event_writer(_run_id, operation, _target, _status, result, _error):
            events.append({"operation": operation, "result": result})

        with patch(
            "vice.gfg_companion.get_workflow",
            side_effect=lambda _run_id: {"source": "gfg_class", "steps": events},
        ), patch("vice.gfg_companion.database._db", fake_db):
            resumed = GFGClassWorkflow.resume(
                7, event_writer=event_writer, finish_writer=lambda *_args: None
            )
            self.assertEqual(resumed.state, "RECOVERING")
            self.assertEqual(resumed.recovery_attempts, 1)
            # Audio had been authorized, but recovery began from MONITORING.
            self.assertEqual(resumed._recovery_return_state, "MONITORING")
            resumed.recovery_succeeded("browser/player recovered")
            self.assertEqual(resumed.state, "MONITORING")
            self.assertEqual(resumed.recovery_attempts, 0)
            resumed_again = GFGClassWorkflow.resume(
                7, event_writer=event_writer, finish_writer=lambda *_args: None
            )
        self.assertEqual(resumed_again.state, "MONITORING")
        self.assertEqual(resumed_again.recovery_attempts, 0)
        conn.close()

    def test_resume_restores_state_and_privacy(self):
        events = [
            {"operation": "gfg_state", "result": json.dumps({
                "event": "created", "state": "SCHEDULED", "course_name": "Python",
                "class_title": "Lecture 1", "scheduled_start": "2026-12-15T12:30:00+00:00",
                "instance_id": "abc123", "recovery_attempt": 0})},
            {"operation": "gfg_state", "result": json.dumps({
                "event": "privacy_verified", "state": "PRIVACY_CHECK", "recovery_attempt": 0})},
            {"operation": "gfg_state", "result": json.dumps({
                "event": "transition", "state": "JOINING", "recovery_attempt": 0})},
            {"operation": "gfg_state", "result": json.dumps({
                "event": "transition", "state": "JOIN_VERIFIED", "recovery_attempt": 0})},
        ]
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE task_runs (id INTEGER PRIMARY KEY, status TEXT, updated_at TEXT, source TEXT)")
        conn.execute("INSERT INTO task_runs VALUES(7,'needs_attention','old','gfg_class')")
        conn.commit()

        @contextmanager
        def fake_db():
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise

        with patch("vice.gfg_companion.get_workflow", return_value={"source": "gfg_class", "steps": events}), \
             patch("vice.gfg_companion.database._db", fake_db):
            resumed = GFGClassWorkflow.resume(
                7, event_writer=lambda *args: None, finish_writer=lambda *args: None
            )
        self.assertEqual(resumed.state, "JOIN_VERIFIED")
        self.assertTrue(resumed.privacy_verified)
        self.assertTrue(resumed.join_attempted)
        self.assertTrue(resumed.join_verified)
        self.assertEqual(conn.execute("SELECT status FROM task_runs WHERE id=7").fetchone()[0], "running")
        conn.close()



    def test_class_recovery_url_persists_only_https_gfg_origin_and_path(self):
        saved = self.workflow.record_class_url(
            "https://www.geeksforgeeks.org/classroom/123/?token=private#player"
        )
        self.assertEqual(saved, "https://www.geeksforgeeks.org/classroom/123/")
        payload = json.loads(self.events[-1][4])
        self.assertEqual(payload["class_url"], saved)
        self.assertNotIn("private", self.events[-1][4])

    def test_class_recovery_url_rejects_non_gfg_and_sensitive_paths(self):
        with self.assertRaisesRegex(GFGWorkflowError, "HTTPS GeeksforGeeks"):
            self.workflow.record_class_url("https://evil.example/classroom/123")
        with self.assertRaisesRegex(GFGWorkflowError, "sensitive-looking"):
            self.workflow.record_class_url(
                "https://www.geeksforgeeks.org/classroom/session-token-123"
            )

    def test_resume_restores_sanitized_class_recovery_url(self):
        self.workflow.record_class_url(
            "https://www.geeksforgeeks.org/classroom/123/?session=private"
        )
        steps = [
            {"operation": event[1], "result": event[4]}
            for event in self.events
        ]
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE task_runs (id INTEGER PRIMARY KEY, status TEXT, updated_at TEXT, source TEXT)")
        conn.execute("INSERT INTO task_runs VALUES(7,'needs_attention','old','gfg_class')")
        conn.commit()

        @contextmanager
        def fake_db():
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise

        with patch(
            "vice.gfg_companion.get_workflow",
            return_value={"source": "gfg_class", "steps": steps},
        ), patch("vice.gfg_companion.database._db", fake_db):
            resumed = GFGClassWorkflow.resume(
                7, event_writer=lambda *_args: None, finish_writer=lambda *_args: None
            )
        self.assertEqual(
            resumed.class_url, "https://www.geeksforgeeks.org/classroom/123/"
        )
        self.assertNotIn("private", resumed.class_url)
        conn.close()

if __name__ == "__main__":
    unittest.main()

