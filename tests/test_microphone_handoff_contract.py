from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class MicrophoneHandoffContractTests(unittest.TestCase):
    def test_all_capture_entry_points_use_one_exclusive_coordinator(self):
        voice = (ROOT / "vice/voice.py").read_text(encoding="utf-8")
        wake = (ROOT / "vice/wakeword.py").read_text(encoding="utf-8")
        window = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        coordinator = (ROOT / "vice/microphone_capture.py").read_text(encoding="utf-8")

        self.assertIn('acquire_microphone_capture(\n            "speech-capture"', voice)
        self.assertIn('acquire_microphone_capture(\n                    "wake-word"', wake)
        self.assertIn('self._request_microphone_handoff("voice")', window)
        self.assertIn('self._request_microphone_handoff("chat")', window)
        self.assertIn('self._request_microphone_handoff("wake")', window)
        self.assertIn("self._cancel_microphone_handoff()", window)
        capture_worker = window_engine = (ROOT / "vice/supplied_ui/voice_engine.py").read_text(encoding="utf-8")
        speech_worker = capture_worker.split("class SpeechCaptureWorker", 1)[1].split(
            "class WakeWordWorker", 1
        )[0]
        self.assertIn("on_stream_ready=self._on_stream_ready", speech_worker)
        self.assertIn("on_stream_reconnecting=self._on_stream_reconnecting", speech_worker)
        self.assertIn("self.listening_started.emit(self)", speech_worker)
        self.assertNotIn('_lifecycle_transition("LISTENING")\n            text = listen_once', speech_worker)
        self.assertIn('if get_voice_lifecycle().state != "ERROR":', speech_worker)
        self.assertIn("threading.Lock()", coordinator)
        self.assertIn("cancel_event", coordinator)
        self.assertIn("release_microphone_capture", voice)
        self.assertIn("release_microphone_capture", wake)

    def test_microphone_handoff_interrupts_tts_before_waiting_for_capture(self):
        window = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        handoff = window.split("    def _request_microphone_handoff(", 1)[1].split(
            "    def _toggle_voice_mic(", 1
        )[0]
        self.assertIn('target in {"voice", "chat", "wake"}', handoff)
        self.assertIn("self.tts.is_speaking", handoff)
        self.assertIn("self.tts.stop()", handoff)
        self.assertLess(handoff.index("self.tts.stop()"), handoff.index("self._microphone_handoff_generation += 1"))

    def test_wake_worker_finished_always_reenables_toggle_after_manual_stop(self):
        window = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        handler = window.split("    def _on_wakeword_worker_finished(", 1)[1].split(
            "    def _request_wake_word_stop(", 1
        )[0]
        self.assertIn("if self.wake_worker is worker:", handler)
        self.assertIn("self.wake_worker = None", handler)
        self.assertIn("self.wake_btn.setEnabled(True)", handler)

    def test_reconnecting_wake_status_is_not_misreported_as_a_failure(self):
        engine = (ROOT / "vice/supplied_ui/voice_engine.py").read_text(encoding="utf-8")
        window = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        self.assertIn("Wake-word listener reconnecting:", engine)
        self.assertIn('self.status_error.emit("Wake-word listener listening · say Hey VICE")', engine)
        self.assertIn('if worker_status.get("listening") or state == "LISTENING":', window)
        self.assertIn('"announced": False', engine)
        self.assertIn('"stream_open_announced": False', engine)
        self.assertIn("if reconnect_state[\"announced\"]:", engine)
        self.assertIn('reconnect_state["announced"] = False', engine)
        status_handler = window.split("    def _on_wakeword_status(", 1)[1].split(
            "    @Slot()", 1
        )[0]
        self.assertIn('elif "reconnect" in normalized or state in {"RECOVERING", "INTERRUPTED"}:', status_handler)
        self.assertIn('self._notify_event("Wake-word listener reconnecting"', status_handler)


if __name__ == "__main__":
    unittest.main()
