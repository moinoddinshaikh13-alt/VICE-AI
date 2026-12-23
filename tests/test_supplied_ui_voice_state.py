"""Regression tests for truthful supplied-workspace microphone lifecycle UI."""
import importlib.util
import unittest
from unittest.mock import patch

HAS_QT = importlib.util.find_spec("PySide6") is not None

if HAS_QT:
    from vice.voice_lifecycle import VoiceLifecycle
    from vice.supplied_ui.voice_engine import SpeechCaptureWorker, TTSSpeaker
    try:
        from vice.supplied_ui.main_window import ViceMainWindow
        HAS_SUPPLIED_UI = True
    except ImportError:
        HAS_SUPPLIED_UI = False
else:
    HAS_SUPPLIED_UI = False


class _Signal:
    def __init__(self):
        self._slots = []

    def connect(self, slot):
        self._slots.append(slot)

    def emit(self, *args):
        for slot in tuple(self._slots):
            slot(*args)


class _Label:
    def __init__(self, value=""):
        self.value = value

    def setText(self, value):
        self.value = str(value)

    def text(self):
        return self.value


class _Style:
    def unpolish(self, _widget):
        pass

    def polish(self, _widget):
        pass


class _Button:
    def __init__(self):
        self.icon = None
        self.tooltip = ""
        self.enabled = True
        self._object_name = "WakeOff"
        self._style = _Style()
        self.text = ""

    def setIcon(self, icon):
        self.icon = icon

    def setToolTip(self, value):
        self.tooltip = str(value)

    def setEnabled(self, value):
        self.enabled = bool(value)

    def setText(self, value):
        self.text = str(value)

    def setObjectName(self, value):
        self._object_name = str(value)

    def objectName(self):
        return self._object_name

    def style(self):
        return self._style


class _Orb:
    def __init__(self):
        self.state = "idle"

    def set_orb_state(self, state):
        self.state = str(state)


class _Analyzer:
    def __init__(self):
        self.active = False

    def start(self):
        self.active = True

    def stop(self):
        self.active = False


class _StatusBar:
    def __init__(self):
        self.messages = []

    def showMessage(self, message, *_args):
        self.messages.append(str(message))


class _Broker:
    stopped = False


class _FakeSpeechWorker:
    def __init__(self, *_args, **_kwargs):
        self.transcribed = _Signal()
        self.error = _Signal()
        self.stream_opened = _Signal()
        self.listening_started = _Signal()
        self.reconnecting = _Signal()
        self.finished_listening = _Signal()
        self._cancelled = False
        self.running = False

    @property
    def cancelled(self):
        return self._cancelled

    def start(self):
        self.running = True

    def stop(self):
        self._cancelled = True

    def isRunning(self):
        return self.running


class _FakeWakeWorker:
    def __init__(self, *_args, **_kwargs):
        self.wake_detected = _Signal()
        self.status_error = _Signal()
        self.finished = _Signal()
        self.running = False
        self.listening = False

    def start(self):
        self.running = True

    def isRunning(self):
        return self.running

    @property
    def listener_status(self):
        return {"listening": self.listening}

    def stop(self):
        self.running = False
        self.listening = False


class _FakeWindow:
    def __init__(self):
        self.theme_cfg = {"bg": "#090c12", "accent": "#00E5FF"}
        self.orb = _Orb()
        self.voice_status_lbl = _Label("Ready")
        self.voice_mic_btn = _Button()
        self.chat_mic_btn = _Button()
        self.wake_btn = _Button()
        self.mic_analyzer = _Analyzer()
        self.speech_worker = None
        self.chat_speech_worker = None
        self.wake_worker = None
        self._wake_word_resume_requested = False
        self._pending_microphone_target = None
        self.active_inference = None
        self.tts = type("_TTS", (), {"is_speaking": False})()
        self.handoff_targets = []
        self._request_microphone_handoff = self.handoff_targets.append
        self.broker = _Broker()
        self._status_bar = _StatusBar()
        self._cancel_microphone_handoff = lambda: None
        self.events = []
        self.commands = []
        self._execute_voice_command = self.commands.append
        self._notify_event = lambda *args: self.events.append(args)
        self._set_wake_button_state = lambda enabled=False, **kwargs: (
            ViceMainWindow._set_wake_button_state(self, enabled, **kwargs)
        )
        self._update_live_mode_setting_status = lambda: (
            ViceMainWindow._update_live_mode_setting_status(self)
        )
        self._on_speech_capture_stream_opened = lambda worker: (
            ViceMainWindow._on_speech_capture_stream_opened(self, worker)
        )
        self._on_speech_capture_started = lambda worker: (
            ViceMainWindow._on_speech_capture_started(self, worker)
        )
        self._on_speech_capture_reconnecting = lambda worker, message: (
            ViceMainWindow._on_speech_capture_reconnecting(self, worker, message)
        )
        self._on_speech_capture_error = lambda message: (
            ViceMainWindow._on_speech_capture_error(self, message)
        )
        self._on_speech_capture_done = lambda: (
            ViceMainWindow._on_speech_capture_done(self)
        )
        self._on_chat_dictation_started = lambda worker: (
            ViceMainWindow._on_chat_dictation_started(self, worker)
        )
        self._on_chat_dictation_reconnecting = lambda worker, message: (
            ViceMainWindow._on_chat_dictation_reconnecting(self, worker, message)
        )
        self._on_chat_dictation = lambda text: self.commands.append(text)
        self._on_chat_dictation_error = lambda message: (
            ViceMainWindow._on_chat_dictation_error(self, message)
        )
        self._on_chat_dictation_done = lambda: (
            ViceMainWindow._on_chat_dictation_done(self)
        )
        self._on_wakeword_detected = lambda command: self.events.append(
            ("wake-detected", command)
        )
        self._on_wakeword_status = lambda message: (
            ViceMainWindow._on_wakeword_status(self, message)
        )
        self._on_wakeword_worker_finished = lambda worker=None: (
            ViceMainWindow._on_wakeword_worker_finished(self, worker)
        )
        self._resume_wake_word_if_idle = lambda: (
            ViceMainWindow._resume_wake_word_if_idle(self)
        )

    def statusBar(self):
        return self._status_bar

    def sender(self):
        return self.wake_worker


