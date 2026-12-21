import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from vice.voice import SpeechController


class SpeechControllerTests(unittest.TestCase):
    def test_long_assistant_response_is_not_silently_truncated_before_speech(self):
        controller = SpeechController(engine_mode="windows")
        response = "This is a complete spoken sentence. " * 180
        with patch.object(controller, "_ensure_worker"):
            controller.speak(response)
        queued_text, _finished = controller._queue.get_nowait()
        self.assertGreater(len(queued_text), 4000)
        self.assertIn("complete spoken sentence", queued_text)
        self.assertTrue(queued_text.endswith("."))

    def test_tts_worker_releases_completion_callback_when_both_engines_fail(self):
        from unittest.mock import Mock
        controller = SpeechController(engine_mode="windows")
        finished = Mock()
        controller._on_finished = finished

        def fail_windows_engine():
            controller._error = "Local speech output error: engine unavailable"

        with patch.object(controller, "_run_windows", side_effect=fail_windows_engine):
            controller._run()
        finished.assert_called_once_with()

    def test_tts_speaker_reports_engine_failure_and_releases_speaking_state(self):
        from vice.supplied_ui.voice_engine import TTSSpeaker

        with patch("vice.supplied_ui.voice_engine.load_config", return_value={}), \\
             patch("vice.supplied_ui.voice_engine.VoiceManager") as manager, \\
             patch("vice.supplied_ui.voice_engine.SpeechController") as controller_type:
            manager.return_value.voices_dir = Path("voices")
            controller = controller_type.return_value
            controller.error = "Local speech output error: private engine detail"
            speaker = TTSSpeaker()
        errors, finished = [], []
        speaker.speech_error.connect(errors.append)
        speaker.speaking_finished.connect(lambda: finished.append(True))
        speaker._speaking = True
        speaker._speech_generation = 7

        speaker._on_finished(7)

        self.assertFalse(speaker.is_speaking)
        self.assertEqual(finished, [True])
        self.assertEqual(
            errors,
            ["Voice output failed. Check the selected voice engine and its local dependencies."],
        )
        self.assertNotIn("private engine detail", errors[0])

    def test_missing_piper_model_falls_back_to_windows_engine(self):
        with tempfile.TemporaryDirectory() as root:
            controller = SpeechController(
                engine_mode="auto",
                piper_voice_id="en_US-amy-medium",
                piper_models_dir=root,
            )
            with patch.object(controller, "_run_windows") as windows:
                controller._run()
        windows.assert_called_once_with()

    def test_piper_synthesis_failure_requeues_text_for_windows_fallback(self):
        with tempfile.TemporaryDirectory() as root:
            controller = SpeechController(
                engine_mode="auto",
                piper_voice_id="en_US-amy-medium",
                piper_models_dir=root,
            )
            model = Path(root) / "en_US-amy-medium.onnx"
            config = Path(root) / "en_US-amy-medium.onnx.json"
            model.write_bytes(b"model")
            config.write_text("{}", encoding="utf-8")
            controller._queue.put("Fallback this utterance")

            class BrokenVoice:
                @staticmethod
                def load(_path):
                    return BrokenVoice()

                def synthesize_wav(self, *_args, **_kwargs):
                    raise RuntimeError("synthetic Piper failure")

            fake_piper = types.ModuleType("piper")
            fake_piper.PiperVoice = BrokenVoice
            fake_piper.SynthesisConfig = lambda **kwargs: kwargs
            fake_winsound = types.SimpleNamespace(
                SND_FILENAME=1, SND_ASYNC=2, SND_PURGE=4,
                PlaySound=lambda *_args, **_kwargs: None,
            )
            with patch.dict(sys.modules, {"piper": fake_piper, "winsound": fake_winsound}):
                with patch.object(controller, "_run_windows") as windows:
                    controller._run()
            windows.assert_called_once_with()
            self.assertEqual(controller._queue.get_nowait(), "Fallback this utterance")

    def test_windows_mode_does_not_attempt_piper(self):
        with tempfile.TemporaryDirectory() as root:
            controller = SpeechController(
                engine_mode="windows",
                piper_voice_id="en_US-amy-medium",
                piper_models_dir=root,
            )
            with patch.object(controller, "_run_piper") as piper, patch.object(
                controller, "_run_windows"
            ):
                controller._run()
        piper.assert_not_called()

    def test_update_settings_changes_voice_without_starting_worker(self):
        with tempfile.TemporaryDirectory() as root:
            controller = SpeechController(piper_models_dir=root)
            controller.update_settings(
                rate=190,
                voice_id="system-voice-1",
                engine_mode="windows",
                piper_voice_id="",
            )
        self.assertEqual(controller.rate, 190)
        self.assertEqual(controller.voice_id, "system-voice-1")
        self.assertEqual(controller.engine_mode, "windows")
        self.assertEqual(controller.piper_voice_id, "")
        controller.update_settings(style="calm")
        self.assertEqual(controller.style, "calm")
        controller.update_settings(style="unsupported-style")
        self.assertEqual(controller.style, "natural")

    def test_tts_response_adapter_sends_only_policy_filtered_text_to_sink(self):
        from vice.supplied_ui.voice_engine import TTSSpeaker

        with patch("vice.supplied_ui.voice_engine.load_config", return_value={}), \
             patch("vice.supplied_ui.voice_engine.VoiceManager") as manager, \
             patch("vice.supplied_ui.voice_engine.SpeechController"):
            manager.return_value.voices_dir = Path("voices")
            speaker = TTSSpeaker()
        with patch.object(speaker, "speak") as sink:
            spoken = speaker.speak_response(
                "Internal inventory and execution details.",
                1.1,
                action_note="APP_LAUNCH:Notepad",
                user_request="Open Notepad",
            )
        self.assertTrue(spoken)
        sink.assert_called_once_with("Opening Notepad.", 1.1)


    def test_tts_response_adapter_preserves_complex_ambiguous_and_failed_results(self):
        from vice.supplied_ui.voice_engine import TTSSpeaker

        with patch("vice.supplied_ui.voice_engine.load_config", return_value={}), \
             patch("vice.supplied_ui.voice_engine.VoiceManager") as manager, \
             patch("vice.supplied_ui.voice_engine.SpeechController"):
            manager.return_value.voices_dir = Path("voices")
            speaker = TTSSpeaker()

        responses = [
            "The workflow completed 2 of 3 steps. I couldn't close the editor; the remaining steps were not run.",
            "I couldn't find a unique matching application. Name the exact displayed name.",
            "VICE could not complete the requested action. Completion has not been confirmed; inspect the target before retrying.",
        ]
        with patch.object(speaker, "speak") as sink:
            for response in responses:
                self.assertTrue(speaker.speak_response(response, 1.0))
        self.assertEqual(
            [call.args[0] for call in sink.call_args_list],
            responses,
        )

    def test_tts_response_adapter_preserves_high_risk_approval_prompt(self):
        import json
        from vice.supplied_ui.voice_engine import TTSSpeaker

        plan = [{
            "operation": "recycle_file",
            "target": "old.zip",
            "preview": "Move old.zip to the Recycle Bin",
            "action_id": "private-approval-id",
        }]
        with patch("vice.supplied_ui.voice_engine.load_config", return_value={}), \
             patch("vice.supplied_ui.voice_engine.VoiceManager") as manager, \
             patch("vice.supplied_ui.voice_engine.SpeechController"):
            manager.return_value.voices_dir = Path("voices")
            speaker = TTSSpeaker()
        with patch.object(speaker, "speak") as sink:
            spoken = speaker.speak_response(
                "I'll handle that now.",
                action_note="TASK_PLAN:" + json.dumps(plan),
                user_request="Move old.zip to the Recycle Bin",
            )
        self.assertTrue(spoken)
        args = sink.call_args.args
        self.assertIn("needs your approval", args[0])
        self.assertIn("Move old.zip to the Recycle Bin", args[0])
        self.assertNotIn("private-approval-id", args[0])

    def test_tts_response_adapter_does_not_send_internal_executor_markers(self):
        from vice.supplied_ui.voice_engine import TTSSpeaker

        with patch("vice.supplied_ui.voice_engine.load_config", return_value={}), \
             patch("vice.supplied_ui.voice_engine.VoiceManager") as manager, \
             patch("vice.supplied_ui.voice_engine.SpeechController"):
            manager.return_value.voices_dir = Path("voices")
            speaker = TTSSpeaker()
        with patch.object(speaker, "speak") as sink:
            spoken = speaker.speak_response(" \t\x1eVICE_STEP_1\x1eprivate log")
        self.assertFalse(spoken)
        sink.assert_not_called()



    def test_stop_invalidates_stale_tts_completion_and_emits_finished_once(self):
        from vice.supplied_ui.voice_engine import TTSSpeaker

        with patch("vice.supplied_ui.voice_engine.load_config", return_value={}), \
             patch("vice.supplied_ui.voice_engine.VoiceManager") as manager, \
             patch("vice.supplied_ui.voice_engine.SpeechController") as controller_type:
            manager.return_value.voices_dir = Path("voices")
            controller = controller_type.return_value
            speaker = TTSSpeaker()

        finished = []
        speaker.speaking_finished.connect(lambda: finished.append("finished"))
        with speaker._lock:
            speaker._speaking = True
            speaker._speech_generation = 4

        speaker.stop()
        self.assertFalse(speaker.is_speaking)
        self.assertEqual(finished, ["finished"])
        speaker._on_finished(4)
        self.assertEqual(finished, ["finished"])
        controller.stop.assert_called_once()


    def test_replacing_tts_utterance_invalidates_previous_completion(self):
        from vice.supplied_ui.voice_engine import TTSSpeaker

        with patch("vice.supplied_ui.voice_engine.load_config", return_value={}), \
             patch("vice.supplied_ui.voice_engine.VoiceManager") as manager, \
             patch("vice.supplied_ui.voice_engine.SpeechController") as controller_type:
            manager.return_value.voices_dir = Path("voices")
            controller = controller_type.return_value
            speaker = TTSSpeaker()

        finished = []
        speaker.speaking_finished.connect(lambda: finished.append("finished"))
        speaker.speak("first response")
        first_generation = speaker._speech_generation
        speaker.speak("replacement response")
        second_generation = speaker._speech_generation

        self.assertGreater(second_generation, first_generation)
        self.assertTrue(speaker.is_speaking)
        speaker._on_finished(first_generation)
        self.assertTrue(speaker.is_speaking)
        self.assertEqual(finished, [])
        controller.stop.assert_called_once()


if __name__ == "__main__":
    unittest.main()
