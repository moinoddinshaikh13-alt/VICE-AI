import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from vice.voice_manager import PIPER_VOICES, VOICE_SAMPLE_TEXTS, VoiceManager, parse_voice_command


class VoiceManagerTests(unittest.TestCase):
    def test_catalogue_reports_uninstalled_piper_voices(self):
        with tempfile.TemporaryDirectory() as root:
            manager = VoiceManager(root)
            profiles = manager.catalogue()
        piper = [item for item in profiles if item["engine"] == "piper"]
        self.assertEqual(len(piper), len(PIPER_VOICES))
        self.assertTrue(all(not item["installed"] for item in piper))

    def test_piper_voice_requires_both_model_and_config(self):
        with tempfile.TemporaryDirectory() as root:
            manager = VoiceManager(root)
            model, config = manager.piper_paths("en_US-amy-medium")
            model.write_bytes(b"model")
            self.assertFalse(manager.is_piper_voice_installed("en_US-amy-medium"))
            config.write_text("{}", encoding="utf-8")
            self.assertTrue(manager.is_piper_voice_installed("en_US-amy-medium"))

    def test_unknown_voice_cannot_be_installed_or_used_as_path(self):
        with tempfile.TemporaryDirectory() as root:
            manager = VoiceManager(root)
            with self.assertRaises(ValueError):
                manager.piper_paths("../../arbitrary")
            with self.assertRaises(ValueError):
                manager.resolve_selection("piper:../../arbitrary")

    def test_install_voice_uses_argument_list_and_verifies_files(self):
        with tempfile.TemporaryDirectory() as root:
            manager = VoiceManager(root)
            def runner(command, **kwargs):
                self.assertIsInstance(command, list)
                self.assertNotIn("shell", kwargs)
                model, config = manager.piper_paths("en_US-amy-medium")
                model.write_bytes(b"model")
                config.write_text("{}", encoding="utf-8")
                return SimpleNamespace(returncode=0, stdout="", stderr="")
            with patch.object(manager, "piper_runtime_available", return_value=True):
                result = manager.install_voice("en_US-amy-medium", runner=runner)
            self.assertTrue(result.is_file())

    def test_failed_install_does_not_report_success(self):
        with tempfile.TemporaryDirectory() as root:
            manager = VoiceManager(root)
            with patch.object(manager, "piper_runtime_available", return_value=True):
                with self.assertRaises(RuntimeError):
                    manager.install_voice(
                        "en_US-amy-medium",
                        runner=lambda *_args, **_kwargs: SimpleNamespace(returncode=1),
                    )

    def test_piper_voice_selection_requires_optional_runtime(self):
        with tempfile.TemporaryDirectory() as root:
            manager = VoiceManager(root)
            model, config = manager.piper_paths("en_US-amy-medium")
            model.write_bytes(b"model")
            config.write_text("{}", encoding="utf-8")
            with patch.object(manager, "piper_runtime_available", return_value=False):
                with self.assertRaises(RuntimeError):
                    manager.resolve_selection("piper:en_US-amy-medium")

    def test_installed_piper_profile_resolves_to_piper_engine(self):
        with tempfile.TemporaryDirectory() as root:
            manager = VoiceManager(root)
            model, config = manager.piper_paths("en_US-amy-medium")
            model.write_bytes(b"model")
            config.write_text("{}", encoding="utf-8")
            with patch.object(manager, "piper_runtime_available", return_value=True):
                selected = manager.resolve_selection("piper:en_US-amy-medium")
        self.assertEqual(selected["piper_voice_id"], "en_US-amy-medium")
        self.assertEqual(selected["voice_engine"], "auto")


    def test_spoken_voice_commands_are_explicit_and_bounded(self):
        self.assertEqual(parse_voice_command("VICE, use a female voice"), {"action": "select", "query": "female"})
        self.assertEqual(parse_voice_command("change your voice to Alan"), {"action": "select", "query": "Alan"})
        self.assertEqual(parse_voice_command("speak a little slower"), {"action": "rate_delta", "delta": -20})
        self.assertEqual(parse_voice_command("set speaking speed to 190"), {"action": "rate", "rate": 190})
        self.assertEqual(parse_voice_command("restore the default voice"), {"action": "default"})
        self.assertEqual(parse_voice_command("switch to quick mode"), {"action": "response_mode", "mode": "quick"})
        self.assertEqual(parse_voice_command("enable think mode"), {"action": "response_mode", "mode": "think"})
        self.assertEqual(parse_voice_command("use an Indian accent"), {"action": "select", "query": "indian accent"})
        self.assertEqual(parse_voice_command("speak in a calm style"), {"action": "style", "style": "calm"})
        self.assertEqual(parse_voice_command("use a friendly style"), {"action": "style", "style": "friendly"})
        self.assertEqual(parse_voice_command("speak in Marathi"), {"action": "language", "language": "marathi"})
        self.assertEqual(parse_voice_command("use a Telugu voice"), {"action": "language", "language": "telugu"})
        self.assertIsNone(parse_voice_command("Tell me about voice recognition systems."))
        self.assertIsNone(parse_voice_command("Can you tell me to use a female voice?"))
        self.assertEqual(parse_voice_command("open VICE settings"), {"action": "open_settings"})
        self.assertEqual(parse_voice_command("VICE, open settings"), {"action": "open_settings"})
        self.assertIsNone(parse_voice_command("open settings"))

    def test_indian_english_is_not_misrepresented_as_hindi(self):
        with tempfile.TemporaryDirectory() as root:
            manager = VoiceManager(root)
            with patch.object(manager, "_windows_voices", return_value=[]):
                self.assertIsNone(manager.find_profile("Indian accent"))
                hindi = manager.find_profile("Hindi")
        self.assertEqual(hindi["language"], "Hindi")

    def test_indian_language_aliases_resolve_to_the_correct_language(self):
        with tempfile.TemporaryDirectory() as root:
            manager = VoiceManager(root)
            marathi = manager.find_profile("Marathi")
            malayalam = manager.find_profile("Malayalam")
            telugu = manager.find_profile("Telugu")
        self.assertEqual(marathi["language"], "Marathi")
        self.assertEqual(malayalam["language"], "Malayalam")
        self.assertEqual(telugu["language"], "Telugu")

    def test_preview_samples_match_selected_indian_language(self):
        self.assertIn("नमस्ते", VOICE_SAMPLE_TEXTS["Hindi"])
        self.assertIn("നമസ്കാരം", VOICE_SAMPLE_TEXTS["Malayalam"])
        self.assertIn("नमस्कार", VOICE_SAMPLE_TEXTS["Marathi"])
        self.assertIn("నమస్కారం", VOICE_SAMPLE_TEXTS["Telugu"])

    def test_voice_catalogue_metadata_distinguishes_indian_hindi(self):
        with tempfile.TemporaryDirectory() as root:
            manager = VoiceManager(root)
            profile = next(item for item in manager.catalogue() if item["id"] == "piper:hi_IN-priyamvada-medium")
        self.assertEqual(profile["language"], "Hindi")
        self.assertEqual(profile["accent"], "Indian")


if __name__ == "__main__":
    unittest.main()