@unittest.skipUnless(HAS_QT, "PySide6 desktop extra is optional")
class SpeechCaptureWorkerLifecycleTests(unittest.TestCase):
    def test_open_stream_waits_for_first_frame_before_showing_listening(self):
        window = _FakeWindow()
        worker = _FakeSpeechWorker()
        window.speech_worker = worker

        window._on_speech_capture_stream_opened(worker)
        self.assertEqual(window.voice_status_lbl.text(), "Microphone stream open · waiting for audio frames…")
        self.assertEqual(window.orb.state, "idle")

        window._on_speech_capture_started(worker)
        self.assertEqual(window.voice_status_lbl.text(), "Listening to microphone input…")
        self.assertEqual(window.orb.state, "listening")

    def test_open_stream_status_returns_to_ready_when_no_frame_arrives(self):
        window = _FakeWindow()
        window.voice_status_lbl.setText("Microphone stream open · waiting for audio frames…")

        window._on_speech_capture_done()
        self.assertEqual(window.voice_status_lbl.text(), "Ready · Click orb or speak a command")
        self.assertEqual(window.orb.state, "idle")

    def test_worker_publishes_reconnect_and_live_only_after_callbacks(self):
        lifecycle = VoiceLifecycle("READY")
        observed_states = []
        reconnecting = []
        stream_opened = []
        listening = []
        transcripts = []
        finished = []

        def fake_listen_once(*_args, **kwargs):
            kwargs["on_stream_open"]()
            observed_states.append(lifecycle.state)
            kwargs["on_stream_reconnecting"](
                "Windows default microphone changed; reopening the capture stream."
            )
            observed_states.append(lifecycle.state)
            kwargs["on_stream_ready"]()
            observed_states.append(lifecycle.state)
            return "hello there"

        with patch("vice.supplied_ui.voice_engine.VOICE_LIFECYCLE", lifecycle), patch(
            "vice.supplied_ui.voice_engine.load_config", return_value={}
        ), patch("vice.supplied_ui.voice_engine.listen_once", side_effect=fake_listen_once):
            worker = SpeechCaptureWorker()
            worker.stream_opened.connect(stream_opened.append)
            worker.reconnecting.connect(
                lambda source, message: reconnecting.append((source, message))
            )
            worker.listening_started.connect(listening.append)
            worker.transcribed.connect(transcripts.append)
            worker.finished_listening.connect(lambda: finished.append(True))
            worker.run()

        self.assertEqual(observed_states, ["STARTING", "INTERRUPTED", "LISTENING"])
        self.assertEqual(stream_opened, [worker])
        self.assertEqual(
            reconnecting,
            [(
                worker,
                "Windows default microphone changed; reopening the capture stream.",
            )],
        )
        self.assertEqual(listening, [worker])
        self.assertEqual(transcripts, ["hello there"])
        self.assertEqual(finished, [True])
        self.assertEqual(lifecycle.state, "READY")

    def test_recovery_failure_transitions_interrupted_capture_to_error(self):
        lifecycle = VoiceLifecycle("READY")
        errors = []

        def failed_recovery(*_args, **kwargs):
            kwargs["on_stream_reconnecting"]("Windows microphone endpoint changed.")
            raise RuntimeError("Microphone recovery failed")

        with patch("vice.supplied_ui.voice_engine.VOICE_LIFECYCLE", lifecycle), patch(
            "vice.supplied_ui.voice_engine.load_config", return_value={}
        ), patch(
            "vice.supplied_ui.voice_engine.listen_once", side_effect=failed_recovery
        ):
            worker = SpeechCaptureWorker()
            worker.error.connect(errors.append)
            worker.run()

        self.assertEqual(errors, ["Microphone recovery failed"])
        self.assertEqual(lifecycle.state, "ERROR")

    def test_worker_never_announces_listening_without_a_first_audio_frame(self):
        lifecycle = VoiceLifecycle("READY")
        listening = []
        with patch("vice.supplied_ui.voice_engine.VOICE_LIFECYCLE", lifecycle), patch(
            "vice.supplied_ui.voice_engine.load_config", return_value={}
        ), patch("vice.supplied_ui.voice_engine.listen_once", return_value=""):
            worker = SpeechCaptureWorker()
            worker.listening_started.connect(listening.append)
            worker.run()

        self.assertEqual(listening, [])
        self.assertEqual(lifecycle.state, "READY")


