import tempfile
import importlib.util
from array import array
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from vice import voice as voice_module
from vice.voice import (
    normalize_asr_language, inspect_voice_setup,
    list_input_devices, resolve_input_device, VoiceUnavailable,
)


class FasterWhisperOfflineModelTests(unittest.TestCase):
    def setUp(self):
        voice_module._WHISPER_MODELS.clear()
        self.addCleanup(voice_module._WHISPER_MODELS.clear)

    @staticmethod
    def _complete_model_dir(root):
        model_dir = Path(root)
        (model_dir / "model.bin").write_bytes(b"model")
        (model_dir / "config.json").write_text("{}", encoding="utf-8")
        return model_dir

    def test_model_alias_resolves_from_huggingface_cache_in_local_only_mode(self):
        import sys
        with tempfile.TemporaryDirectory() as root:
            model_dir = self._complete_model_dir(root)
            snapshot = Mock(return_value=str(model_dir))
            constructor = Mock(return_value=object())
            with patch.dict(sys.modules, {
                "huggingface_hub": SimpleNamespace(snapshot_download=snapshot),
                "faster_whisper": SimpleNamespace(WhisperModel=constructor),
            }):
                model, device = voice_module._get_whisper_model("small", "cpu", "int8")
            self.assertEqual(device, "cpu")
            self.assertIs(model, constructor.return_value)
            snapshot.assert_called_once_with(
                repo_id="Systran/faster-whisper-small", local_files_only=True
            )
            self.assertEqual(constructor.call_args.args[0], str(model_dir.resolve()))

    def test_missing_cached_model_fails_without_constructing_or_downloading(self):
        import sys
        snapshot = Mock(side_effect=RuntimeError("cache miss"))
        constructor = Mock()
        with patch.dict(sys.modules, {
            "huggingface_hub": SimpleNamespace(snapshot_download=snapshot),
            "faster_whisper": SimpleNamespace(WhisperModel=constructor),
        }):
            with self.assertRaisesRegex(VoiceUnavailable, "will not download speech models automatically"):
                voice_module._get_whisper_model("small", "auto", "int8_float16")
        snapshot.assert_called_once_with(
            repo_id="Systran/faster-whisper-small", local_files_only=True
        )
        constructor.assert_not_called()

    def test_explicit_local_model_directory_does_not_query_huggingface(self):
        import sys
        with tempfile.TemporaryDirectory() as root:
            model_dir = self._complete_model_dir(root)
            constructor = Mock(return_value=object())
            with patch.dict(sys.modules, {
                "faster_whisper": SimpleNamespace(WhisperModel=constructor),
            }):
                resolved = voice_module._resolve_cached_whisper_model(str(model_dir))
            self.assertEqual(resolved, str(model_dir.resolve()))
            constructor.assert_not_called()

    def test_incomplete_local_model_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaisesRegex(VoiceUnavailable, "is incomplete in local storage"):
                voice_module._resolve_cached_whisper_model(root)


class VoiceReadinessTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy is optional")
    def test_existing_capture_frame_produces_real_fft_bands_for_orb(self):
        import math
        frame = array(
            "h",
            (int(12000 * math.sin(2 * math.pi * 2000 * index / 16000)) for index in range(480)),
        )
        levels = voice_module._audio_spectrum_levels(frame)
        self.assertIsNotNone(levels)
        self.assertEqual(len(levels), 4)
        self.assertGreater(levels[0], 0.0)
        self.assertGreater(levels[2], 0.0)
        self.assertTrue(all(0.0 <= value <= 1.0 for value in levels))

    def setUp(self):
        patcher = patch("vice.core_audio.get_default_capture_endpoint", return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_resolves_exact_microphone_name_and_prefers_wasapi(self):
        fake_audio = SimpleNamespace(
            query_devices=lambda: [
                {"name": "Headset (Vice 🎧)", "max_input_channels": 1, "hostapi": 0},
                {"name": "Headset (Vice 🎧)", "max_input_channels": 1, "hostapi": 1},
            ],
            query_hostapis=lambda index: {"name": ["MME", "Windows WASAPI"][index]},
        )
        self.assertEqual(resolve_input_device(fake_audio, "Headset (Vice 🎧)"), 1)

    def test_default_input_maps_windows_endpoint_to_wasapi_capture_device(self):
        fake_audio = SimpleNamespace(
            query_devices=lambda: [
                {"name": "Vice Headset Microphone", "max_input_channels": 1, "hostapi": 0},
                {"name": "Vice Headset Microphone", "max_input_channels": 1, "hostapi": 1},
            ],
            query_hostapis=lambda index: { "name": ["MME", "Windows WASAPI"][index] },
        )
        endpoint = {"name": "Vice Headset Microphone", "endpoint_id": "endpoint-1"}
        with patch("vice.core_audio.get_default_capture_endpoint", return_value=endpoint):
            self.assertEqual(resolve_input_device(fake_audio, "default"), 1)

    def test_default_input_prefers_exact_wasapi_endpoint_id_over_duplicate_names(self):
        fake_audio = SimpleNamespace(
            query_devices=lambda: [
                {"name": "Headset Microphone", "max_input_channels": 1, "hostapi": 0},
                {"name": "Headset Microphone", "max_input_channels": 1, "hostapi": 0},
            ],
            query_hostapis=lambda _index: {"name": "Windows WASAPI"},
        )
        endpoint = {
            "name": "Headset Microphone",
            "endpoint_id": "windows-default-endpoint",
        }
        with patch("vice.core_audio.get_default_capture_endpoint", return_value=endpoint), patch(
            "vice.core_audio.get_wasapi_capture_endpoint_id",
            side_effect=["other-endpoint", "windows-default-endpoint"],
        ):
            self.assertEqual(resolve_input_device(fake_audio, "default"), 1)

    def test_default_input_refuses_non_wasapi_alias_for_core_audio_endpoint(self):
        fake_audio = SimpleNamespace(
            query_devices=lambda: [
                {"name": "Vice Headset Microphone", "max_input_channels": 1, "hostapi": 0},
            ],
            query_hostapis=lambda _index: {"name": "MME"},
        )
        endpoint = {"name": "Vice Headset Microphone", "endpoint_id": "endpoint-1"}
        with patch("vice.core_audio.get_default_capture_endpoint", return_value=endpoint):
            with self.assertRaisesRegex(VoiceUnavailable, "WASAPI capture device"):
                resolve_input_device(fake_audio, "default")

    def test_core_audio_stable_selector_maps_to_unique_wasapi_device(self):
        fake_audio = SimpleNamespace(
            query_devices=lambda: [
                {"name": "Bluetooth Headset Microphone", "max_input_channels": 1, "hostapi": 0}
            ],
            query_hostapis=lambda _index: {"name": "Windows WASAPI"},
        )
        endpoint = {
            "name": "Bluetooth Headset Microphone",
            "stable_id": "stable-123",
            "endpoint_id": "endpoint-123",
        }
        with patch("vice.core_audio.resolve_capture_endpoint", return_value=endpoint):
            self.assertEqual(
                resolve_input_device(fake_audio, "coreaudio-stable:stable-123"), 0
            )

    def test_core_audio_stable_selector_refuses_ambiguous_portaudio_mapping(self):
        fake_audio = SimpleNamespace(
            query_devices=lambda: [
                {"name": "Microphone Array", "max_input_channels": 1, "hostapi": 0},
                {"name": "Microphone Array", "max_input_channels": 1, "hostapi": 0},
            ],
            query_hostapis=lambda _index: {"name": "Windows WASAPI"},
        )
        endpoint = {"name": "Microphone Array", "stable_id": "stable-ambiguous"}
        with patch("vice.core_audio.resolve_capture_endpoint", return_value=endpoint):
            with self.assertRaisesRegex(VoiceUnavailable, "will not guess"):
                resolve_input_device(fake_audio, "coreaudio-stable:stable-ambiguous")

    def test_list_inputs_uses_core_audio_identity_when_mapping_is_unique(self):
        fake_audio = SimpleNamespace(
            query_devices=lambda: [
                {"name": "Bluetooth Headset Microphone", "max_input_channels": 1, "hostapi": 0}
            ],
            query_hostapis=lambda _index: {"name": "Windows WASAPI"},
        )
        endpoint = {
            "name": "Bluetooth Headset Microphone",
            "selector": "coreaudio-stable:stable-123",
            "identity_kind": "stable",
        }
        with patch("vice.core_audio.enumerate_capture_endpoints", return_value=[endpoint]):
            devices = list_input_devices(fake_audio)
        self.assertEqual(devices[0]["selector"], "coreaudio-stable:stable-123")
        self.assertEqual(devices[0]["identity_kind"], "stable")

    def test_device_diagnostics_explain_core_audio_failure_and_portaudio_inventory(self):
        from vice.voice import list_input_devices_with_diagnostics

        fake_audio = SimpleNamespace(
            query_devices=lambda: [
                {"name": "Laptop Microphone", "max_input_channels": 1, "hostapi": 0},
                {"name": "Speakers", "max_input_channels": 0, "hostapi": 0},
            ],
            query_hostapis=lambda index=None: (
                {"name": "Windows WASAPI"} if index is not None
                else [{"name": "Windows WASAPI"}]
            ),
        )
        with patch(
            "vice.core_audio.enumerate_capture_endpoints",
            side_effect=RuntimeError("Core Audio unavailable in test"),
        ):
            devices, diagnostics = list_input_devices_with_diagnostics(fake_audio)

        self.assertEqual(len(devices), 1)
        self.assertEqual(diagnostics["portaudio_devices"], 2)
        self.assertEqual(diagnostics["input_devices"], 1)
        self.assertEqual(diagnostics["listed_devices"], 1)
        self.assertIn("Core Audio unavailable in test", diagnostics["core_audio_error"])
        self.assertEqual(diagnostics["host_apis"], ["Windows WASAPI"])

    def test_device_diagnostics_raise_actionable_portaudio_query_error(self):
        from vice.voice import list_input_devices_with_diagnostics

        fake_audio = SimpleNamespace(
            query_devices=lambda: (_ for _ in ()).throw(RuntimeError("PortAudio init failed"))
        )
        with self.assertRaisesRegex(VoiceUnavailable, "PortAudio init failed"):
            list_input_devices_with_diagnostics(fake_audio)


    def test_host_api_qualified_selector_selects_matching_duplicate_name(self):
        fake_audio = SimpleNamespace(
            query_devices=lambda: [
                {"name": "Microphone Array", "max_input_channels": 1, "hostapi": 0},
                {"name": "Microphone Array", "max_input_channels": 1, "hostapi": 1},
            ],
            query_hostapis=lambda index: {"name": ["MME", "Windows WASAPI"][index]},
        )
        self.assertEqual(
            resolve_input_device(fake_audio, "Windows WASAPI::Microphone Array"), 1
        )

    def test_host_api_selector_refuses_ambiguous_duplicate_entries(self):
        fake_audio = SimpleNamespace(
            query_devices=lambda: [
                {"name": "Microphone Array", "max_input_channels": 1, "hostapi": 0},
                {"name": "Microphone Array", "max_input_channels": 1, "hostapi": 0},
            ],
            query_hostapis=lambda _index: {"name": "Windows WASAPI"},
        )
        with self.assertRaisesRegex(VoiceUnavailable, "will not guess"):
            resolve_input_device(fake_audio, "Windows WASAPI::Microphone Array")

    def test_list_inputs_does_not_offer_ambiguous_core_audio_mapping(self):
        fake_audio = SimpleNamespace(
            query_devices=lambda: [
                {"name": "Microphone Array", "max_input_channels": 1, "hostapi": 0},
                {"name": "Microphone Array", "max_input_channels": 1, "hostapi": 0},
            ],
            query_hostapis=lambda _index: {"name": "Windows WASAPI"},
        )
        endpoint = {
            "name": "Microphone Array",
            "selector": "coreaudio-stable:stable-ambiguous",
            "identity_kind": "stable",
        }
        with patch("vice.core_audio.enumerate_capture_endpoints", return_value=[endpoint]):
            self.assertEqual(list_input_devices(fake_audio), [])

    def test_lists_inputs_with_host_api_qualified_selectors(self):
        fake_audio = SimpleNamespace(
            query_devices=lambda: [
                {"name": "Microphone Array", "max_input_channels": 1, "hostapi": 0},
                {"name": "Microphone Array", "max_input_channels": 1, "hostapi": 1},
                {"name": "Speakers", "max_input_channels": 0, "hostapi": 1},
            ],
            query_hostapis=lambda index: {"name": ["MME", "Windows WASAPI"][index]},
        )
        devices = list_input_devices(fake_audio)
        self.assertEqual(len(devices), 2)
        self.assertEqual(devices[1]["selector"], "Windows WASAPI::Microphone Array")
        self.assertIn("Windows WASAPI", devices[1]["label"])

    def test_recognition_language_labels_normalize_to_model_codes(self):
        self.assertIsNone(normalize_asr_language("auto"))
        self.assertEqual(normalize_asr_language("English"), "en")
        self.assertEqual(normalize_asr_language("Hindi"), "hi")
        self.assertEqual(normalize_asr_language("en-US"), "en")
        self.assertEqual(normalize_asr_language("mr"), "mr")

    def test_default_microphone_selector_keeps_system_default(self):
        self.assertIsNone(resolve_input_device(SimpleNamespace(), "default"))
        self.assertIsNone(resolve_input_device(SimpleNamespace(), None))

    def test_missing_named_microphone_fails_instead_of_using_default(self):
        fake_audio = SimpleNamespace(
            query_devices=lambda: [
                {"name": "Laptop Microphone", "max_input_channels": 1, "hostapi": 0}
            ],
            query_hostapis=lambda _index: {"name": "MME"},
        )
        with self.assertRaisesRegex(VoiceUnavailable, "was not found"):
            resolve_input_device(fake_audio, "Headset (Vice 🎧)")

    def _model(self, root):
        model = Path(root) / "vosk-model"
        (model / "am").mkdir(parents=True)
        (model / "conf").mkdir(parents=True)
        (model / "graph").mkdir(parents=True)
        (model / "graph" / "Gr.fst").write_bytes(b"compiled-grammar")
        (model / "graph" / "HCLr.fst").write_bytes(b"compiled-acoustic-graph")
        (model / "am" / "final.mdl").write_bytes(b"model")
        (model / "conf" / "model.conf").write_text("sample-frequency=16000", encoding="utf-8")
        return model

    def test_all_voice_components_and_audio_devices_ready(self):
        fake_audio = SimpleNamespace(
            query_devices=lambda *args, **kwargs: (
                {"name": "Test " + str(kwargs.get("kind", "input"))}
                if kwargs.get("kind") else
                [{"name": "Test input", "max_input_channels": 1, "hostapi": 0}]
            )
        )
        with tempfile.TemporaryDirectory() as root:
            model = self._model(root)
            kws = Path(root) / "sherpa-kws"
            kws.mkdir()
            from vice.wakeword import _sherpa_model_files
            for path in _sherpa_model_files(kws):
                path.write_bytes(b"fixture")
            (kws / "keywords.txt").write_text(
                "v i s :2.0 #0.15 @VICE\\nh e y v i s :2.0 #0.12 @HEY_VICE\\n", encoding="utf-8"
            )
            with patch("importlib.util.find_spec", return_value=object()), patch(
                "vice.asr.get_asr_status", return_value={
                    "qwen_ready": False, "parakeet_ready": False,
                    "faster_whisper_ready": True,
                }
            ), patch(
                "vice.voice._silero_vad_model_path",
                return_value=Path("missing-silero-vad.onnx"),
            ), patch.dict("sys.modules", {"sounddevice": fake_audio}):
                result = inspect_voice_setup(str(model), keyword_model_path=str(kws))
        self.assertTrue(result["listen"])
        self.assertTrue(result["wake_word"])
        self.assertTrue(result["speak"])
        self.assertTrue(result["all_ready"])
        self.assertTrue(all(item["ready"] for item in result["checks"] if item.get("required", True)))
        self.assertTrue(any(item["check"] == "Qwen3-ASR 0.6B" and not item["ready"] for item in result["checks"]))
        self.assertTrue(any(item["check"] == "Parakeet TDT 0.6B v3" and not item["ready"] for item in result["checks"]))
        silero_vad = next(item for item in result["checks"] if item["check"] == "Silero VAD")
        self.assertFalse(silero_vad["ready"])

    def test_missing_optional_packages_are_reported_without_crashing(self):
        with tempfile.TemporaryDirectory() as root:
            with patch("importlib.util.find_spec", return_value=None):
                result = inspect_voice_setup(str(Path(root) / "missing"))
        self.assertFalse(result["listen"])
        self.assertFalse(result["wake_word"])
        self.assertFalse(result["speak"])
        self.assertTrue(any("Missing package" in item["detail"] for item in result["checks"]))

    def test_sherpa_kws_model_makes_wake_word_readiness_true_without_vosk(self):
        fake_audio = SimpleNamespace(
            query_devices=lambda *args, **kwargs: (
                {"name": "Test input"} if kwargs.get("kind") else
                [{"name": "Test input", "max_input_channels": 1, "hostapi": 0}]
            ),
            query_hostapis=lambda _index: {"name": "Windows WASAPI"},
        )
        with tempfile.TemporaryDirectory() as root:
            model = self._model(root)
            kws = Path(root) / "sherpa-kws"
            kws.mkdir()
            from vice.wakeword import _sherpa_model_files
            for path in _sherpa_model_files(kws):
                path.write_bytes(b"fixture")
            (kws / "keywords.txt").write_text(
                "v i s :2.0 #0.15 @VICE\\nh e y v i s :2.0 #0.12 @HEY_VICE\\n", encoding="utf-8"
            )
            with patch(
                "importlib.util.find_spec",
                side_effect=lambda name: None if name == "vosk" else object(),
            ), patch.dict("sys.modules", {"sounddevice": fake_audio}):
                report = inspect_voice_setup(
                    str(model), keyword_model_path=str(kws)
                )
        self.assertTrue(report["wake_word"])
        detector = next(item for item in report["checks"] if item["check"] == "Wake-word detector")
        self.assertIn("Sherpa-ONNX", detector["detail"])

    def test_missing_configured_microphone_is_reported(self):
        fake_audio = SimpleNamespace(
            query_devices=lambda: [
                {"name": "Laptop Microphone", "max_input_channels": 1, "hostapi": 0}
            ],
            query_hostapis=lambda _index: {"name": "MME"},
        )
        with tempfile.TemporaryDirectory() as root:
            model = self._model(root)
            with patch("importlib.util.find_spec", return_value=object()), patch.dict(
                "sys.modules", {"sounddevice": fake_audio}
            ):
                result = inspect_voice_setup(str(model), input_device="Windows WASAPI::Bluetooth Headset")
        self.assertFalse(result["listen"])
        self.assertFalse(result["wake_word"])
        microphone = next(item for item in result["checks"] if item["check"] == "Microphone device")
        self.assertFalse(microphone["ready"])
        self.assertIn("was not found", microphone["detail"])

    def test_missing_default_microphone_is_reported(self):
        fake_audio = SimpleNamespace(query_devices=lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("no device")))
        with tempfile.TemporaryDirectory() as root:
            model = self._model(root)
            with patch("importlib.util.find_spec", return_value=object()), patch.dict(
                "sys.modules", {"sounddevice": fake_audio}
            ):
                result = inspect_voice_setup(str(model))
        self.assertFalse(result["listen"])
        self.assertFalse(result["wake_word"])
        self.assertTrue(result["speak"])
        microphone = next(item for item in result["checks"] if item["check"] == "Microphone device")
        self.assertIn("no device", microphone["detail"])

    def test_listen_once_prefers_faster_whisper_when_available(self):
        from array import array
        from vice.voice import listen_once

        class FakeStream:
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def read(self, _size):
                if not hasattr(self, "frames"):
                    self.frames = iter(
                        [array("h", [0] * 480) for _ in range(5)]
                        + [array("h", [1200] * 480) for _ in range(10)]
                        + [array("h", [0] * 480) for _ in range(40)]
                    )
                try:
                    return next(self.frames), False
                except StopIteration:
                    return array("h", [0] * 480), False

        fake_audio = SimpleNamespace(InputStream=lambda **_kwargs: FakeStream())
        ready = []
        with patch.dict("sys.modules", {
            "sounddevice": fake_audio,
            "faster_whisper": SimpleNamespace(),
        }), patch("vice.voice._transcribe_with_faster_whisper", return_value="open notepad") as transcribe:
            result = listen_once(
                "unused-vosk-model", seconds=3, engine="auto",
                on_stream_ready=lambda: ready.append(True),
            )
        self.assertEqual(result, "open notepad")
        self.assertEqual(ready, [True])
        transcribe.assert_called_once()

    def test_faster_whisper_does_not_require_a_vosk_model_for_listening(self):
        fake_audio = SimpleNamespace(
            query_devices=lambda *args, **kwargs: (
                {"name": "Test " + str(kwargs.get("kind", "input"))}
                if kwargs.get("kind") else
                [{"name": "Test input", "max_input_channels": 1, "hostapi": 0}]
            ),
            query_hostapis=lambda _index: {"name": "MME"},
        )
        def fake_spec(module):
            return None if module == "vosk" else object()
        with tempfile.TemporaryDirectory() as root:
            with patch("importlib.util.find_spec", side_effect=fake_spec), patch.dict(
                "sys.modules", {"sounddevice": fake_audio}
            ):
                result = inspect_voice_setup(str(Path(root) / "missing-vosk-model"))
        self.assertTrue(result["listen"])
        self.assertFalse(result["wake_word"])

    def test_missing_keyword_model_disables_wake_word_but_not_faster_whisper(self):
        with tempfile.TemporaryDirectory() as root:
            with patch("importlib.util.find_spec", return_value=object()), patch.dict(
                "sys.modules", {"sounddevice": SimpleNamespace(query_devices=lambda *args, **kwargs: (
                    {"name": "Test"} if kwargs.get("kind") else
                    [{"name": "Test", "max_input_channels": 1, "hostapi": 0}]
                ))}
            ):
                result = inspect_voice_setup(str(Path(root) / "unused"))
        # Full-sentence ASR remains ready; wake-word readiness requires the
        # dedicated Sherpa keyword model and must not depend on a Vosk model.
        self.assertTrue(result["listen"])
        self.assertFalse(result["wake_word"])
        detector = next(item for item in result["checks"] if item["check"] == "Wake-word detector")
        self.assertFalse(detector["ready"])

    def test_vosk_is_rejected_as_a_full_sentence_asr_engine(self):
        from vice.voice import listen_once, VoiceUnavailable

        with self.assertRaisesRegex(VoiceUnavailable, "not supported"):
            listen_once("unused-vosk-model", seconds=3, engine="vosk")


    def test_explicit_faster_whisper_selection_reports_native_load_error(self):
        import builtins
        import sys
        from array import array
        from vice.voice import VoiceUnavailable, listen_once

        class FakeStream:
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def read(self, _size):
                if not hasattr(self, "frames"):
                    self.frames = iter(
                        [array("h", [0] * 480) for _ in range(5)]
                        + [array("h", [1200] * 480) for _ in range(10)]
                        + [array("h", [0] * 480) for _ in range(40)]
                    )
                try:
                    return next(self.frames), False
                except StopIteration:
                    return array("h", [0] * 480), False

        fake_audio = SimpleNamespace(InputStream=lambda **_kwargs: FakeStream())
        real_import = builtins.__import__

        def blocked_import(name, *args, **kwargs):
            if name == "faster_whisper":
                raise OSError(4551, "blocked native DLL")
            return real_import(name, *args, **kwargs)

        with patch.dict(sys.modules, {"sounddevice": fake_audio}), patch(
            "builtins.__import__", side_effect=blocked_import
        ):
            with self.assertRaisesRegex(VoiceUnavailable, "Faster-Whisper failed"):
                listen_once("unused", seconds=3, engine="faster-whisper")



