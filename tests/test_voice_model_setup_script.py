from pathlib import Path
import unittest


class VoiceModelSetupScriptTests(unittest.TestCase):
    def test_setup_installs_and_validates_sherpa_wakeword_and_vad_models(self):
        script = (Path(__file__).resolve().parents[1] / "setup_voice_model.bat").read_text(
            encoding="utf-8"
        )
        self.assertIn("setup_wakeword_model.py", script)
        self.assertIn("setup_vad_model.py", script)
        self.assertIn("Sherpa-ONNX CPU wake-word detector", script)
        self.assertIn("VOICE_DIR", script)
        self.assertNotIn("vosk-model-small", script)
        self.assertNotIn(r"am\final.mdl", script)
        self.assertNotIn(r"graph\Gr.fst", script)


if __name__ == "__main__":
    unittest.main()
