import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice import config


class ConfigPreferenceTests(unittest.TestCase):
    def test_save_config_updates_preserves_other_settings(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "config.json"
            path.write_text(json.dumps({"model": "qwen3:4b", "voice_rate": 175}), encoding="utf-8")
            with patch.object(config, "CONFIG_PATH", path):
                result = config.save_config_updates({"voice_rate": 190, "voice_engine": "windows"})
            stored = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(result["model"], "qwen3:4b")
        self.assertEqual(stored["voice_rate"], 190)
        self.assertEqual(stored["voice_engine"], "windows")

    def test_example_config_separates_asr_and_spoken_reply_language(self):
        example = Path(__file__).resolve().parents[1] / "config.example.json"
        values = json.loads(example.read_text(encoding="utf-8"))
        self.assertEqual(values["asr_language"], "auto")
        self.assertEqual(values["voice_language"], "auto")

    def test_empty_update_is_rejected(self):
        with self.assertRaises(ValueError):
            config.save_config_updates({})


if __name__ == "__main__":
    unittest.main()
