import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from vice.gfg_companion import GFGClassWorkflow
from vice.gfg_lecture import (
    GFGLectureAudioSession, TranscriptSegment, classify_transcript,
    build_study_notes, render_notes_markdown, save_notes_pdf,
    _find_devanagari_font,
)


def joined_workflow():
    workflow = GFGClassWorkflow(
        101, "Python DSA", "Queues - Live Class", "2026-12-15T18:00:00+05:30",
        event_writer=lambda *_args: None, finish_writer=lambda *_args: None,
    )
    for state in (
        "PREPARING", "BROWSER_OPENING", "AUTHENTICATION_CHECK", "DASHBOARD_OPEN",
        "COURSE_FOUND", "CLASS_FOUND", "CLASS_OPENING", "PRIVACY_CHECK",
    ):
        workflow.transition(state, "test")
    workflow.verify_privacy(camera_enabled=False, microphone_muted=True, media_access_blocked=True, screen_capture_blocked=True)
    workflow.transition("JOINING", "single permitted Join attempt")
    workflow.verify_privacy(camera_enabled=False, microphone_muted=True, media_access_blocked=True, screen_capture_blocked=True)
    workflow.verify_joined({"room_visible": True, "session_indicator": True})
    return workflow


class FakeCapture:
    def __init__(self, **_kwargs):
        self.chunks = []
        self.stopped = False
    def start(self):
        return None
    def get_chunk(self, timeout=1.0):
        return self.chunks.pop(0) if self.chunks else None
    def stop(self):
        self.stopped = True


