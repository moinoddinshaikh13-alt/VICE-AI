import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from vice import config


class ConfigPreferenceTests(unittest.TestCase):
    def test_save_config_updates_preserves_other_settings(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "config.json"
            path.write_text(json.dumps({"model": "custom-local-model:latest", "voice_rate": 175}), encoding="utf-8")
            with patch.object(config, "CONFIG_PATH", path):
                result = config.save_config_updates({"voice_rate": 190, "voice_engine": "windows"})
            stored = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(result["model"], "custom-local-model:latest")
        self.assertEqual(stored["voice_rate"], 190)
        self.assertEqual(stored["voice_engine"], "windows")

    def test_concurrent_updates_preserve_each_others_keys(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "config.json"
            path.write_text(json.dumps({"model": "custom-local-model:latest"}), encoding="utf-8")
            barrier = threading.Barrier(3)
            errors = []

            def update(values):
                try:
                    barrier.wait()
                    config.save_config_updates(values)
                except Exception as exc:
                    errors.append(exc)

            with patch.object(config, "CONFIG_PATH", path):
                threads = [
                    threading.Thread(target=update, args=({"voice_rate": 190},)),
                    threading.Thread(target=update, args=({"asr_language": "hi"},)),
                ]
                for thread in threads:
                    thread.start()
                barrier.wait()
                for thread in threads:
                    thread.join(timeout=3)
                stored = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(errors, [])
        self.assertEqual(stored["model"], "custom-local-model:latest")
        self.assertEqual(stored["voice_rate"], 190)
        self.assertEqual(stored["asr_language"], "hi")

    def test_example_config_separates_asr_and_spoken_reply_language(self):
        example = Path(__file__).resolve().parents[1] / "config.example.json"
        values = json.loads(example.read_text(encoding="utf-8"))
        self.assertEqual(values["model"], "qwen3.5:4b")
        self.assertEqual(values["fast_model"], "qwen3.5:4b")
        self.assertEqual(values["reasoning_model"], "qwen3.5:4b")
        self.assertEqual(values["fallback_model"], "qwen3:4b-instruct-2507-q4_K_M")
        self.assertEqual(values["config_schema_version"], 6)
        self.assertEqual(values["asr_language"], "auto")
        self.assertEqual(values["voice_language"], "auto")

    def test_legacy_shipped_model_defaults_migrate_to_qwen35_with_instruct_fallback(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "config.json"
            path.write_text(json.dumps({
                "config_schema_version": 1,
                "model": "qwen3:4b",
                "fast_model": "qwen3:4b-instruct-2507-q4_K_M",
                "reasoning_model": "qwen3:4b",
                "voice_rate": 175,
            }), encoding="utf-8")
            with patch.object(config, "CONFIG_PATH", path):
                first = config.load_config()
                stored_after_first_load = json.loads(path.read_text(encoding="utf-8"))
                second = config.load_config()
                stored_after_second_load = json.loads(path.read_text(encoding="utf-8"))
        selected = "qwen3.5:4b"
        fallback = "qwen3:4b-instruct-2507-q4_K_M"
        for key in ("model", "fast_model", "reasoning_model"):
            self.assertEqual(first[key], selected)
            self.assertEqual(second[key], selected)
            self.assertEqual(stored_after_first_load[key], selected)
            self.assertEqual(stored_after_second_load[key], selected)
        self.assertEqual(first["fallback_model"], fallback)
        self.assertEqual(second["fallback_model"], fallback)
        self.assertEqual(stored_after_first_load["fallback_model"], fallback)
        self.assertEqual(stored_after_second_load["fallback_model"], fallback)
        self.assertEqual(stored_after_first_load["config_schema_version"], 6)
        self.assertEqual(stored_after_first_load["voice_rate"], 175)

    def test_model_migration_preserves_custom_model_selections(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "config.json"
            path.write_text(json.dumps({
                "config_schema_version": 1,
                "model": "my-custom-model:latest",
                "fast_model": "qwen3:4b",
                "reasoning_model": "another-custom-model:latest",
            }), encoding="utf-8")
            with patch.object(config, "CONFIG_PATH", path):
                loaded = config.load_config()
        self.assertEqual(loaded["model"], "my-custom-model:latest")
        self.assertEqual(loaded["fast_model"], "qwen3.5:4b")
        self.assertEqual(loaded["reasoning_model"], "another-custom-model:latest")

    def test_empty_update_is_rejected(self):
        with self.assertRaises(ValueError):
            config.save_config_updates({})


    def test_legacy_documents_only_default_expands_to_existing_user_known_folders(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            folders = {name: base / name.title() for name in ("documents", "desktop", "downloads", "pictures")}
            for folder in folders.values():
                folder.mkdir()
            path = base / "config.json"
            path.write_text(json.dumps({
                "search_roots": [str(folders["documents"])],
                "model": "custom-local-model:latest",
            }), encoding="utf-8")
            with patch.object(config, "CONFIG_PATH", path), patch(
                "pathlib.Path.home", return_value=base
            ), patch(
                "vice.windows_paths.get_known_folder_path",
                side_effect=lambda name: folders[name],
            ):
                loaded = config.load_config()
        self.assertEqual(
            set(loaded["search_roots"]),
            {str(folder.resolve()) for folder in folders.values()},
        )

    def test_custom_search_roots_are_not_broadened(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            custom = base / "private-project"
            custom.mkdir()
            path = base / "config.json"
            path.write_text(json.dumps({"search_roots": [str(custom)]}), encoding="utf-8")
            with patch.object(config, "CONFIG_PATH", path), patch(
                "vice.windows_paths.get_known_folder_path"
            ) as known_folder:
                loaded = config.load_config()
        self.assertEqual(loaded["search_roots"], [str(custom)])
        known_folder.assert_not_called()


    def test_configured_desktop_alias_uses_redirected_known_folder(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            conventional = base / "Desktop"
            conventional.mkdir()
            redirected = base / "OneDrive" / "Desktop"
            redirected.mkdir(parents=True)
            path = base / "config.json"
            path.write_text(json.dumps({"search_roots": [str(conventional)]}), encoding="utf-8")
            with patch.object(config, "CONFIG_PATH", path), patch(
                "pathlib.Path.home", return_value=base
            ), patch(
                "vice.windows_paths.get_known_folder_path",
                return_value=redirected,
            ):
                loaded = config.load_config()
        self.assertEqual(loaded["search_roots"], [str(redirected)])


if __name__ == "__main__":
    unittest.main()
