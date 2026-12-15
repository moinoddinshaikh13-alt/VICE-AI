import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice import config


class ConfigMigrationTests(unittest.TestCase):
    def test_legacy_config_is_versioned_without_losing_custom_values(self):
        original = {
            "model": "qwen3:4b-instruct-2507-q4_K_M",
            "system_prompt": "my custom prompt",
            "voice_language": "hi",
            "voice_rate": 192,
            "vice_ui_personalization": {"style": "detailed", "instructions": "Use examples"},
            "private_extension": {"keep": True},
        }
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            path.write_text(json.dumps(original), encoding="utf-8")
            with patch.object(config, "CONFIG_PATH", path):
                loaded = config.load_config()
            stored = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(loaded["model"], original["model"])
        self.assertEqual(stored["config_schema_version"], config.CONFIG_SCHEMA_VERSION)
        for key, value in original.items():
            self.assertEqual(stored[key], value)

    def test_future_schema_is_rejected_without_modification(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            original = {"config_schema_version": config.CONFIG_SCHEMA_VERSION + 1, "custom": "keep"}
            path.write_text(json.dumps(original), encoding="utf-8")
            with patch.object(config, "CONFIG_PATH", path):
                with self.assertRaisesRegex(ValueError, "newer than this VICE build"):
                    config.load_config()
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), original)

    def test_settings_updates_preserve_schema_and_unknown_keys(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            path.write_text(json.dumps({"private_extension": 42}), encoding="utf-8")
            with patch.object(config, "CONFIG_PATH", path):
                saved = config.save_config_updates({"voice_rate": 188})
            self.assertEqual(saved["config_schema_version"], config.CONFIG_SCHEMA_VERSION)
            self.assertEqual(saved["private_extension"], 42)
            self.assertEqual(saved["voice_rate"], 188)

    def test_schema_version_cannot_be_overridden_by_settings(self):
        with self.assertRaisesRegex(ValueError, "managed by VICE"):
            config.save_config_updates({"config_schema_version": 0})


if __name__ == "__main__":
    unittest.main()