class GFGLectureTests(unittest.TestCase):
    def test_transcript_classifier_uses_explicit_cues(self):
        self.assertEqual(classify_transcript("A queue is defined as FIFO."), "definition")
        self.assertEqual(classify_transcript("For example, enqueue 5."), "example")
        self.assertEqual(classify_transcript("Step 1: initialize the array."), "procedure")
        self.assertEqual(classify_transcript("A student asked why this is FIFO."), "student_interaction")
        self.assertEqual(classify_transcript("Time complexity = O(n)."), "formula")
        self.assertEqual(classify_transcript(""), "unclear")

    def test_audio_capture_requires_verified_attendance_and_permission(self):
        workflow = GFGClassWorkflow(
            2, "Course", "Class", "2026-12-15T18:00:00+05:30",
            event_writer=lambda *_args: None, finish_writer=lambda *_args: None,
        )
        session = GFGLectureAudioSession(
            workflow, class_audio_permitted=True, user_opted_in=True,
            capture_factory=FakeCapture,
        )
        with self.assertRaisesRegex(RuntimeError, "verified class attendance"):
            session.start()

    def test_policy_denial_skips_capture_without_failing_attendance(self):
        workflow = joined_workflow()
        session = GFGLectureAudioSession(
            workflow, class_audio_permitted=False, user_opted_in=True,
            capture_factory=FakeCapture,
        )
        self.assertFalse(session.start())
        self.assertIsNone(session.capture)
        self.assertEqual(workflow.state, "MONITORING")

    def test_asr_chunks_are_timestamped_and_transcript_is_structured(self):
        workflow = joined_workflow()
        capture = FakeCapture()
        session = GFGLectureAudioSession(
            workflow, class_audio_permitted=True, user_opted_in=True,
            capture_factory=lambda **kwargs: capture,
            transcriber=lambda *_args, **_kwargs: SimpleNamespace(
                text="A queue is defined as a FIFO data structure.",
                engine="fake-asr", language="en",
            ),
        )
        self.assertTrue(session.start())
        from vice.gfg_audio import AudioChunk
        capture.chunks.append(AudioChunk(
            samples=[0.0] * 16000, sample_rate=16000,
            start_time="2026-12-15T12:30:00+00:00",
            end_time="2026-12-15T12:30:01+00:00",
        ))
        segment = session.process_next(timeout=0)
        self.assertEqual(segment.kind, "definition")
        self.assertEqual(segment.engine, "fake-asr")
        self.assertIn("FIFO", segment.text)
        workflow.confirm_class_ended({"session_ended": True})
        capture.stop()
        session.drain_pending()
        notes = build_study_notes(workflow, session.segments)
        markdown = render_notes_markdown(notes)
        self.assertIn("Definitions", markdown)
        self.assertIn("FIFO", markdown)
        self.assertIn("Full timestamped transcript", markdown)

    def test_asr_failure_marks_unclear_instead_of_inventing_text(self):
        workflow = joined_workflow()
        capture = FakeCapture()
        session = GFGLectureAudioSession(
            workflow, class_audio_permitted=True, user_opted_in=True,
            capture_factory=lambda **kwargs: capture,
            transcriber=lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("model failed")),
        )
        session.start()
        from vice.gfg_audio import AudioChunk
        capture.chunks.append(AudioChunk(
            samples=[0.0] * 16000, sample_rate=16000,
            start_time="start", end_time="end",
        ))
        segment = session.process_next(timeout=0)
        self.assertEqual(segment.kind, "unclear")
        self.assertEqual(segment.text, "")


    def test_initial_loopback_start_failure_keeps_verified_class_in_monitoring(self):
        workflow = joined_workflow()

        class BrokenCapture:
            def start(self):
                raise RuntimeError("speaker endpoint unavailable")

            def stop(self):
                return None

        session = GFGLectureAudioSession(
            workflow, class_audio_permitted=True, user_opted_in=True,
            capture_factory=lambda **_kwargs: BrokenCapture(),
        )
        self.assertFalse(session.start())
        self.assertEqual(workflow.state, "MONITORING")
        self.assertFalse(workflow.audio_capture_authorized)
        self.assertEqual(workflow.recovery_attempts, 0)
        self.assertIsNone(session.capture)
        self.assertIn("speaker endpoint unavailable", session.capture_error)

    def test_loopback_error_restarts_real_capture_and_returns_to_audio_state(self):
        workflow = joined_workflow()
        starts = []
        class FailingCapture(FakeCapture):
            def start(self):
                starts.append("failed")
            def get_chunk(self, timeout=1.0):
                raise RuntimeError("default speaker changed")
        class RecoveredCapture(FakeCapture):
            def start(self):
                starts.append("recovered")
        captures = iter([FailingCapture(), RecoveredCapture()])
        session = GFGLectureAudioSession(
            workflow, class_audio_permitted=True, user_opted_in=True,
            capture_factory=lambda **kwargs: next(captures),
            transcriber=lambda *_args, **_kwargs: SimpleNamespace(
                text="test", engine="fake-asr", language="en",
            ),
        )
        self.assertTrue(session.start())
        self.assertEqual(workflow.state, "AUDIO_CAPTURE_ACTIVE")
        workflow.begin_monitoring()
        self.assertEqual(workflow.state, "MONITORING")
        self.assertIsNone(session.process_next(timeout=0))
        self.assertEqual(starts, ["failed", "recovered"])
        self.assertEqual(workflow.state, "MONITORING")
        self.assertEqual(workflow.recovery_attempts, 0)
        self.assertIsInstance(session.capture, RecoveredCapture)

    def test_loopback_recovery_stops_after_three_failed_restarts(self):
        workflow = joined_workflow()
        class BrokenCapture(FakeCapture):
            def start(self):
                raise RuntimeError("speaker unavailable")
        creations = [0]
        def make_capture(**kwargs):
            creations[0] += 1
            return FakeCapture() if creations[0] == 1 else BrokenCapture()
        session = GFGLectureAudioSession(
            workflow, class_audio_permitted=True, user_opted_in=True,
            capture_factory=make_capture,
        )
        self.assertTrue(session.start())
        workflow.begin_monitoring()
        self.assertFalse(session.recover_capture("speaker disconnected"))
        self.assertEqual(workflow.state, "MONITORING")
        self.assertEqual(workflow.recovery_attempts, 0)
        self.assertFalse(workflow.audio_capture_authorized)
        self.assertIsNone(session.capture)
        self.assertTrue(session.capture_error)

    def test_pdf_export_creates_file_without_overwriting(self):
        workflow = joined_workflow()
        notes = build_study_notes(workflow, [
            TranscriptSegment("00:00", "00:10", "A queue is FIFO.", "explanation")
        ])
        with tempfile.TemporaryDirectory() as root:
            path = save_notes_pdf(notes, Path(root) / "notes.pdf")
            self.assertTrue(path.is_file())
            self.assertGreater(path.stat().st_size, 500)
            original = path.read_bytes()
            with self.assertRaises(FileExistsError):
                save_notes_pdf(notes, path)
            self.assertEqual(path.read_bytes(), original)



    def test_devanagari_pdf_fails_clearly_when_no_shaping_font_is_available(self):
        workflow = joined_workflow()
        notes = build_study_notes(workflow, [
            TranscriptSegment("00:00", "00:05", "हिंदी परीक्षण और डेटा संरचना।", "explanation")
        ])
        with patch("vice.gfg_lecture._find_devanagari_font", return_value=None):
            with tempfile.TemporaryDirectory() as root:
                with self.assertRaisesRegex(RuntimeError, "Devanagari"):
                    save_notes_pdf(notes, Path(root) / "hindi.pdf")

    def test_devanagari_pdf_uses_reportlab_shaping_when_runtime_support_exists(self):
        if _find_devanagari_font() is None:
            self.skipTest("No Nirmala UI or Noto Sans Devanagari font is installed.")
        try:
            import uharfbuzz  # noqa: F401
        except ImportError:
            self.skipTest("ReportLab's optional HarfBuzz shaping dependency is not installed.")

        workflow = joined_workflow()
        notes = build_study_notes(workflow, [
            TranscriptSegment("00:00", "00:05", "हिंदी परीक्षण और डेटा संरचना।", "explanation")
        ])
        with tempfile.TemporaryDirectory() as root:
            path = save_notes_pdf(notes, Path(root) / "hindi.pdf")
            self.assertTrue(path.is_file())
            self.assertGreater(path.stat().st_size, 500)

    def test_finalization_rechecks_consent_and_discards_pending_chunks(self):
        workflow = joined_workflow()
        capture = FakeCapture()
        transcriber = Mock()
        session = GFGLectureAudioSession(
            workflow, class_audio_permitted=True, user_opted_in=True,
            capture_factory=lambda **kwargs: capture,
            transcriber=transcriber,
            consent_check=lambda: False,
        )
        self.assertTrue(session.start())
        workflow.begin_monitoring()
        from vice.gfg_audio import AudioChunk
        capture.chunks.append(AudioChunk(
            samples=[0.0] * 16000, sample_rate=16000,
            start_time="start", end_time="end",
        ))
        result = session.finalize({"session_ended": True})
        self.assertIsNotNone(result)
        self.assertTrue(capture.stopped)
        self.assertIsNone(session.capture)
        self.assertEqual(session.segments, [])
        self.assertFalse(workflow.audio_capture_authorized)
        transcriber.assert_not_called()

    def test_audio_consent_revocation_stops_loopback_and_discards_pending_chunks(self):
        workflow = joined_workflow()
        capture = FakeCapture()
        transcriber = Mock()
        session = GFGLectureAudioSession(
            workflow, class_audio_permitted=True, user_opted_in=True,
            capture_factory=lambda **kwargs: capture,
            transcriber=transcriber,
            consent_check=lambda: False,
        )
        self.assertTrue(session.start())
        workflow.begin_monitoring()
        from vice.gfg_audio import AudioChunk
        capture.chunks.append(AudioChunk(
            samples=[0.0] * 16000, sample_rate=16000,
            start_time="start", end_time="end",
        ))
        session._last_consent_check = -100.0
        self.assertIsNone(session.process_next(timeout=0))
        self.assertTrue(capture.stopped)
        self.assertIsNone(session.capture)
        self.assertEqual(session.segments, [])
        self.assertFalse(workflow.audio_capture_authorized)
        self.assertEqual(workflow.state, "MONITORING")
        transcriber.assert_not_called()

if __name__ == "__main__":
    unittest.main()
