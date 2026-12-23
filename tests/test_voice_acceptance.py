import importlib.util
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "voice_acceptance.py"
SPEC = importlib.util.spec_from_file_location("vice_voice_acceptance", SCRIPT)
voice_acceptance = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(voice_acceptance)


class VoiceAcceptanceMetricsTests(unittest.TestCase):
    def test_gpu_sample_parser_reads_multiple_devices_and_unavailable_fields(self):
        sample = (
            "GPU-1, NVIDIA GeForce RTX 4050 Laptop GPU, 6144, 3200, 2944, 72\n"
            "GPU-2, NVIDIA Secondary GPU, N/A, 100, N/A, N/A"
        )
        rows = voice_acceptance._parse_gpu_sample(sample)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["memory_total_mib"], 6144)
        self.assertEqual(rows[0]["memory_used_mib"], 3200)
        self.assertIsNone(rows[1]["memory_total_mib"])
        self.assertIsNone(rows[1]["utilization_percent"])

    def test_gpu_sampler_tracks_peak_used_minimum_free_and_peak_utilization(self):
        samples = iter([
            "GPU-1, NVIDIA GeForce RTX 4050 Laptop GPU, 6144, 2800, 3344, 35",
            "GPU-1, NVIDIA GeForce RTX 4050 Laptop GPU, 6144, 4100, 2044, 91",
            "GPU-1, NVIDIA GeForce RTX 4050 Laptop GPU, 6144, 3600, 2544, 65",
        ])
        sampler = voice_acceptance._GpuTelemetrySampler(
            interval_seconds=0.1, reader=lambda: next(samples)
        )
        sampler.sample_once()
        sampler.sample_once()
        sampler.sample_once()
        summary = sampler.stop()
        self.assertTrue(summary["available"])
        self.assertEqual(summary["sample_count"], 3)
        self.assertEqual(summary["gpus"][0]["peak_memory_used_mib"], 4100)
        self.assertEqual(summary["gpus"][0]["minimum_memory_free_mib"], 2044)
        self.assertEqual(summary["gpus"][0]["peak_utilization_percent"], 91)

    def test_gpu_sampler_fails_soft_when_nvidia_smi_is_unavailable(self):
        sampler = voice_acceptance._GpuTelemetrySampler(
            interval_seconds=0.1, reader=lambda: None
        )
        sampler.sample_once()
        summary = sampler.stop()
        self.assertFalse(summary["available"])
        self.assertEqual(summary["sample_count"], 0)
        self.assertEqual(summary["gpus"], [])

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

    def test_cli_rejects_invalid_gpu_sampling_interval_before_audio_access(self):
        with self.assertRaises(SystemExit):
            voice_acceptance.main(["--sample-interval", "0.05"])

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


    def test_recording_uses_production_rate_channel_and_resampling_negotiation(self):
        from array import array
        import sys

        class NativeStream:
            read_available = 4096

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, count):
                return array("h", [100] * count * 2).tobytes(), False

        stream_args = {}
        fake_sounddevice = SimpleNamespace(
            RawInputStream=lambda **kwargs: (
                stream_args.update(kwargs) or NativeStream()
            )
        )

        import numpy as np

        class FakeResampledStream:
            def __init__(self, source, *, input_rate, output_rate):
                self.source = source
                self.input_rate = input_rate
                self.output_rate = output_rate
                self.read_available = 4096

            def read(self, count):
                # The production resampler returns an ndarray; its truth value
                # is ambiguous, so the acceptance loop must check its length.
                return np.full((count, 1), 123, dtype=np.int16), False

        class FakeMonitor:
            def __init__(self):
                self.closed = False

            def close(self):
                self.closed = True

        monitor = FakeMonitor()
        with patch.dict("sys.modules", {"sounddevice": fake_sounddevice}), patch(
            "vice.microphone_capture.acquire_microphone_capture", return_value=True
        ) as acquire, patch(
            "vice.microphone_capture.release_microphone_capture"
        ) as release, patch(
            "vice.voice._select_capture_sample_rate", return_value=48000
        ), patch(
            "vice.voice._select_capture_channels", return_value=2
        ), patch(
            "vice.voice._ResampledInputStream", FakeResampledStream
        ) as resampler, patch(
            "vice.core_audio.register_capture_device_notifications",
            return_value=monitor,
        ):
            audio = voice_acceptance._record_audio(4, 0.03)

        self.assertEqual(len(audio), 480)
        self.assertTrue((audio == 123).all())
        self.assertEqual(stream_args["samplerate"], 48000)
        self.assertEqual(stream_args["channels"], 2)
        self.assertEqual(stream_args["blocksize"], 1440)
        resampler.assert_called_once()
        self.assertEqual(resampler.call_args.kwargs["input_rate"], 48000)
        self.assertEqual(resampler.call_args.kwargs["output_rate"], 16000)
        acquire.assert_called_once_with("voice-acceptance", timeout_seconds=10.0)
        release.assert_called_once_with("voice-acceptance")
        self.assertTrue(monitor.closed)

    def test_recording_accepts_cffi_buffers_from_raw_microphone_streams(self):
        from array import array
        import sys

        class CffiBuffer:
            def __init__(self, payload):
                self.payload = payload

            def __bytes__(self):
                return self.payload

            def __len__(self):
                return len(self.payload)

        class NativeStream:
            read_available = 4096

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, count):
                return CffiBuffer(array("h", [321] * count).tobytes()), False

        stream_args = {}
        fake_sounddevice = SimpleNamespace(
            RawInputStream=lambda **kwargs: (
                stream_args.update(kwargs) or NativeStream()
            )
        )
        monitor = SimpleNamespace(close=Mock())
        with patch.dict("sys.modules", {"sounddevice": fake_sounddevice}), patch(
            "vice.microphone_capture.acquire_microphone_capture", return_value=True
        ), patch(
            "vice.microphone_capture.release_microphone_capture"
        ) as release, patch(
            "vice.voice._select_capture_sample_rate", return_value=16000
        ), patch(
            "vice.voice._select_capture_channels", return_value=1
        ), patch(
            "vice.voice._ResampledInputStream"
        ) as resampler, patch(
            "vice.core_audio.register_capture_device_notifications",
            return_value=monitor,
        ):
            audio = voice_acceptance._record_audio(2, 0.03)

        self.assertEqual(len(audio), 480)
        self.assertTrue((audio == 321).all())
        self.assertEqual(stream_args["samplerate"], 16000)
        self.assertEqual(stream_args["channels"], 1)
        resampler.assert_not_called()
        release.assert_called_once_with("voice-acceptance")
        monitor.close.assert_called_once_with()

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
        ), patch.object(
            voice_acceptance, "_GpuTelemetrySampler",
            return_value=SimpleNamespace(
                start=lambda: None,
                stop=lambda: {"available": False, "sample_count": 0, "gpus": []},
            ),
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
        self.assertIn("not hardware peak counters", report["resource_measurement_note"])
        self.assertIn("gpu_telemetry", report["results"][0])
        self.assertFalse(report["results"][0]["gpu_telemetry"]["available"])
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