class PushToTalkEndpointRecoveryTests(unittest.TestCase):
    def test_push_to_talk_reopens_stream_after_default_endpoint_change(self):
        import sys
        from array import array
        from types import ModuleType
        from unittest.mock import patch
        from vice.voice import listen_once

        opened_devices = []
        class FakeStream:
            def __init__(self, device):
                self.device = device
            def __enter__(self):
                opened_devices.append(self.device)
                return self
            def __exit__(self, *_args):
                return False

        fake_audio = ModuleType("sounddevice")
        fake_audio.InputStream = lambda **kwargs: FakeStream(kwargs.get("device"))
        class FakeMonitor:
            closed = False
            def close(self):
                self.closed = True
        monitor = FakeMonitor()
        capture_count = {"value": 0}
        reconnecting = []
        stream_opened = []

        def fake_capture(_stream, **kwargs):
            capture_count["value"] += 1
            if capture_count["value"] == 1:
                kwargs["device_changed"].set()
            return array("h", [100] * 480)

        with patch.dict(sys.modules, {
            "sounddevice": fake_audio,
            "faster_whisper": ModuleType("faster_whisper"),
        }), patch(
            "vice.voice.resolve_input_device", side_effect=[3, 7]
        ), patch(
            "vice.core_audio.register_capture_device_notifications",
            side_effect=lambda callback: monitor,
        ), patch(
            "vice.voice._capture_speech_frames", side_effect=fake_capture
        ), patch(
            "vice.voice._transcribe_with_faster_whisper", return_value="hello there"
        ):
            result = listen_once(
                "unused-vosk-model", seconds=3, engine="faster-whisper",
                on_stream_open=lambda: stream_opened.append(True),
                on_stream_reconnecting=reconnecting.append,
            )

        self.assertEqual(result, "hello there")
        self.assertEqual(opened_devices, [3, 7])
        self.assertEqual(stream_opened, [True, True])
        self.assertEqual(
            reconnecting,
            ["Windows default microphone changed; reopening the capture stream."],
        )
        self.assertTrue(monitor.closed)


