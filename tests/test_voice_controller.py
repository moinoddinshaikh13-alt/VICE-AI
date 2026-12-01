import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice.voice import SpeechController


class SpeechControllerTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
