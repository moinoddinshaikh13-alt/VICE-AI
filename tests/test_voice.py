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

    def test_incomplete_model_is_not_reported_ready(self):
        with tempfile.TemporaryDirectory() as root:
            with patch("importlib.util.find_spec", return_value=object()), patch.dict(
                "sys.modules", {"sounddevice": SimpleNamespace(query_devices=lambda kind: {"name": "Test"})}
            ):
                result = inspect_voice_setup(str(Path(root) / "empty-model"))
        self.assertFalse(result["listen"])
        self.assertFalse(result["wake_word"])
        model = next(item for item in result["checks"] if item["check"] == "Vosk model")
        self.assertFalse(model["ready"])


if __name__ == "__main__":
    unittest.main()
