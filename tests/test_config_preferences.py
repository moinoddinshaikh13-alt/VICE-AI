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
            path.write_text(json.dumps({"model": "qwen3:4b", "voice_rate": 175}), encoding="utf-8")
            with patch.object(config, "CONFIG_PATH", path):
                result = config.save_config_updates({"voice_rate": 190, "voice_engine": "windows"})
            stored = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(result["model"], "qwen3:4b")
        self.assertEqual(stored["voice_rate"], 190)
        self.assertEqual(stored["voice_engine"], "windows")

    def test_concurrent_updates_preserve_each_others_keys(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "config.json"
            path.write_text(json.dumps({"model": "qwen3:4b"}), encoding="utf-8")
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
        self.assertEqual(stored["model"], "qwen3:4b")
        self.assertEqual(stored["voice_rate"], 190)
        self.assertEqual(stored["asr_language"], "hi")

    def test_example_config_separates_asr_and_spoken_reply_language(self):
        example = Path(__file__).resolve().parents[1] / "config.example.json"
        values = json.loads(example.read_text(encoding="utf-8"))
        self.assertEqual(values["asr_language"], "auto")
        self.assertEqual(values["voice_language"], "auto")
        self.assertEqual(
            values["search_roots"],
            [
                "%USERPROFILE%\\Documents",
                "%USERPROFILE%\\Desktop",
                "%USERPROFILE%\\Downloads",
                "%USERPROFILE%\\Pictures",
            ],
        )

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
                "model": "qwen3:4b",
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
