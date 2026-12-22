import importlib.util
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "voice_acceptance.py"
SPEC = importlib.util.spec_from_file_location("vice_voice_acceptance", SCRIPT)
voice_acceptance = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(voice_acceptance)


class VoiceAcceptanceMetricsTests(unittest.TestCase):
    def test_word_error_rate_is_zero_for_case_and_punctuation_only_differences(self):
        self.assertEqual(
            voice_acceptance.word_error_rate("Open Chrome", "open chrome."),
            0.0,
        )

    def test_word_error_rate_counts_substitutions_and_deletions(self):
        self.assertAlmostEqual(
            voice_acceptance.word_error_rate("open chrome now", "open browser"),
            2 / 3,
        )

    def test_character_error_rate_uses_normalised_text(self):
        self.assertAlmostEqual(
            voice_acceptance.character_error_rate("hello", "hallo!"),
            1 / 5,
        )

    def test_unicode_word_and_character_metrics_support_hindi(self):
        reference = "वीसी open chrome"
        self.assertEqual(
            voice_acceptance.word_error_rate(reference, "वीसी open chrome"),
            0.0,
        )
        self.assertEqual(
            voice_acceptance.character_error_rate("नमस्ते", "नमस्ते"),
            0.0,
        )

    def test_hindi_combining_marks_are_preserved_in_error_metrics(self):
        # Devanagari virama and vowel signs are Unicode combining marks.
        self.assertGreater(
            voice_acceptance.character_error_rate("नमस्ते", "नमसत"),
            0.0,
        )
        self.assertEqual(
            voice_acceptance.word_error_rate("नमस्ते", "नमसत"),
            1.0,
        )

    def test_unicode_normalization_handles_canonically_equivalent_text(self):
        composed = "क़"
        decomposed = "क\u093c"
        self.assertEqual(
            voice_acceptance.character_error_rate(composed, decomposed),
            0.0,
        )

    def test_empty_reference_disables_error_rate(self):
        self.assertIsNone(voice_acceptance.word_error_rate("", "some transcript"))
        self.assertIsNone(voice_acceptance.character_error_rate("", "some transcript"))

    def test_cli_rejects_invalid_recording_duration_before_audio_access(self):
        with self.assertRaises(SystemExit):
            voice_acceptance.main(["--duration", "0"])

    def test_parakeet_rejects_unsupported_language_before_microphone_access(self):
        args = SimpleNamespace(
            include_parakeet=True,
            language="hi",
            engines="auto",
        )
        with self.assertRaisesRegex(RuntimeError, "explicit supported language"):
            voice_acceptance.run_benchmark(args)

    def test_explicit_parakeet_engine_rejects_hindi(self):
        args = SimpleNamespace(
            include_parakeet=False,
            language="hi",
            engines="parakeet",
        )
        with self.assertRaisesRegex(RuntimeError, "explicit supported language"):
            voice_acceptance.run_benchmark(args)

    def test_parakeet_accepts_supported_non_english_language(self):
        args = SimpleNamespace(
            include_parakeet=True,
            language="de",
            engines="auto",
            device=None,
        )
        with patch.object(
            voice_acceptance, "_resolve_microphone",
            side_effect=RuntimeError("microphone resolution reached"),
        ):
            with self.assertRaisesRegex(RuntimeError, "microphone resolution reached"):
                voice_acceptance.run_benchmark(args)


    def test_benchmark_runs_transcription_with_supported_asr_arguments(self):
        import tempfile

        audio = [500] * voice_acceptance.SAMPLE_RATE
        args = SimpleNamespace(
            include_parakeet=False,
            language="en",
            engines="faster-whisper",
            device=None,
            duration=1,
            output=None,
            save_audio=False,
            repeat=1,
            reference=None,
            initial_prompt="",
        )
        expected = SimpleNamespace(
            text="open notepad",
            engine="faster-whisper",
            language="en",
        )
        with tempfile.TemporaryDirectory() as root, patch.object(
            voice_acceptance, "_data_root", return_value=Path(root)
        ), patch.object(
            voice_acceptance, "_resolve_microphone", return_value=(2, {"name": "Test mic"})
        ), patch.object(
            voice_acceptance, "_record_audio", return_value=audio
        ), patch.object(
            voice_acceptance, "_environment_snapshot", return_value={}
        ), patch(
            "vice.asr.get_asr_status", return_value={"faster_whisper_ready": True}
        ), patch(
            "vice.voice._transcribe_with_faster_whisper"
        ) as faster_adapter, patch(
            "vice.asr.transcribe_audio", return_value=expected
        ) as transcribe:
            report = voice_acceptance.run_benchmark(args)

        self.assertIsNone(report["results"][0]["error"])
        self.assertEqual(report["results"][0]["engine_used"], "faster-whisper")
        self.assertEqual(report["results"][0]["environment_before"], {})
        self.assertEqual(report["results"][0]["environment_after"], {})
        self.assertIn("not peak VRAM measurements", report["resource_measurement_note"])
        self.assertEqual(report["results"][0]["text"], "open notepad")
        transcribe.assert_called_once_with(
            audio,
            language="en",
            engine="faster-whisper",
            initial_prompt=None,
            faster_whisper_transcriber=faster_adapter,
        )


if __name__ == "__main__":
    unittest.main()