class SileroVADCaptureTests(unittest.TestCase):
    def test_silero_vad_is_used_when_model_and_runtime_are_available(self):
        class FakeConfig:
            def __init__(self):
                self.silero_vad = SimpleNamespace()

        class FakeVAD:
            def __init__(self):
                self.states = iter([False, True, True, False])

            def create_stream(self):
                class FakeStream:
                    def __init__(self):
                        self.ready = False

                    def accept_waveform(self, _sample_rate, _samples):
                        self.ready = True

                return FakeStream()

            def is_ready(self, stream):
                return stream.ready

            def process(self, stream):
                # Processing consumes the one pending frame, just like the
                # real detector; the capture loop must not spin indefinitely.
                stream.ready = False

            def is_speech_detected(self, _stream):
                return next(self.states, False)

            def empty(self, _stream):
                return True

            def pop(self, _stream):
                return None

            def flush(self, _stream):
                return None

        fake_vad = FakeVAD()
        fake_sherpa = SimpleNamespace(
            VadModelConfig=FakeConfig,
            VoiceActivityDetector=lambda config, buffer_size_in_seconds: fake_vad,
        )

        class FakeSamples(list):
            def __truediv__(self, value):
                return [sample / value for sample in self]

        fake_numpy = SimpleNamespace(
            float32=float,
            asarray=lambda values, dtype=None: FakeSamples(values),
        )

        class FakeAudioStream:
            def read(self, samples):
                return array("h", [20] * samples), False

        with patch.object(Path, "is_file", return_value=True), patch.dict(
            "sys.modules", {"sherpa_onnx": fake_sherpa, "numpy": fake_numpy}
        ):
            captured = voice_module._capture_speech_frames(
                FakeAudioStream(),
                sample_rate=16000,
                frame_ms=30,
                max_seconds=0.3,
                silence_seconds=0.03,
                start_timeout_seconds=0.12,
                vad_model_path=Path("silero_vad.onnx"),
            )
        # The capture loop enforces a 250 ms minimum utterance before it
        # accepts the silence boundary; assert that contract rather than the
        # old 120 ms fixture-specific sample count.
        self.assertGreaterEqual(len(captured), 16000 * 0.25)
        self.assertEqual(len(captured) % 480, 0)

    def test_missing_silero_model_uses_adaptive_rms_fallback(self):
        fallback = array("h", [100, 200])
        with patch.object(Path, "is_file", return_value=False), patch.object(
            voice_module, "_capture_speech_frames_rms", return_value=fallback
        ) as rms:
            result = voice_module._capture_speech_frames(
                object(), vad_model_path=Path("missing-silero.onnx")
            )
        self.assertEqual(result, fallback)
        rms.assert_called_once()

    def test_missing_sherpa_runtime_uses_adaptive_rms_fallback(self):
        fallback = array("h", [300, 400])
        with patch.object(Path, "is_file", return_value=True), patch.dict(
            "sys.modules", {"sherpa_onnx": None}
        ), patch.object(
            voice_module, "_capture_speech_frames_rms", return_value=fallback
        ) as rms:
            result = voice_module._capture_speech_frames(
                object(), vad_model_path=Path("silero_vad.onnx")
            )
        self.assertEqual(result, fallback)
        rms.assert_called_once()

    def test_silero_runtime_processing_failure_falls_back_to_adaptive_rms(self):
        class FakeConfig:
            def __init__(self):
                self.silero_vad = SimpleNamespace()

        class FakeStream:
            def accept_waveform(self, _sample_rate, _samples):
                pass

        class BrokenVAD:
            def create_stream(self):
                return FakeStream()

            def is_ready(self, _stream):
                return True

            def process(self, _stream):
                raise RuntimeError("simulated native VAD failure")

            def is_speech_detected(self, _stream):
                return False

            def empty(self, _stream):
                return True

            def pop(self, _stream):
                return None

            def flush(self, _stream):
                return None

        fake_sherpa = SimpleNamespace(
            VadModelConfig=FakeConfig,
            VoiceActivityDetector=lambda *_args, **_kwargs: BrokenVAD(),
        )
        class FakeSamples(list):
            def __truediv__(self, value):
                return [sample / value for sample in self]

        fake_numpy = SimpleNamespace(
            float32=float,
            asarray=lambda values, dtype=None: FakeSamples(values),
        )
        fallback = array("h", [500, 600])
        class AudioStream:
            def read(self, samples):
                return array("h", [1000] * samples), False

        with patch.object(Path, "is_file", return_value=True), patch.dict(
            "sys.modules", {"sherpa_onnx": fake_sherpa, "numpy": fake_numpy}
        ), patch.object(
            voice_module, "_capture_speech_frames_rms", return_value=fallback
        ) as rms:
            result = voice_module._capture_speech_frames(
                AudioStream(), vad_model_path=Path("silero_vad.onnx")
            )
        self.assertEqual(result, fallback)
        rms.assert_called_once()



