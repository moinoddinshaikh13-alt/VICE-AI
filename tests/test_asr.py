import os
import tempfile
import time
import unittest
import wave
from array import array
from pathlib import Path
from queue import Queue
from types import SimpleNamespace
from unittest.mock import Mock, patch

from vice.asr import (
    ASRResult,
    ASRUnavailable,
    PARAKEET_LANGUAGES,
    QWEN_LANGUAGES,
    QWEN_REQUIRED_FILES,
    _QwenASRWorker,
    _qwen_worker_environment,
    _qwen_inference_timeout,
    _language_code,
    _audio_bytes,
    _usable_transcript,
    _write_audio_wav,
    qwen_model_is_ready,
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

    def test_qwen_runtime_readiness_requires_complete_model_assets(self):
        with tempfile.TemporaryDirectory() as root:
            model_dir = Path(root)
            with patch("vice.asr.qwen_model_directory", return_value=model_dir):
                self.assertFalse(qwen_model_is_ready())
                (model_dir / "config.json").write_text("{}", encoding="utf-8")
                (model_dir / "model.safetensors").write_bytes(b"weights")
                self.assertFalse(qwen_model_is_ready())
                for name in QWEN_REQUIRED_FILES:
                    asset = model_dir / name
                    if name == "model.safetensors":
                        continue
                    asset.write_text("{}", encoding="utf-8")
                self.assertTrue(qwen_model_is_ready())

    def test_transcript_guard_rejects_empty_or_repetitive_output(self):
        audio = array("h", [100] * 16000)
        self.assertFalse(_usable_transcript("", audio))
        self.assertFalse(_usable_transcript("yes yes yes yes yes yes yes yes", audio))
        self.assertTrue(_usable_transcript("please open Notepad", audio))

    def test_transcript_guard_counts_pcm_bytes_as_samples_not_bytes(self):
        # 320,000 bytes of mono int16 PCM is 10 seconds, not 20 seconds.
        audio = bytes(320_000)
        transcript = " ".join(f"word{index}" for index in range(150))
        self.assertFalse(_usable_transcript(transcript, audio))

    def test_transcript_guard_rejects_odd_length_pcm_byte_buffers(self):
        with self.assertRaisesRegex(ASRUnavailable, "not aligned to 16-bit PCM"):
            _usable_transcript("open Notepad", b"\x00")

    def test_audio_wav_writer_rejects_odd_length_pcm_byte_buffers(self):
        with self.assertRaisesRegex(ASRUnavailable, "not aligned to 16-bit PCM"):
            _write_audio_wav(b"\x00")


class ASRRoutingTests(unittest.TestCase):
    def setUp(self):
        self.audio = array("h", [100] * 16000)

    def test_switching_to_faster_whisper_stops_persistent_qwen_worker(self):
        with patch("vice.asr._QWEN_WORKER.shutdown") as shutdown, patch(
            "vice.asr._run_faster_whisper",
            return_value=ASRResult("open the browser", "faster-whisper", "en"),
        ):
            result = transcribe_audio(
                self.audio, engine="faster-whisper", language="en",
                faster_whisper_transcriber=Mock(return_value="open the browser"),
            )
        self.assertEqual(result.engine, "faster-whisper")
        shutdown.assert_called_once_with()

    def test_switching_to_qwen_releases_cached_faster_whisper_weights(self):
        with patch("vice.asr._release_faster_whisper_models") as release, patch(
            "vice.asr._QWEN_WORKER.transcribe",
            return_value=ASRResult("open the browser", "qwen3-asr", "en"),
        ):
            result = transcribe_audio(self.audio, engine="qwen3-asr", language="en")
        self.assertEqual(result.engine, "qwen3-asr")
        release.assert_called_once_with()

    def test_auto_stops_qwen_before_loading_faster_whisper_fallback(self):
        from unittest.mock import call
        events = Mock()
        def run_faster(*args, **kwargs):
            events("faster-start")
            return ASRResult("open the browser", "faster-whisper", "en")

        with patch("vice.asr._release_faster_whisper_models") as release, patch(
            "vice.asr._QWEN_WORKER.transcribe",
            side_effect=ASRUnavailable("Qwen unavailable"),
        ), patch("vice.asr._QWEN_WORKER.shutdown", side_effect=lambda: events("qwen-stop")), patch(
            "vice.asr._run_faster_whisper", side_effect=run_faster,
        ):
            result = transcribe_audio(self.audio, engine="auto", language="en")
        self.assertEqual(result.engine, "faster-whisper")
        release.assert_called_once_with()
        self.assertEqual(events.call_args_list, [call("qwen-stop"), call("faster-start")])

    def test_vosk_is_never_used_for_full_sentence_transcription(self):
        with patch("vice.asr._QWEN_WORKER.transcribe") as qwen, patch(
            "vice.asr._parakeet_transcribe"
        ) as parakeet:
            with self.assertRaisesRegex(ASRUnavailable, "reserved for wake-word compatibility"):
                transcribe_audio(self.audio, engine="vosk", language="en")
        qwen.assert_not_called()
        parakeet.assert_not_called()

    def test_parakeet_rejects_odd_length_pcm_before_loading_native_provider(self):
        with self.assertRaisesRegex(ASRUnavailable, "not aligned to 16-bit PCM"):
            transcribe_audio(bytes([0]), engine="parakeet", language="en")

    def test_shared_pcm_converter_normalizes_float_samples_for_onnx(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("NumPy is an optional voice dependency.")
        pcm = _audio_bytes(np.array([0.5, -0.5], dtype=np.float32))
        samples = np.frombuffer(pcm, dtype=np.int16)
        self.assertGreater(int(samples[0]), 16000)
        self.assertLess(int(samples[1]), -16000)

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

    def test_auto_preserves_mixed_hinglish_transcript_from_qwen(self):
        mixed_transcript = "कल meeting at 5 बजे है"
        with patch(
            "vice.asr._QWEN_WORKER.transcribe",
            return_value=ASRResult(mixed_transcript, "qwen3-asr", "Hindi"),
        ) as qwen, patch("vice.asr._parakeet_transcribe") as parakeet, patch(
            "vice.asr._run_faster_whisper"
        ) as faster:
            result = transcribe_audio(self.audio, engine="auto", language=None)
        self.assertEqual(result.text, mixed_transcript)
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

    def test_parakeet_auto_policy_is_disabled_on_windows_until_acceptance(self):
        import os
        from vice.asr import PARAKEET_AUTO_ENABLED

        self.assertEqual(PARAKEET_AUTO_ENABLED, os.name != "nt")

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

    def test_auto_routes_qwen_output_in_unsupported_language_to_faster_whisper(self):
        unsupported_qwen = ASRResult(
            "नमस्कार मित्रांनो", "qwen3-asr", "Marathi"
        )
        fallback = ASRResult(
            "नमस्कार मित्रांनो", "faster-whisper", "mr"
        )
        with patch(
            "vice.asr._QWEN_WORKER.transcribe", return_value=unsupported_qwen
        ), patch("vice.asr.PARAKEET_AUTO_ENABLED", True), patch(
            "vice.asr._parakeet_transcribe"
        ) as parakeet, patch(
            "vice.asr._run_faster_whisper", return_value=fallback
        ) as faster:
            result = transcribe_audio(self.audio, engine="auto", language=None)

        self.assertEqual(result.engine, "faster-whisper")
        parakeet.assert_not_called()
        faster.assert_called_once_with(
            None, self.audio, model_size="small", language="mr",
            initial_prompt="", device="auto", compute_type="int8_float16",
        )

    def test_explicit_qwen_rejects_unsupported_detected_language(self):
        with patch(
            "vice.asr._QWEN_WORKER.transcribe",
            return_value=ASRResult("नमस्कार मित्रांनो", "qwen3-asr", "Marathi"),
        ):
            with self.assertRaisesRegex(
                ASRUnavailable, "detected unsupported language 'mr'"
            ):
                transcribe_audio(self.audio, engine="qwen3-asr", language="auto")

    def test_audio_wav_writer_cleans_only_stale_vice_asr_temp_files(self):
        with tempfile.TemporaryDirectory() as root:
            temp_root = Path(root) / "temp"
            temp_root.mkdir()
            now = time.time()
            stale = temp_root / "vice-asr-stale.wav"
            fresh = temp_root / "vice-asr-fresh.wav"
            stale.write_bytes(b"stale")
            fresh.write_bytes(b"fresh")
            os.utime(stale, (now - 48 * 60 * 60, now - 48 * 60 * 60))

            with patch("vice.asr._data_root", return_value=Path(root)):
                path = _write_audio_wav(self.audio)
            try:
                self.assertFalse(stale.exists())
                self.assertTrue(fresh.is_file())
                self.assertTrue(path.is_file())
                self.assertEqual(path.parent, temp_root)
            finally:
                path.unlink(missing_ok=True)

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


class ASRWorkerTransportTests(unittest.TestCase):
    def test_qwen_inference_timeout_is_bounded_and_scales_with_audio_duration(self):
        self.assertEqual(_qwen_inference_timeout(16000), 20.0)
        self.assertEqual(_qwen_inference_timeout(160000), 30.0)
        self.assertEqual(_qwen_inference_timeout(640000), 60.0)
        self.assertEqual(_qwen_inference_timeout(0), 20.0)

    def test_qwen_worker_protocol_forces_utf8_stdio_on_windows(self):
        with patch.dict(os.environ, {
            "PYTHONIOENCODING": "cp1252",
            "HF_HUB_OFFLINE": "0",
            "TRANSFORMERS_OFFLINE": "0",
            "TOKENIZERS_PARALLELISM": "true",
        }):
            environment = _qwen_worker_environment()
        self.assertEqual(environment["PYTHONIOENCODING"], "utf-8")
        self.assertEqual(environment["HF_HUB_OFFLINE"], "1")
        self.assertEqual(environment["TRANSFORMERS_OFFLINE"], "1")
        self.assertEqual(environment["TOKENIZERS_PARALLELISM"], "false")

    def test_qwen_worker_reader_keeps_responses_in_its_process_queue(self):
        worker = _QwenASRWorker()
        old_queue = Queue()
        new_queue = Queue()
        worker._responses = new_queue

        class FakeStdout:
            def __init__(self):
                self.lines = iter(['{"ready": true}\n', ""])

            def readline(self):
                return next(self.lines)

        worker._read_responses(SimpleNamespace(stdout=FakeStdout()), old_queue)
        self.assertTrue(old_queue.get_nowait()["ready"])
        self.assertIn("exited", old_queue.get_nowait()["error"])
        self.assertTrue(new_queue.empty())

    def test_qwen_audio_transport_is_mono_16khz_pcm_and_uses_temp_cache(self):
        with tempfile.TemporaryDirectory() as root, patch(
            "vice.asr._data_root", return_value=Path(root)
        ):
            path = _write_audio_wav(array("h", [123, -123] * 100))
            try:
                with wave.open(str(path), "rb") as audio:
                    self.assertEqual(audio.getnchannels(), 1)
                    self.assertEqual(audio.getsampwidth(), 2)
                    self.assertEqual(audio.getframerate(), 16000)
                    self.assertEqual(audio.getnframes(), 200)
            finally:
                path.unlink(missing_ok=True)



if __name__ == "__main__":
    unittest.main()