@unittest.skipUnless(HAS_QT, "PySide6 desktop extra is optional")
class TTSSpeakerGenerationTests(unittest.TestCase):
    def test_stale_completion_cannot_end_replacement_utterance(self):
        class _Controller:
            rate = 175
            error = None

            def stop(self):
                pass

            def update_settings(self, **_kwargs):
                pass

            def speak(self, _text):
                pass

            def shutdown(self):
                pass

        class _VoiceManager:
            def __init__(self, _configured_path=None):
                self.voices_dir = "unused-test-voices"

        controller = _Controller()
        with patch(
            "vice.supplied_ui.voice_engine.load_config", return_value={}
        ), patch(
            "vice.supplied_ui.voice_engine.VoiceManager", _VoiceManager
        ), patch(
            "vice.supplied_ui.voice_engine.SpeechController", return_value=controller
        ):
            speaker = TTSSpeaker()
            speaker._speech_generation = 12
            speaker._speaking = True

            speaker._on_finished(11)
            self.assertTrue(
                speaker._speaking,
                "A stale completion from the replaced utterance ended current speech",
            )

            speaker._on_finished(12)
            self.assertFalse(speaker._speaking)


@unittest.skipUnless(HAS_SUPPLIED_UI, "PySide6 supplied desktop workspace is optional")
class SuppliedWorkspaceVoiceStateTests(unittest.TestCase):
    def test_voice_orb_and_mic_only_show_live_after_first_frame(self):
        window = _FakeWindow()
        with patch(
            "vice.supplied_ui.main_window.SpeechCaptureWorker", _FakeSpeechWorker
        ), patch(
            "vice.supplied_ui.main_window.make_mic_icon",
            side_effect=lambda color, active: (color, active),
        ):
            ViceMainWindow._start_voice_capture_now(window)
            worker = window.speech_worker

            self.assertEqual(window.orb.state, "idle")
            self.assertEqual(window.voice_status_lbl.text(), "Starting microphone capture…")
            self.assertFalse(window.voice_mic_btn.icon[1])

            worker.reconnecting.emit(
                worker, "Windows default microphone changed; reopening the capture stream."
            )
            self.assertEqual(window.orb.state, "idle")
            self.assertIn("Microphone reconnecting", window.voice_status_lbl.text())
            self.assertFalse(window.voice_mic_btn.icon[1])

            worker.listening_started.emit(worker)
            self.assertEqual(window.orb.state, "listening")
            self.assertEqual(window.voice_status_lbl.text(), "Listening to microphone input…")
            self.assertTrue(window.voice_mic_btn.icon[1])

            worker.error.emit("Microphone unavailable")
            self.assertEqual(window.orb.state, "idle")
            self.assertEqual(window.voice_status_lbl.text(), "Microphone unavailable")
            self.assertFalse(window.voice_mic_btn.icon[1])

            worker.finished_listening.emit()
            self.assertEqual(window.voice_status_lbl.text(), "Microphone unavailable")

    def test_repeated_microphone_start_stop_cycles_remain_reusable(self):
        window = _FakeWindow()
        with patch(
            "vice.supplied_ui.main_window.SpeechCaptureWorker", _FakeSpeechWorker
        ), patch(
            "vice.supplied_ui.main_window.make_mic_icon",
            side_effect=lambda color, active: (color, active),
        ):
            for _ in range(25):
                ViceMainWindow._start_voice_capture_now(window)
                worker = window.speech_worker
                self.assertTrue(worker.isRunning())
                ViceMainWindow._toggle_voice_mic(window)
                self.assertTrue(worker.cancelled)
                worker.running = False
                worker.finished_listening.emit()
                self.assertEqual(
                    window.voice_status_lbl.text(),
                    "Ready · Click orb or speak a command",
                )
                self.assertEqual(window.orb.state, "idle")

    def test_voice_stop_reports_stopping_then_returns_to_ready(self):
        window = _FakeWindow()
        worker = _FakeSpeechWorker()
        worker.running = True
        window.speech_worker = worker
        worker.finished_listening.connect(window._on_speech_capture_done)
        with patch(
            "vice.supplied_ui.main_window.make_mic_icon",
            side_effect=lambda color, active: (color, active),
        ):
            ViceMainWindow._toggle_voice_mic(window)
            self.assertTrue(worker.cancelled)
            self.assertEqual(window.voice_status_lbl.text(), "Stopping microphone capture…")
            self.assertEqual(window.orb.state, "idle")

            worker.running = False
            worker.finished_listening.emit()
            self.assertEqual(
                window.voice_status_lbl.text(), "Ready · Click orb or speak a command"
            )

    def test_chat_dictation_waits_for_first_frame_and_reports_recovery(self):
        window = _FakeWindow()
        with patch(
            "vice.supplied_ui.main_window.SpeechCaptureWorker", _FakeSpeechWorker
        ), patch(
            "vice.supplied_ui.main_window.make_mic_icon",
            side_effect=lambda color, active: (color, active),
        ):
            ViceMainWindow._start_chat_dictation_now(window)
            worker = window.chat_speech_worker

            self.assertEqual(window.chat_mic_btn.tooltip, "Starting dictation… click to stop")
            self.assertFalse(window.chat_mic_btn.icon[1])

            worker.listening_started.emit(worker)
            self.assertEqual(window.chat_mic_btn.tooltip, "Listening… click to stop")
            self.assertTrue(window.chat_mic_btn.icon[1])

            worker.reconnecting.emit(worker, "Windows input endpoint changed.")
            self.assertEqual(
                window.chat_mic_btn.tooltip, "Reconnecting microphone… click to stop"
            )
            self.assertFalse(window.chat_mic_btn.icon[1])

            worker.finished_listening.emit()
            self.assertEqual(window.chat_mic_btn.tooltip, "Dictate a message")
            self.assertTrue(window.chat_mic_btn.enabled)

    def test_wake_word_resumes_after_voice_capture_and_tts_release(self):
        window = _FakeWindow()
        window._wake_word_resume_requested = True
        window.voice_status_lbl.setText("Ready")
        self.assertTrue(ViceMainWindow._resume_wake_word_if_idle(window))
        self.assertEqual(window.handoff_targets, ["wake"])
        self.assertIsNone(window._pending_microphone_target)

    def test_wake_word_resume_waits_while_tts_or_inference_is_active(self):
        window = _FakeWindow()
        window._wake_word_resume_requested = True
        window.tts.is_speaking = True
        self.assertFalse(ViceMainWindow._resume_wake_word_if_idle(window))
        self.assertEqual(window.handoff_targets, [])
        window.tts.is_speaking = False
        window.active_inference = type(
            "_Inference", (), {"isRunning": lambda self: True}
        )()
        self.assertFalse(ViceMainWindow._resume_wake_word_if_idle(window))
        self.assertEqual(window.handoff_targets, [])

    def test_paused_wake_button_click_cancels_automatic_resume(self):
        window = _FakeWindow()
        window._wake_word_resume_requested = True
        window.wake_btn.setObjectName("WakePaused")
        ViceMainWindow._toggle_wake_word(window)
        self.assertFalse(window._wake_word_resume_requested)
        self.assertEqual(window.wake_btn.objectName(), "WakeOff")

    def test_wake_word_stop_preserves_paused_state_when_auto_resume_is_pending(self):
        window = _FakeWindow()
        window._wake_word_resume_requested = True
        worker = _FakeWakeWorker()
        worker.running = True
        window.wake_worker = worker
        callbacks = []
        fake_timer = type(
            "_FakeTimer",
            (),
            {"singleShot": staticmethod(
                lambda _delay, _parent, callback: callbacks.append(callback)
            )},
        )
        with patch("vice.supplied_ui.main_window.QTimer", fake_timer):
            ViceMainWindow._request_wake_word_stop(window)
            worker.running = False
            callbacks[0]()
        self.assertEqual(window.wake_btn.objectName(), "WakePaused")
        self.assertTrue(window.wake_btn.enabled)

    def test_wake_word_stop_reports_stopping_until_worker_finishes(self):
        window = _FakeWindow()
        worker = _FakeWakeWorker()
        worker.running = True
        window.wake_worker = worker
        callbacks = []
        fake_timer = type(
            "_FakeTimer",
            (),
            {"singleShot": staticmethod(
                lambda _delay, _parent, callback: callbacks.append(callback)
            )},
        )

        with patch("vice.supplied_ui.main_window.QTimer", fake_timer):
            ViceMainWindow._request_wake_word_stop(window)
            self.assertEqual(window.wake_btn.objectName(), "WakeStopping")
            self.assertFalse(window.wake_btn.enabled)
            self.assertEqual(
                window.voice_status_lbl.text(),
                "Stopping wake-word listener and releasing the Windows microphone…",
            )
            self.assertEqual(len(callbacks), 1)
            callbacks[0]()

        self.assertEqual(window.wake_btn.objectName(), "WakeOff")
        self.assertTrue(window.wake_btn.enabled)
        self.assertIsNone(window.wake_worker)

    def test_wake_word_button_distinguishes_starting_live_reconnecting_and_stopped(self):
        window = _FakeWindow()
        with patch(
            "vice.supplied_ui.main_window.WakeWordWorker", _FakeWakeWorker
        ):
            ViceMainWindow._start_wake_word_now(window)
            worker = window.wake_worker
            self.assertEqual(window.wake_btn.objectName(), "WakeStarting")
            self.assertIn("STARTING", window.wake_btn.text)

            ViceMainWindow._on_wakeword_status(
                window, "Wake-word listener reconnecting: Windows endpoint changed."
            )
            self.assertEqual(window.wake_btn.objectName(), "WakeReconnecting")

            worker.listening = True
            ViceMainWindow._on_wakeword_status(
                window, "Wake-word listener listening · say Hey VICE"
            )
            self.assertEqual(window.wake_btn.objectName(), "WakeOn")

            worker.running = False
            worker.listening = False
            ViceMainWindow._on_wakeword_status(
                window, "Wake-word listener is not listening after an endpoint failure."
            )
            self.assertEqual(window.wake_btn.objectName(), "WakeOff")

            worker.finished.emit()
            self.assertEqual(window.wake_btn.objectName(), "WakeOff")


    def test_live_conversation_setting_persists_and_creates_bounded_session(self):
        window = _FakeWindow()
        window._live_mode_enabled = False
        window._live_mode_active = False
        window._live_session = None
        window._live_session_idle_seconds = 25
        window.live_mode_status_lbl = _Label()
        window.live_mode_chk = type(
            "_CheckBox",
            (),
            {
                "blockSignals": lambda self, _blocked: None,
                "setChecked": lambda self, value: setattr(self, "checked", bool(value)),
            },
        )()

        with patch("vice.supplied_ui.main_window.load_config", return_value={"live_session_idle_seconds": 42}), patch(
            "vice.supplied_ui.main_window.save_config_updates"
        ) as save:
            ViceMainWindow._on_live_mode_toggled(window, True)

        self.assertTrue(window._live_mode_enabled)
        self.assertIsNotNone(window._live_session)
        self.assertEqual(window._live_session.idle_timeout_seconds, 42)
        self.assertEqual(window._live_session_idle_seconds, 42)
        save.assert_called_once_with({"live_mode_enabled": True})
        self.assertIn("Enabled", window.live_mode_status_lbl.text())

    def test_disabling_live_conversation_ends_active_session_and_restores_wake(self):
        window = _FakeWindow()
        window._live_mode_enabled = True
        window._live_mode_active = True
        window._live_session = object()
        window._live_session_idle_seconds = 25
        window.live_mode_status_lbl = _Label()
        ended = []
        window._end_live_session = lambda message, **kwargs: (
            ended.append((message, kwargs)),
            setattr(window, "_live_mode_active", False),
        )

        with patch("vice.supplied_ui.main_window.load_config", return_value={"live_session_idle_seconds": 25}), patch(
            "vice.supplied_ui.main_window.save_config_updates"
        ) as save:
            ViceMainWindow._on_live_mode_toggled(window, False)

        self.assertFalse(window._live_mode_enabled)
        self.assertIsNone(window._live_session)
        self.assertEqual(len(ended), 1)
        self.assertTrue(ended[0][1]["restore_wake"])
        save.assert_called_once_with({"live_mode_enabled": False})
        self.assertIn("Disabled", window.live_mode_status_lbl.text())

    def test_live_conversation_setting_reverts_checkbox_when_persistence_fails(self):
        class _CheckBox:
            def __init__(self):
                self.checked = True
                self.blocked = False

            def blockSignals(self, value):
                self.blocked = bool(value)

            def setChecked(self, value):
                self.checked = bool(value)

        window = _FakeWindow()
        window._live_mode_enabled = False
        window._live_mode_active = False
        window._live_session = None
        window._live_session_idle_seconds = 25
        window.live_mode_status_lbl = _Label()
        window.live_mode_chk = _CheckBox()

        with patch("vice.supplied_ui.main_window.load_config", return_value={"live_session_idle_seconds": 25}), patch(
            "vice.supplied_ui.main_window.save_config_updates", side_effect=OSError("disk unavailable")
        ):
            ViceMainWindow._on_live_mode_toggled(window, True)

        self.assertFalse(window._live_mode_enabled)
        self.assertFalse(window.live_mode_chk.checked)
        self.assertFalse(window.live_mode_chk.blocked)
        self.assertIn("could not be saved", window.statusBar().messages[-1])

    def test_live_mode_short_noise_does_not_dispatch(self):
        from vice.live_session import BalancedLiveSession

        window = _FakeWindow()
        session = BalancedLiveSession()
        generation = session.activate()
        self.assertTrue(session.listening(generation))
        window._live_mode_active = True
        window._live_session = session
        window._live_generation = generation

        ViceMainWindow._on_live_transcript(window, "um")

        self.assertEqual(window.commands, [])
        self.assertEqual(session.state, "LISTENING")

    def test_live_mode_natural_statement_dispatches_as_conversation(self):
        from vice.live_session import BalancedLiveSession

        window = _FakeWindow()
        session = BalancedLiveSession()
        generation = session.activate()
        self.assertTrue(session.listening(generation))
        window._live_mode_active = True
        window._live_session = session
        window._live_generation = generation
        window._recover_live_after_unstarted_request = lambda: None
        scheduled = []

        class _FakeTimer:
            @staticmethod
            def singleShot(_delay, _parent, callback):
                scheduled.append(callback)

        with patch("vice.supplied_ui.main_window.QTimer", _FakeTimer):
            ViceMainWindow._on_live_transcript(window, "I'm exhausted today")

        self.assertEqual(window.commands, ["I'm exhausted today"])
        self.assertEqual(session.state, "THINKING")
        self.assertEqual(len(scheduled), 1)

    def test_live_mode_short_social_turn_dispatches_through_existing_command_path(self):
        from vice.live_session import BalancedLiveSession

        window = _FakeWindow()
        session = BalancedLiveSession()
        generation = session.activate()
        self.assertTrue(session.listening(generation))
        window._live_mode_active = True
        window._live_session = session
        window._live_generation = generation
        window._recover_live_after_unstarted_request = lambda: None
        scheduled = []

        class _FakeTimer:
            @staticmethod
            def singleShot(_delay, _parent, callback):
                scheduled.append(callback)

        with patch("vice.supplied_ui.main_window.QTimer", _FakeTimer):
            ViceMainWindow._on_live_transcript(window, "thanks")

        self.assertEqual(window.commands, ["thanks"])
        self.assertEqual(session.state, "THINKING")
        self.assertEqual(len(scheduled), 1)

    def test_live_mode_direct_request_dispatches_through_existing_command_path(self):
        from vice.live_session import BalancedLiveSession

        window = _FakeWindow()
        session = BalancedLiveSession()
        generation = session.activate()
        self.assertTrue(session.listening(generation))
        window._live_mode_active = True
        window._live_session = session
        window._live_generation = generation
        window._recover_live_after_unstarted_request = lambda: None
        scheduled = []

        class _FakeTimer:
            @staticmethod
            def singleShot(_delay, _parent, callback):
                scheduled.append(callback)

        with patch("vice.supplied_ui.main_window.QTimer", _FakeTimer):
            ViceMainWindow._on_live_transcript(window, "open Notepad")

        self.assertEqual(window.commands, ["open Notepad"])
        self.assertEqual(session.state, "THINKING")
        self.assertEqual(len(scheduled), 1)

    def test_live_mode_follow_up_uses_context_from_previous_request(self):
        from vice.live_session import BalancedLiveSession

        window = _FakeWindow()
        session = BalancedLiveSession()
        generation = session.activate()
        self.assertTrue(session.listening(generation))
        window._live_mode_active = True
        window._live_session = session
        window._live_generation = generation
        window._recover_live_after_unstarted_request = lambda: None
        scheduled = []

        class _FakeTimer:
            @staticmethod
            def singleShot(_delay, _parent, callback):
                scheduled.append(callback)

        with patch("vice.supplied_ui.main_window.QTimer", _FakeTimer):
            ViceMainWindow._on_live_transcript(window, "open Notepad")
            self.assertTrue(session.listening(generation))
            ViceMainWindow._on_live_transcript(window, "close it")

        self.assertEqual(window.commands, ["open Notepad", "close it"])
        self.assertEqual(session.state, "THINKING")
        self.assertEqual(len(scheduled), 2)


    def test_live_recovery_resumes_capture_when_request_never_starts_inference(self):
        from vice.live_session import BalancedLiveSession

        window = _FakeWindow()
        session = BalancedLiveSession()
        generation = session.activate()
        self.assertTrue(session.listening(generation))
        self.assertTrue(session.begin_transcription(generation))
        intent = session.classify(generation, "open Notepad")
        self.assertTrue(session.begin_response(generation, intent))
        window._live_mode_active = True
        window._live_session = session
        window._live_generation = generation
        window.active_inference = None
        capture_starts = []
        window._start_next_live_capture = lambda: capture_starts.append("started")

        ViceMainWindow._recover_live_after_unstarted_request(window)

        self.assertEqual(session.state, "LISTENING")
        self.assertEqual(capture_starts, ["started"])

    def test_live_recovery_does_not_resume_capture_while_inference_is_running(self):
        from vice.live_session import BalancedLiveSession

        window = _FakeWindow()
        session = BalancedLiveSession()
        generation = session.activate()
        self.assertTrue(session.listening(generation))
        self.assertTrue(session.begin_transcription(generation))
        intent = session.classify(generation, "open Notepad")
        self.assertTrue(session.begin_response(generation, intent))
        window._live_mode_active = True
        window._live_session = session
        window._live_generation = generation
        window.active_inference = type(
            "_Inference", (), {"isRunning": lambda self: True}
        )()
        capture_starts = []
        window._start_next_live_capture = lambda: capture_starts.append("started")

        ViceMainWindow._recover_live_after_unstarted_request(window)

        self.assertEqual(session.state, "THINKING")
        self.assertEqual(capture_starts, [])


    def test_live_capture_reservation_waits_for_slow_microphone_handoff(self):
        window = _FakeWindow()
        window._live_mode_active = True
        window._live_session = type("_Session", (), {"state": "LISTENING"})()
        window._live_capture_pending = True
        window._pending_microphone_target = "voice"
        callbacks = []
        window._clear_live_capture_pending_if_started = (
            lambda: ViceMainWindow._clear_live_capture_pending_if_started(window)
        )

        class _FakeTimer:
            @staticmethod
            def singleShot(_delay, _parent, callback):
                callbacks.append(callback)

        with patch("vice.supplied_ui.main_window.QTimer", _FakeTimer):
            ViceMainWindow._clear_live_capture_pending_if_started(window)

        self.assertTrue(window._live_capture_pending)
        self.assertEqual(len(callbacks), 1)

        # Once the serialized handoff starts the worker, its reservation clears.
        worker = _FakeSpeechWorker()
        worker.running = True
        window.speech_worker = worker
        callbacks.pop(0)()
        self.assertFalse(window._live_capture_pending)

    def test_live_capture_retries_if_handoff_finishes_without_worker(self):
        window = _FakeWindow()
        window._live_mode_active = True
        window._live_session = type("_Session", (), {"state": "LISTENING"})()
        window._live_capture_pending = True
        window._pending_microphone_target = None
        callbacks = []
        retried = []
        window._start_next_live_capture = lambda: retried.append(True)

        class _FakeTimer:
            @staticmethod
            def singleShot(_delay, _parent, callback):
                callbacks.append(callback)

        with patch("vice.supplied_ui.main_window.QTimer", _FakeTimer):
            ViceMainWindow._clear_live_capture_pending_if_started(window)

        self.assertFalse(window._live_capture_pending)
        self.assertEqual(len(callbacks), 1)
        callbacks[0]()
        self.assertEqual(retried, [True])

    def test_ending_live_session_invalidates_pending_microphone_handoff(self):
        from vice.live_session import BalancedLiveSession

        window = _FakeWindow()
        session = BalancedLiveSession()
        generation = session.activate()
        self.assertTrue(session.listening(generation))
        window._live_mode_active = True
        window._live_session = session
        window._live_generation = generation
        window._live_idle_timer = type(
            "_Timer", (), {"stopped": False, "stop": lambda self: setattr(self, "stopped", True)}
        )()
        window._live_restore_wake = False
        window._live_capture_pending = True
        window._pending_microphone_target = "voice"
        cancellations = []

        def cancel_handoff():
            cancellations.append(True)
            window._pending_microphone_target = None

        window._cancel_microphone_handoff = cancel_handoff
        worker = _FakeSpeechWorker()
        worker.running = True
        window.speech_worker = worker

        ViceMainWindow._end_live_session(window, "Live Mode ended.")

        self.assertFalse(window._live_mode_active)
        self.assertFalse(window._live_capture_pending)
        self.assertEqual(window._pending_microphone_target, None)
        self.assertEqual(cancellations, [True])
        self.assertTrue(worker.cancelled)
        self.assertEqual(session.state, "STANDBY")
        self.assertTrue(window._live_idle_timer.stopped)
        self.assertFalse(window.mic_analyzer.active)


    def test_live_capture_error_ends_session_without_automatic_restart(self):
        from vice.live_session import BalancedLiveSession

        window = _FakeWindow()
        session = BalancedLiveSession()
        generation = session.activate()
        self.assertTrue(session.listening(generation))
        window._live_mode_active = True
        window._live_session = session
        window._live_generation = generation
        window._live_idle_timer = type(
            "_Timer", (), {"stop": lambda self: None}
        )()
        window._live_restore_wake = False
        window._live_capture_pending = False
        window._end_live_session = lambda message, **kwargs: (
            setattr(window, "_live_mode_active", False),
            session.sleep(generation),
            session.standby(),
            window.voice_status_lbl.setText(message),
        )
        window._notify_event = lambda *args: window.events.append(args)

        ViceMainWindow._on_speech_capture_error(window, "Microphone unavailable")

        self.assertFalse(window._live_mode_active)
        self.assertEqual(session.state, "STANDBY")
        self.assertIn("Microphone unavailable", window.voice_status_lbl.text())
        self.assertEqual(len(window.events), 1)
        self.assertIn("Microphone unavailable", window.events[0][1])

    def test_live_capture_completion_does_not_resume_after_session_is_ended(self):
        from vice.live_session import BalancedLiveSession

        window = _FakeWindow()
        session = BalancedLiveSession()
        generation = session.activate()
        self.assertTrue(session.listening(generation))
        window._live_mode_active = False
        window._live_session = session
        window._live_generation = generation
        callbacks = []
        fake_timer = type(
            "_FakeTimer", (),
            {"singleShot": staticmethod(
                lambda _delay, _parent, callback: callbacks.append(callback)
            )},
        )

        with patch("vice.supplied_ui.main_window.QTimer", fake_timer):
            ViceMainWindow._on_speech_capture_done(window)

        self.assertEqual(callbacks, [])
        self.assertEqual(session.state, "LISTENING")


    def test_tts_completion_resumes_live_session_after_speech_stops(self):
        window = _FakeWindow()

        class _Visibility:
            def __init__(self):
                self.visible = True

            def setVisible(self, value):
                self.visible = bool(value)

        window.mute_btn = _Visibility()
        window._live_mode_active = True
        resumed = []
        window._continue_live_session_after_response = lambda: resumed.append(True)

        ViceMainWindow._on_tts_finished(window)

        self.assertFalse(window.mute_btn.visible)
        self.assertEqual(window.voice_status_lbl.text(), "Ready · Click orb or speak a command")
        self.assertEqual(resumed, [True])