class VoiceCaptureCancellationTests(unittest.TestCase):
    def test_rms_capture_stops_before_read_when_cancelled(self):
        import threading

        cancelled = threading.Event()
        cancelled.set()

        class Stream:
            def read(self, _count):
                raise AssertionError("Cancelled capture must not read another microphone frame.")

        result = voice_module._capture_speech_frames_rms(
            Stream(), cancel_event=cancelled
        )
        self.assertEqual(len(result), 0)

    def test_rms_capture_emits_normalized_live_audio_levels(self):
        levels = []

        class ActiveStream:
            def read(self, samples):
                return array("h", [6000] * samples), False

        captured = voice_module._capture_speech_frames_rms(
            ActiveStream(),
            max_seconds=0.3,
            silence_seconds=0.03,
            start_timeout_seconds=0.3,
            on_audio_level=levels.append,
        )
        self.assertGreater(len(captured), 0)
        self.assertGreater(len(levels), 0)
        self.assertTrue(all(0.0 <= level <= 1.0 for level in levels))
        self.assertGreater(max(levels), 0.5)

    def test_stalled_audio_stream_fails_within_watchdog_limit(self):
        class StalledStream:
            @property
            def read_available(self):
                return 0
            def read(self, _count):
                raise AssertionError("A stalled stream must not enter a blocking read.")

        with self.assertRaisesRegex(VoiceUnavailable, "no complete audio block"):
            voice_module._read_audio_frames(
                StalledStream(), 1600, timeout_seconds=0.05
            )

    def test_audio_read_watchdog_returns_promptly_when_cancelled(self):
        import threading

        cancelled = threading.Event()
        cancelled.set()

        class StalledStream:
            @property
            def read_available(self):
                return 0
            def read(self, _count):
                raise AssertionError("Cancelled stream must not block.")

        self.assertEqual(
            voice_module._read_audio_frames(
                StalledStream(), 1600, cancel_event=cancelled
            ),
            (b"", False),
        )



