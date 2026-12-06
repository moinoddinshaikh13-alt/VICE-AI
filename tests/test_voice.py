import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from vice.voice import inspect_voice_setup


class VoiceReadinessTests(unittest.TestCase):
    def _model(self, root):
        model = Path(root) / "vosk-model"
        (model / "am").mkdir(parents=True)
        (model / "conf").mkdir(parents=True)
        (model / "am" / "final.mdl").write_bytes(b"model")
        (model / "conf" / "model.conf").write_text("sample-frequency=16000", encoding="utf-8")
        return model

    def test_all_voice_components_and_audio_devices_ready(self):
        fake_audio = SimpleNamespace(
            query_devices=lambda kind: {"name": "Test " + kind}
        )
        with tempfile.TemporaryDirectory() as root:
            model = self._model(root)
            with patch("importlib.util.find_spec", return_value=object()), patch.dict(
                "sys.modules", {"sounddevice": fake_audio}
            ):
                result = inspect_voice_setup(str(model))
        self.assertTrue(result["listen"])
        self.assertTrue(result["wake_word"])
        self.assertTrue(result["speak"])
        self.assertTrue(all(item["ready"] for item in result["checks"]))

    def test_missing_optional_packages_are_reported_without_crashing(self):
        with tempfile.TemporaryDirectory() as root:
            with patch("importlib.util.find_spec", return_value=None):
                result = inspect_voice_setup(str(Path(root) / "missing"))
        self.assertFalse(result["listen"])
        self.assertFalse(result["wake_word"])
        self.assertFalse(result["speak"])
        self.assertTrue(any("Missing package" in item["detail"] for item in result["checks"]))

    def test_missing_default_microphone_is_reported(self):
        fake_audio = SimpleNamespace(query_devices=lambda kind: (_ for _ in ()).throw(RuntimeError("no device")))
        with tempfile.TemporaryDirectory() as root:
            model = self._model(root)
            with patch("importlib.util.find_spec", return_value=object()), patch.dict(
                "sys.modules", {"sounddevice": fake_audio}
            ):
                result = inspect_voice_setup(str(model))
        self.assertFalse(result["listen"])
        self.assertFalse(result["wake_word"])
        self.assertTrue(result["speak"])
        microphone = next(item for item in result["checks"] if item["check"] == "Microphone device")
        self.assertIn("no device", microphone["detail"])

    def test_listen_once_prefers_faster_whisper_when_available(self):
        from array import array
        from vice.voice import listen_once

        class FakeStream:
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def read(self, _size):
                if not hasattr(self, "frames"):
                    self.frames = iter(
                        [array("h", [0] * 480) for _ in range(5)]
                        + [array("h", [1200] * 480) for _ in range(10)]
                        + [array("h", [0] * 480) for _ in range(40)]
                    )
                try:
                    return next(self.frames), False
                except StopIteration:
                    return array("h", [0] * 480), False

        fake_audio = SimpleNamespace(InputStream=lambda **_kwargs: FakeStream())
        with patch.dict("sys.modules", {
            "sounddevice": fake_audio,
            "faster_whisper": SimpleNamespace(),
        }), patch("vice.voice._transcribe_with_faster_whisper", return_value="open notepad") as transcribe:
            result = listen_once("unused-vosk-model", seconds=3, engine="auto")
        self.assertEqual(result, "open notepad")
        transcribe.assert_called_once()

    def test_faster_whisper_does_not_require_a_vosk_model_for_listening(self):
        fake_audio = SimpleNamespace(query_devices=lambda kind: {"name": "Test " + kind})
        def fake_spec(module):
            return None if module == "vosk" else object()
        with tempfile.TemporaryDirectory() as root:
            with patch("importlib.util.find_spec", side_effect=fake_spec), patch.dict(
                "sys.modules", {"sounddevice": fake_audio}
            ):
                result = inspect_voice_setup(str(Path(root) / "missing-vosk-model"))
        self.assertTrue(result["listen"])
        self.assertFalse(result["wake_word"])

    def test_incomplete_vosk_model_disables_wake_word_but_not_faster_whisper(self):
        with tempfile.TemporaryDirectory() as root:
            with patch("importlib.util.find_spec", return_value=object()), patch.dict(
                "sys.modules", {"sounddevice": SimpleNamespace(query_devices=lambda kind: {"name": "Test"})}
            ):
                result = inspect_voice_setup(str(Path(root) / "empty-model"))
        # Faster-Whisper is available in this mocked setup, so push-to-talk
        # remains ready even though the separate Vosk wake-word model is absent.
        self.assertTrue(result["listen"])
        self.assertFalse(result["wake_word"])
        model = next(item for item in result["checks"] if item["check"] == "Vosk model")
        self.assertFalse(model["ready"])


if __name__ == "__main__":
    unittest.main()
