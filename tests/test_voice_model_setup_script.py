from pathlib import Path
import unittest


class VoiceModelSetupScriptTests(unittest.TestCase):
    def test_setup_repairs_incomplete_model_and_validates_required_files(self):
        script = (Path(__file__).resolve().parents[1] / "setup_voice_model.bat").read_text(
            encoding="utf-8"
        )
        self.assertIn(r"am\final.mdl", script)
        self.assertIn(r"conf\model.conf", script)
        self.assertIn(r"graph\Gr.fst", script)
        self.assertIn(r"graph\HCLr.fst", script)
        self.assertNotIn(r"graph\words.txt", script)
        self.assertIn('rmdir /s /q "%MODEL_DIR%"', script)
        self.assertIn("Invoke-WebRequest", script)
        self.assertIn("Expand-Archive", script)


if __name__ == "__main__":
    unittest.main()