class SpeechControllerStopTests(unittest.TestCase):
    def test_idle_stop_does_not_discard_the_next_piper_utterance(self):
        import sys
        import tempfile
        import threading
        import wave
        from pathlib import Path
        from types import ModuleType, SimpleNamespace
        from unittest.mock import patch
        from vice.voice import SpeechController

        loaded = threading.Event()
        synthesized = threading.Event()
        spoken = []

        class FakeVoice:
            def synthesize_wav(self, text, wav_file, syn_config=None):
                spoken.append(text)
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(16000)
                wav_file.writeframes(b"\\x00\\x00" * 1600)
                synthesized.set()

        piper = ModuleType("piper")
        piper.PiperVoice = SimpleNamespace(
            load=lambda _path: (loaded.set() or FakeVoice())
        )
        piper.SynthesisConfig = lambda **kwargs: kwargs

        winsound = ModuleType("winsound")
        winsound.SND_FILENAME = 1
        winsound.SND_ASYNC = 2
        winsound.SND_PURGE = 4
        winsound.PlaySound = lambda *_args: None

        with tempfile.TemporaryDirectory() as directory:
            model_dir = Path(directory)
            (model_dir / "test-voice.onnx").write_bytes(b"model")
            (model_dir / "test-voice.onnx.json").write_text("{}", encoding="utf-8")
            controller = SpeechController(
                engine_mode="piper",
                piper_voice_id="test-voice",
                piper_models_dir=model_dir,
            )
            try:
                with patch.dict(sys.modules, {"piper": piper, "winsound": winsound}):
                    controller._ensure_worker()
                    self.assertTrue(loaded.wait(2), "Piper worker did not initialize")

                    # Stop Speech is also allowed while idle. It must not leave
                    # a stale cancellation marker that consumes the next response.
                    controller.stop()
                    controller.speak("the next response must be spoken")

                    self.assertTrue(
                        synthesized.wait(2),
                        "The first utterance after an idle stop was discarded",
                    )
                    self.assertEqual(spoken, ["the next response must be spoken."])
            finally:
                controller.shutdown()


    def test_speak_started_during_stop_is_ordered_after_the_stop_barrier(self):
        import sys
        import tempfile
        import threading
        from pathlib import Path
        from types import ModuleType, SimpleNamespace
        from unittest.mock import patch
        from vice.voice import SpeechController

        loaded = threading.Event()
        synthesized = threading.Event()
        spoken = []
        purge_entered = threading.Event()
        release_purge = threading.Event()
        purge_claimed = threading.Event()
        speaker_done = threading.Event()

        class FakeVoice:
            def synthesize_wav(self, text, wav_file, syn_config=None):
                spoken.append(text)
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(16000)
                wav_file.writeframes(b"\\x00\\x00" * 1600)
                synthesized.set()

        def play_sound(sound, *_args):
            if sound is None and not purge_claimed.is_set():
                purge_claimed.set()
                purge_entered.set()
                release_purge.wait(2)

        piper = ModuleType("piper")
        piper.PiperVoice = SimpleNamespace(
            load=lambda _path: (loaded.set() or FakeVoice())
        )
        piper.SynthesisConfig = lambda **kwargs: kwargs
        winsound = ModuleType("winsound")
        winsound.SND_FILENAME = 1
        winsound.SND_ASYNC = 2
        winsound.SND_PURGE = 4
        winsound.PlaySound = play_sound

        with tempfile.TemporaryDirectory() as directory:
            model_dir = Path(directory)
            (model_dir / "test-voice.onnx").write_bytes(b"model")
            (model_dir / "test-voice.onnx.json").write_text("{}", encoding="utf-8")
            controller = SpeechController(
                engine_mode="piper",
                piper_voice_id="test-voice",
                piper_models_dir=model_dir,
            )

            def submit_after_stop_begins():
                controller.speak("the response after stop")
                speaker_done.set()

            try:
                with patch.dict(sys.modules, {"piper": piper, "winsound": winsound}):
                    controller._ensure_worker()
                    self.assertTrue(loaded.wait(2), "Piper worker did not initialize")
                    stopper = threading.Thread(target=controller.stop)
                    stopper.start()
                    self.assertTrue(purge_entered.wait(2), "Stop did not reach audio purge")

                    speaker = threading.Thread(target=submit_after_stop_begins)
                    speaker.start()
                    self.assertFalse(
                        speaker_done.wait(0.05),
                        "A concurrent speak() bypassed the Stop Speech queue lock",
                    )

                    release_purge.set()
                    stopper.join(2)
                    speaker.join(2)
                    self.assertFalse(stopper.is_alive(), "Stop Speech did not finish")
                    self.assertFalse(speaker.is_alive(), "Concurrent speak() did not finish")
                    self.assertTrue(speaker_done.is_set())
                    self.assertTrue(
                        synthesized.wait(2),
                        "The response submitted after Stop Speech was discarded",
                    )
                    self.assertEqual(spoken, ["the response after stop."])
            finally:
                release_purge.set()
                controller.shutdown()

    def test_replaced_utterance_keeps_its_own_completion_callback(self):
        import sys
        import tempfile
        import threading
        from pathlib import Path
        from types import ModuleType, SimpleNamespace
        from unittest.mock import patch
        from vice.voice import SpeechController

        loaded = threading.Event()
        first_synthesis_started = threading.Event()
        release_first_synthesis = threading.Event()
        old_finished = threading.Event()
        new_finished = threading.Event()
        spoken = []

        class FakeVoice:
            def synthesize_wav(self, text, wav_file, syn_config=None):
                spoken.append(text)
                if text.startswith("first"):
                    first_synthesis_started.set()
                    release_first_synthesis.wait(2)
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(16000)
                wav_file.writeframes(b"\\x00\\x00" * 1600)

        piper = ModuleType("piper")
        piper.PiperVoice = SimpleNamespace(
            load=lambda _path: (loaded.set() or FakeVoice())
        )
        piper.SynthesisConfig = lambda **kwargs: kwargs
        winsound = ModuleType("winsound")
        winsound.SND_FILENAME = 1
        winsound.SND_ASYNC = 2
        winsound.SND_PURGE = 4
        winsound.PlaySound = lambda *_args: None

        with tempfile.TemporaryDirectory() as directory:
            model_dir = Path(directory)
            (model_dir / "test-voice.onnx").write_bytes(b"model")
            (model_dir / "test-voice.onnx.json").write_text("{}", encoding="utf-8")
            controller = SpeechController(
                engine_mode="piper",
                piper_voice_id="test-voice",
                piper_models_dir=model_dir,
                on_finished=old_finished.set,
            )
            try:
                with patch.dict(sys.modules, {"piper": piper, "winsound": winsound}):
                    controller.speak("first response")
                    self.assertTrue(loaded.wait(2), "Piper worker did not initialize")
                    self.assertTrue(
                        first_synthesis_started.wait(2),
                        "First utterance did not enter synthesis",
                    )
                    controller.stop()
                    controller._on_finished = new_finished.set
                    controller.speak("replacement response")
                    release_first_synthesis.set()

                    self.assertTrue(
                        old_finished.wait(2),
                        "Cancelled utterance did not finish its own completion callback",
                    )
                    self.assertTrue(
                        new_finished.wait(2),
                        "Replacement utterance did not finish its own completion callback",
                    )
                    self.assertEqual(
                        spoken, ["first response.", "replacement response."]
                    )
            finally:
                release_first_synthesis.set()
                controller.shutdown()

    def test_piper_startup_cleans_only_stale_vice_tts_wavs(self):
        import os
        import tempfile
        import time
        from pathlib import Path
        from unittest.mock import patch
        from vice.voice import SpeechController

        with tempfile.TemporaryDirectory() as directory:
            temp_root = Path(directory)
            now = time.time()
            stale = temp_root / "vice-tts-stale.wav"
            fresh = temp_root / "vice-tts-fresh.wav"
            unrelated = temp_root / "other-audio.wav"
            stale.write_bytes(b"stale")
            fresh.write_bytes(b"fresh")
            unrelated.write_bytes(b"unrelated")
            os.utime(stale, (now - 48 * 60 * 60, now - 48 * 60 * 60))

            controller = SpeechController(
                engine_mode="piper",
                piper_voice_id="missing-model",
                piper_models_dir=temp_root / "models",
            )
            with patch("vice.voice.tempfile.gettempdir", return_value=str(temp_root)):
                self.assertFalse(controller._run_piper())

            self.assertFalse(stale.exists())
            self.assertTrue(fresh.is_file())
            self.assertTrue(unrelated.is_file())

    def test_piper_temporary_wav_is_removed_when_synthesis_raises(self):
        import sys
        import tempfile
        from pathlib import Path
        from types import ModuleType, SimpleNamespace
        from unittest.mock import patch
        from vice.voice import SpeechController

        created_paths = []
        real_named_temporary_file = tempfile.NamedTemporaryFile

        def tracked_temporary_file(*args, **kwargs):
            handle = real_named_temporary_file(*args, **kwargs)
            created_paths.append(Path(handle.name))
            return handle

        class FailingVoice:
            def synthesize_wav(self, _text, wav_file, syn_config=None):
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(16000)
                wav_file.writeframes(b"\\x00\\x00" * 100)
                raise RuntimeError("simulated Piper synthesis failure")

        piper = ModuleType("piper")
        piper.PiperVoice = SimpleNamespace(load=lambda _path: FailingVoice())
        piper.SynthesisConfig = lambda **kwargs: kwargs
        winsound = ModuleType("winsound")
        winsound.SND_FILENAME = 1
        winsound.SND_ASYNC = 2
        winsound.SND_PURGE = 4
        winsound.PlaySound = lambda *_args: None

        with tempfile.TemporaryDirectory() as directory:
            model_dir = Path(directory)
            (model_dir / "test-voice.onnx").write_bytes(b"model")
            (model_dir / "test-voice.onnx.json").write_text("{}", encoding="utf-8")
            controller = SpeechController(
                engine_mode="piper",
                piper_voice_id="test-voice",
                piper_models_dir=model_dir,
            )
            controller._queue.put_nowait("force a synthesis failure")
            try:
                with patch.dict(sys.modules, {"piper": piper, "winsound": winsound}), patch.object(
                    tempfile, "NamedTemporaryFile", side_effect=tracked_temporary_file
                ):
                    self.assertFalse(controller._run_piper())
                self.assertEqual(len(created_paths), 1)
                self.assertFalse(
                    created_paths[0].exists(),
                    "A failed Piper synthesis left its temporary WAV behind",
                )
            finally:
                controller.shutdown()

