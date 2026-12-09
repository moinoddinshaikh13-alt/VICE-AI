import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from vice.voice import (
    _vosk_supports_language, normalize_asr_language, inspect_voice_setup,
    list_input_devices, resolve_input_device, VoiceUnavailable,
)


class VoiceReadinessTests(unittest.TestCase):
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
            with self.assertRaisesRegex(VoiceUnavailable, "WASAPI capture devices"):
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

    def test_vosk_fallback_is_restricted_to_explicit_english(self):
        self.assertTrue(_vosk_supports_language("en"))
        self.assertTrue(_vosk_supports_language("English"))
        self.assertTrue(_vosk_supports_language("en-US"))
        self.assertFalse(_vosk_supports_language("auto"))
        self.assertFalse(_vosk_supports_language("hi"))
        self.assertFalse(_vosk_supports_language("mr"))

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
            with patch("importlib.util.find_spec", return_value=object()), patch.dict(
                "sys.modules", {"sounddevice": fake_audio}
            ):
                result = inspect_voice_setup(str(model))
        self.assertTrue(result["listen"])
        self.assertTrue(result["wake_word"])
        self.assertTrue(result["speak"])
        self.assertTrue(all(item["ready"] for item in result["checks"]))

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
        with patch.dict("sys.modules", {
            "sounddevice": fake_audio,
            "faster_whisper": SimpleNamespace(),
        }), patch("vice.voice._transcribe_with_faster_whisper", return_value="open notepad") as transcribe:
            result = listen_once("unused-vosk-model", seconds=3, engine="auto")
        self.assertEqual(result, "open notepad")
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

    def test_incomplete_vosk_model_disables_wake_word_but_not_faster_whisper(self):
        with tempfile.TemporaryDirectory() as root:
            with patch("importlib.util.find_spec", return_value=object()), patch.dict(
                "sys.modules", {"sounddevice": SimpleNamespace(query_devices=lambda *args, **kwargs: (
                    {"name": "Test"} if kwargs.get("kind") else
                    [{"name": "Test", "max_input_channels": 1, "hostapi": 0}]
                ))}
            ):
                result = inspect_voice_setup(str(Path(root) / "empty-model"))
        # Faster-Whisper is available in this mocked setup, so push-to-talk
        # remains ready even though the separate Vosk wake-word model is absent.
        self.assertTrue(result["listen"])
        self.assertFalse(result["wake_word"])
        model = next(item for item in result["checks"] if item["check"] == "Vosk model")
        self.assertFalse(model["ready"])


    def test_auto_engine_falls_back_to_vosk_when_faster_whisper_dll_is_blocked(self):
        import builtins
        import json
        import sys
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

        class FakeRecognizer:
            def __init__(self, _model, _rate):
                pass
            def AcceptWaveform(self, _audio):
                return True
            def FinalResult(self):
                return json.dumps({"text": "open notepad"})

        fake_audio = SimpleNamespace(InputStream=lambda **_kwargs: FakeStream())
        fake_vosk = SimpleNamespace(
            Model=lambda _path: object(),
            KaldiRecognizer=FakeRecognizer,
        )
        real_import = builtins.__import__

        def blocked_import(name, *args, **kwargs):
            if name == "faster_whisper":
                raise OSError(4551, "Application Control policy blocked ctranslate2.dll")
            return real_import(name, *args, **kwargs)

        with tempfile.TemporaryDirectory() as root:
            model_path = Path(root) / "vosk-model"
            model_path.mkdir()
            with patch.dict(sys.modules, {"sounddevice": fake_audio, "vosk": fake_vosk}), patch(
                "builtins.__import__", side_effect=blocked_import
            ):
                result = listen_once(
                    str(model_path), seconds=3, engine="auto", language="en"
                )

        self.assertEqual(result, "open notepad")

    def test_auto_engine_falls_back_to_vosk_when_whisper_initialization_fails(self):
        import sys
        import json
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

        class FakeRecognizer:
            def __init__(self, _model, _rate):
                pass
            def AcceptWaveform(self, _audio):
                return True
            def FinalResult(self):
                return json.dumps({"text": "fallback works"})

        fake_audio = SimpleNamespace(InputStream=lambda **_kwargs: FakeStream())
        fake_vosk = SimpleNamespace(
            Model=lambda _path: object(),
            KaldiRecognizer=FakeRecognizer,
        )
        with tempfile.TemporaryDirectory() as root:
            model_path = Path(root) / "vosk-model"
            model_path.mkdir()
            with patch.dict(sys.modules, {
                "sounddevice": fake_audio,
                "faster_whisper": SimpleNamespace(),
                "vosk": fake_vosk,
            }), patch(
                "vice.voice._transcribe_with_faster_whisper",
                side_effect=OSError(4551, "blocked native DLL"),
            ):
                result = listen_once(
                    str(model_path), seconds=3, engine="auto", language="en"
                )

        self.assertEqual(result, "fallback works")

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
            with self.assertRaisesRegex(VoiceUnavailable, "could not be loaded or run"):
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
                "unused-vosk-model", seconds=3, engine="faster-whisper"
            )

        self.assertEqual(result, "hello there")
        self.assertEqual(opened_devices, [3, 7])
        self.assertTrue(monitor.closed)


if __name__ == "__main__":
    unittest.main()