@unittest.skipUnless(HAS_SUPPLIED_UI, "PySide6 supplied desktop UI is optional")
class WakeAcknowledgementHandoffTests(unittest.TestCase):
    def test_wake_acknowledgement_is_spoken_before_followup_microphone_opens(self):
        from vice.wake_acknowledgements import INITIAL_GREETING, WakeAcknowledgementPicker

        callbacks = []
        microphone_starts = []
        spoken = []

        class _FakeTimer:
            @staticmethod
            def singleShot(_delay, _parent, callback):
                callbacks.append(callback)

        class _FakeTTS:
            def speak(self, text, rate=1.0):
                spoken.append((text, rate))

        class _FakeButton:
            def setEnabled(self, _enabled):
                pass

        class _FakeStatus:
            def setText(self, _text):
                pass

        window = type("WakeWindow", (), {})()
        window._wake_word_resume_requested = False
        window._wake_followup_pending = False
        window._wake_followup_generation = 0
        window._wake_followup_command = ""
        window._wake_ack_picker = WakeAcknowledgementPicker()
        window._microphone_handoff_generation = 4
        window.wake_worker = None
        window.wake_btn = _FakeButton()
        window.voice_status_lbl = _FakeStatus()
        window.tts = _FakeTTS()
        window.broker = _Broker()
        window._live_mode_enabled = False
        window._set_wake_button_state = lambda *_args, **_kwargs: None
        window._navigate = lambda _target: None
        window._toggle_voice_mic = lambda: microphone_starts.append(True)

        with patch("vice.supplied_ui.main_window.QTimer", _FakeTimer):
            ViceMainWindow._on_wakeword_detected(window, "")
            self.assertEqual(len(callbacks), 1)
            callbacks.pop(0)()  # microphone-release continuation

        self.assertEqual(spoken, [(INITIAL_GREETING, 1.0)])
        self.assertEqual(microphone_starts, [])
        self.assertTrue(window._wake_followup_pending)

        self.assertTrue(
            ViceMainWindow._complete_wake_followup(
                window, window._wake_followup_generation
            )
        )
        self.assertEqual(microphone_starts, [True])
        self.assertFalse(window._wake_followup_pending)
        self.assertFalse(
            ViceMainWindow._complete_wake_followup(
                window, window._wake_followup_generation
            )
        )
        self.assertEqual(microphone_starts, [True])


if __name__ == "__main__":
    unittest.main()