class MultiChannelCaptureTests(unittest.TestCase):
    def test_selects_stronger_microphone_array_channel(self):
        from array import array
        from vice.voice import _MonoInputStream
        class Stream:
            read_available = 4
            def read(self, count):
                # Four frames: channel 0 is quiet; channel 1 carries speech.
                values = array("h", [100, 12000, 80, 14000, 90, 13000, 110, 11000])
                return values.tobytes(), False
        data, overflowed = _MonoInputStream(Stream(), 2).read(4)
        output = array("h")
        output.frombytes(data)
        self.assertEqual(list(output), [12000, 14000, 13000, 11000])
        self.assertFalse(overflowed)


    def test_accepts_cffi_style_buffer_without_tobytes(self):
        from array import array
        from vice.voice import _MonoInputStream
        class CffiBuffer:
            def __init__(self, payload): self.payload = payload
            def __bytes__(self): return self.payload
        class Stream:
            def read(self, count):
                return CffiBuffer(array("h", [200, 9000, 300, 8000]).tobytes()), False
        data, overflowed = _MonoInputStream(Stream(), 2).read(2)
        output = array("h")
        output.frombytes(data)
        self.assertEqual(list(output), [9000, 8000])
        self.assertFalse(overflowed)

    def test_keeps_mono_capture_unchanged(self):
        from vice.voice import _MonoInputStream
        class Stream:
            def read(self, count):
                return b"\\x01\\x00" * count, True
        data, overflowed = _MonoInputStream(Stream(), 1).read(3)
        self.assertEqual(data, b"\\x01\\x00" * 3)
        self.assertTrue(overflowed)

    def test_selects_stereo_when_device_and_driver_accept_it(self):
        from vice.voice import _select_capture_channels
        class Audio:
            def query_devices(self, device=None, kind=None):
                return {"max_input_channels": 2, "default_samplerate": 48000}
            def check_input_settings(self, **kwargs):
                self.kwargs = kwargs
        audio = Audio()
        self.assertEqual(_select_capture_channels(audio, 4), 2)
        self.assertEqual(audio.kwargs["channels"], 2)

    def test_falls_back_to_mono_when_stereo_is_unsupported(self):
        from vice.voice import _select_capture_channels
        class Audio:
            def query_devices(self, device=None, kind=None):
                return {"max_input_channels": 2, "default_samplerate": 48000}
            def check_input_settings(self, **kwargs):
                raise ValueError("stereo unsupported")
        self.assertEqual(_select_capture_channels(Audio(), 4), 1)

    def test_channel_selection_uses_the_actual_capture_sample_rate(self):
        from vice.voice import _select_capture_channels

        class Audio:
            def __init__(self):
                self.checked_rates = []

            def query_devices(self, device=None, kind=None):
                return {"max_input_channels": 2, "default_samplerate": 48000}

            def check_input_settings(self, **kwargs):
                self.checked_rates.append((kwargs["channels"], kwargs["samplerate"]))
                if kwargs["channels"] == 2 and kwargs["samplerate"] == 16000:
                    raise ValueError("stereo is only supported at 48 kHz")

        audio = Audio()
        self.assertEqual(
            _select_capture_channels(audio, 4, sample_rate=16000), 1
        )
        self.assertEqual(
            _select_capture_channels(audio, 4, sample_rate=48000), 2
        )
        self.assertEqual(
            audio.checked_rates,
            [(2, 16000), (2, 48000)],
        )


if __name__ == "__main__":
    unittest.main()
