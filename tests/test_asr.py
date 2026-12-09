import unittest
from array import array
from unittest.mock import Mock, patch

from vice.asr import (
    ASRResult,
    ASRUnavailable,
    PARAKEET_LANGUAGES,
    QWEN_LANGUAGES,
    _language_code,
    _usable_transcript,
    transcribe_audio,
)


class ASRLanguageTests(unittest.TestCase):
    def test_language_names_and_regional_codes_normalize(self):
        self.assertEqual(_language_code("Hindi"), "hi")
        self.assertEqual(_language_code("hi-IN"), "hi")
        self.assertEqual(_language_code("English"), "en")
        self.assertEqual(_language_code("en-US"), "en")
        self.assertIsNone(_language_code("auto"))

    def test_model_language_capabilities_are_explicit(self):
        self.assertIn("hi", QWEN_LANGUAGES)
        self.assertIn("en", QWEN_LANGUAGES)
        self.assertIn("en", PARAKEET_LANGUAGES)
        self.assertNotIn("hi", PARAKEET_LANGUAGES)

    def test_transcript_guard_rejects_empty_or_repetitive_output(self):
        audio = array("h", [100] * 16000)
        self.assertFalse(_usable_transcript("", audio))
        self.assertFalse(_usable_transcript("yes yes yes yes yes yes yes yes", audio))
        self.assertTrue(_usable_transcript("please open Notepad", audio))


class ASRRoutingTests(unittest.TestCase):
    def setUp(self):
        self.audio = array("h", [100] * 16000)

    def test_vosk_is_never_used_for_full_sentence_transcription(self):
        with patch("vice.asr._QWEN_WORKER.transcribe") as qwen, patch(
            "vice.asr._parakeet_transcribe"
        ) as parakeet:
            with self.assertRaisesRegex(ASRUnavailable, "reserved for wake-word compatibility"):
                transcribe_audio(self.audio, engine="vosk", language="en")
        qwen.assert_not_called()
        parakeet.assert_not_called()

    def test_explicit_faster_whisper_uses_the_supplied_adapter(self):
        adapter = Mock(return_value="open the browser")
        result = transcribe_audio(
            self.audio, engine="faster-whisper", language="en",
            faster_whisper_transcriber=adapter,
        )
        self.assertEqual(result.text, "open the browser")
        self.assertEqual(result.engine, "faster-whisper")
        adapter.assert_called_once_with(
            self.audio, model_size="small", language="en",
            initial_prompt="", device="auto", compute_type="int8_float16",
        )

    def test_auto_prefers_qwen_when_it_returns_a_usable_transcript(self):
        with patch(
            "vice.asr._QWEN_WORKER.transcribe",
            return_value=ASRResult("नमस्ते, नोटपैड खोलो", "qwen3-asr", "hi"),
        ) as qwen, patch("vice.asr._parakeet_transcribe") as parakeet, patch(
            "vice.asr._run_faster_whisper"
        ) as faster:
            result = transcribe_audio(self.audio, engine="auto", language=None)
        self.assertEqual(result.engine, "qwen3-asr")
        qwen.assert_called_once()
        parakeet.assert_not_called()
        faster.assert_not_called()

    def test_auto_uses_parakeet_after_qwen_failure_for_explicit_supported_language(self):
        with patch(
            "vice.asr._QWEN_WORKER.transcribe",
            side_effect=ASRUnavailable("Qwen model not installed"),
        ), patch("vice.asr.PARAKEET_AUTO_ENABLED", True), patch(
            "vice.asr._parakeet_transcribe",
            return_value=ASRResult("open the browser", "parakeet-tdt-0.6b-v3"),
        ) as parakeet, patch("vice.asr._run_faster_whisper") as faster:
            result = transcribe_audio(self.audio, engine="auto", language="en")
        self.assertEqual(result.engine, "parakeet-tdt-0.6b-v3")
        parakeet.assert_called_once_with(self.audio)
        faster.assert_not_called()

    def test_auto_skips_parakeet_when_platform_policy_disables_it(self):
        with patch(
            "vice.asr._QWEN_WORKER.transcribe",
            side_effect=ASRUnavailable("Qwen environment missing"),
        ), patch("vice.asr.PARAKEET_AUTO_ENABLED", False), patch(
            "vice.asr._parakeet_transcribe"
        ) as parakeet, patch(
            "vice.asr._run_faster_whisper",
            return_value=ASRResult("open the browser", "faster-whisper", "en"),
        ) as faster:
            result = transcribe_audio(self.audio, engine="auto", language="en")
        self.assertEqual(result.engine, "faster-whisper")
        parakeet.assert_not_called()
        faster.assert_called_once()

    def test_auto_never_sends_hindi_to_parakeet(self):
        with patch(
            "vice.asr._QWEN_WORKER.transcribe",
            side_effect=ASRUnavailable("Qwen model not installed"),
        ), patch("vice.asr.PARAKEET_AUTO_ENABLED", True), patch(
            "vice.asr._parakeet_transcribe"
        ) as parakeet, patch(
            "vice.asr._run_faster_whisper",
            return_value=ASRResult("नमस्ते दुनिया", "faster-whisper", "hi"),
        ) as faster:
            result = transcribe_audio(self.audio, engine="auto", language="hi")
        self.assertEqual(result.engine, "faster-whisper")
        parakeet.assert_not_called()
        faster.assert_called_once()

    def test_auto_falls_back_to_faster_whisper_when_qwen_is_unavailable(self):
        with patch(
            "vice.asr._QWEN_WORKER.transcribe",
            side_effect=ASRUnavailable("Qwen environment missing"),
        ), patch("vice.asr.PARAKEET_AUTO_ENABLED", True), patch(
            "vice.asr._parakeet_transcribe",
            side_effect=ASRUnavailable("Parakeet model not installed"),
        ) as parakeet, patch(
            "vice.asr._run_faster_whisper",
            return_value=ASRResult("please open Notepad", "faster-whisper", "en"),
        ) as faster:
            result = transcribe_audio(self.audio, engine="auto", language="en")
        self.assertEqual(result.engine, "faster-whisper")
        parakeet.assert_called_once_with(self.audio)
        faster.assert_called_once()

    def test_explicit_qwen_rejects_languages_not_in_its_catalogue(self):
        with self.assertRaisesRegex(ASRUnavailable, "does not list 'mr'"):
            transcribe_audio(self.audio, engine="qwen3-asr", language="mr")

    def test_explicit_parakeet_requires_a_non_auto_language(self):
        with self.assertRaisesRegex(ASRUnavailable, "explicitly selected supported language"):
            transcribe_audio(self.audio, engine="parakeet", language="auto")

    def test_explicit_parakeet_rejects_hindi(self):
        with self.assertRaisesRegex(ASRUnavailable, "does not support 'hi'"):
            transcribe_audio(self.audio, engine="parakeet", language="hi")

    def test_unknown_engine_fails_closed(self):
        with self.assertRaisesRegex(ASRUnavailable, "Unknown speech-recognition engine"):
            transcribe_audio(self.audio, engine="cloud-service", language="en")

    def test_all_engine_failures_return_actionable_error_without_vosk(self):
        with patch(
            "vice.asr._QWEN_WORKER.transcribe",
            side_effect=ASRUnavailable("Qwen unavailable"),
        ), patch(
            "vice.asr._run_faster_whisper",
            side_effect=ASRUnavailable("Faster-Whisper unavailable"),
        ):
            with self.assertRaisesRegex(ASRUnavailable, "All eligible local ASR engines failed"):
                transcribe_audio(self.audio, engine="auto", language="hi")


if __name__ == "__main__":
    unittest.main()
