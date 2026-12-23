import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from vice.wakeword import (
    FRAME_SAMPLES,
    SAMPLE_RATE,
    WakeWordListener,
    WakeWordUnavailable,
    _create_sherpa_keyword_spotter,
    _create_porcupine_keyword_spotter,
    _is_vice_keyword,
    _model_is_ready,
    _normalize_keyword_result,
    _retry_stream_allowed,
    _sherpa_model_files,
)


class ModelValidationTests(unittest.TestCase):
    def make_model(self, root):
        model = Path(root) / "sherpa-kws"
        model.mkdir()
        for path in _sherpa_model_files(model):
            path.write_bytes(b"fixture")
        (model / "keywords.txt").write_text(
            "v i s :2.0 #0.15 @VICE\nh e y v i s :2.0 #0.12 @HEY_VICE\n", encoding="utf-8"
        )
        return model

    def test_model_requires_all_nonempty_assets_and_both_keywords(self):
        with tempfile.TemporaryDirectory() as root:
            model = self.make_model(root)
            self.assertTrue(_model_is_ready(model))
            (model / "keywords.txt").write_text("v i s @VICE\n", encoding="utf-8")
            self.assertFalse(_model_is_ready(model))

    def test_model_rejects_empty_asset(self):
        with tempfile.TemporaryDirectory() as root:
            model = self.make_model(root)
            (model / "tokens.txt").write_bytes(b"")
            self.assertFalse(_model_is_ready(model))

    def test_creates_single_thread_cpu_streaming_spotter(self):
        captured = {}
        fake = SimpleNamespace(
            KeywordSpotter=lambda **kwargs: captured.update(kwargs) or object()
        )
        with tempfile.TemporaryDirectory() as root:
            model = self.make_model(root)
            spotter = _create_sherpa_keyword_spotter(model, fake)
        self.assertIsNotNone(spotter)
        self.assertEqual(captured["num_threads"], 1)
        self.assertEqual(captured["provider"], "cpu")
        self.assertEqual(captured["sample_rate"], SAMPLE_RATE)
        self.assertIn("epoch-13-avg-2-chunk-8-left-64.int8.onnx", captured["encoder"])
        self.assertIn("epoch-13-avg-2-chunk-8-left-64.onnx", captured["decoder"])
        self.assertIn("epoch-13-avg-2-chunk-8-left-64.int8.onnx", captured["joiner"])
        self.assertEqual(captured["keywords_file"], str(model / "keywords.txt"))

    def test_incomplete_model_fails_with_setup_guidance(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaisesRegex(WakeWordUnavailable, "setup_voice_model"):
                _create_sherpa_keyword_spotter(Path(root), SimpleNamespace(KeywordSpotter=lambda **_: object()))


class PorcupineAdapterTests(unittest.TestCase):
    def test_factory_builds_custom_detector_and_streams_native_frames(self):
        import numpy as np

        captured = {}

        class FakeEngine:
            sample_rate = 16000
            frame_length = 512

            def process(self, frame):
                captured.setdefault("frames", []).append(list(frame))
                return 0

            def delete(self):
                captured["deleted"] = True

        class FakeModule:
            @staticmethod
            def create(**kwargs):
                captured["kwargs"] = kwargs
                return FakeEngine()

        with tempfile.TemporaryDirectory() as root:
            model = Path(root) / "hey-vice_windows.ppn"
            model.write_bytes(b"model")
            detector = _create_porcupine_keyword_spotter(
                "test-access-key", model, sensitivity=0.65,
                porcupine_module=FakeModule,
            )
            stream = detector.create_stream()
            stream.accept_waveform(16000, np.full(1024, 0.1, dtype=np.float32))
            self.assertTrue(detector.is_ready(stream))
            detector.decode_stream(stream)
            self.assertEqual(detector.get_result(stream), "hey vice")
            self.assertEqual(len(captured["frames"][0]), 512)
            self.assertEqual(captured["kwargs"]["sensitivities"], [0.65])
            self.assertEqual(captured["kwargs"]["keyword_paths"], [str(model)])
            detector.reset_stream(stream)
            self.assertFalse(detector.is_ready(stream))
            detector.close()
            self.assertTrue(captured["deleted"])

    def test_factory_sanitizes_provider_exception_text(self):
        class FakeModule:
            @staticmethod
            def create(**_kwargs):
                raise RuntimeError("authentication failed for secret-access-key")

        with tempfile.TemporaryDirectory() as root:
            model = Path(root) / "hey-vice_windows.ppn"
            model.write_bytes(b"model")
            with self.assertRaises(WakeWordUnavailable) as caught:
                _create_porcupine_keyword_spotter(
                    "secret-access-key", model, porcupine_module=FakeModule
                )
        self.assertNotIn("secret-access-key", str(caught.exception))
        self.assertIn("RuntimeError", str(caught.exception))

    def test_factory_requires_access_key_and_custom_model(self):
        with tempfile.TemporaryDirectory() as root:
            model = Path(root) / "missing.ppn"
            with self.assertRaisesRegex(WakeWordUnavailable, "stored Picovoice AccessKey"):
                _create_porcupine_keyword_spotter("", model)
            model.write_bytes(b"model")
            with self.assertRaisesRegex(WakeWordUnavailable, "sensitivity"):
                _create_porcupine_keyword_spotter(
                    "test-key", model, sensitivity=1.5,
                    porcupine_module=SimpleNamespace(create=lambda **_: object()),
                )

    def test_listener_requires_porcupine_key_and_model_when_explicitly_selected(self):
        listener = WakeWordListener(
            "unused",
            detector_engine="porcupine",
            porcupine_access_key="",
            porcupine_keyword_path="missing.ppn",
        )
        with self.assertRaisesRegex(WakeWordUnavailable, "Porcupine requires"):
            listener.start(lambda: None)
        self.assertEqual(listener.state, "ERROR")



class PCMFrameNormalizationTests(unittest.TestCase):
    def test_accepts_supported_bytes_and_array_buffer_types(self):
        from array import array
        from vice.wakeword import _normalize_pcm16_frame

        payload = b"\x01\x00" * FRAME_SAMPLES
        samples = array("h", [1] * FRAME_SAMPLES)

        class ByteCoercible:
            def __bytes__(self):
                return payload

        for value in (
            payload,
            bytearray(payload),
            memoryview(payload),
            samples,
            ByteCoercible(),
        ):
            with self.subTest(buffer_type=type(value).__name__):
                self.assertEqual(
                    _normalize_pcm16_frame(value, FRAME_SAMPLES), payload
                )

    def test_empty_read_remains_a_no_frame_signal(self):
        from vice.wakeword import _normalize_pcm16_frame

        self.assertEqual(_normalize_pcm16_frame(b"", FRAME_SAMPLES), b"")

    def test_rejects_non_buffer_values_with_actionable_error(self):
        from vice.wakeword import _normalize_pcm16_frame

        for value in (None, object()):
            with self.subTest(buffer_type=type(value).__name__):
                with self.assertRaisesRegex(ValueError, "not bytes-compatible"):
                    _normalize_pcm16_frame(value, FRAME_SAMPLES)

    def test_rejects_odd_length_pcm_instead_of_silently_truncating(self):
        from vice.wakeword import _normalize_pcm16_frame

        with self.assertRaisesRegex(ValueError, "not aligned to 16-bit PCM"):
            _normalize_pcm16_frame(b"\x00" * (FRAME_SAMPLES * 2 - 1), FRAME_SAMPLES)

    def test_rejects_short_or_oversized_frames(self):
        from vice.wakeword import _normalize_pcm16_frame

        for payload in (
            b"\x00" * (FRAME_SAMPLES * 2 - 2),
            b"\x00" * (FRAME_SAMPLES * 2 + 2),
        ):
            with self.subTest(size=len(payload)):
                with self.assertRaisesRegex(ValueError, "expected exactly"):
                    _normalize_pcm16_frame(payload, FRAME_SAMPLES)


class KeywordResultTests(unittest.TestCase):
    def test_normalizes_supported_sherpa_result_shapes(self):
        self.assertEqual(_normalize_keyword_result(" VICE "), "vice")
        self.assertEqual(_normalize_keyword_result("HEY_VICE"), "hey vice")
        self.assertEqual(_normalize_keyword_result({"keyword": "HEY VICE"}), "hey vice")
        self.assertEqual(_normalize_keyword_result(SimpleNamespace(keyword="VICE")), "vice")

    def test_accepts_only_configured_keywords(self):
        self.assertTrue(_is_vice_keyword("VICE"))
        self.assertTrue(_is_vice_keyword("hey vice"))
        self.assertFalse(_is_vice_keyword("device"))
        self.assertFalse(_is_vice_keyword("advice"))
        self.assertFalse(_is_vice_keyword("hello vice assistant"))
        self.assertFalse(_is_vice_keyword(""))
        self.assertFalse(_is_vice_keyword(None))


class LifecycleTests(unittest.TestCase):
    def test_initial_state_is_stopped_and_not_listening(self):
        listener = WakeWordListener("unused", keyword_model_path="unused")
        self.assertEqual(listener.state, "STOPPED")
        self.assertFalse(listener.is_alive)
        self.assertFalse(listener.listening)
        self.assertFalse(listener.status["stream_open"])
        self.assertFalse(listener.stop_requested)

    def test_invalid_model_fails_before_creating_worker(self):
        errors = []
        listener = WakeWordListener("unused", keyword_model_path="missing")
        with self.assertRaises(WakeWordUnavailable):
            listener.start(lambda: None, on_error=errors.append)
        self.assertEqual(listener.state, "ERROR")
        self.assertFalse(listener.is_alive)
        self.assertEqual(len(errors), 1)

    def test_start_requires_callable_callback(self):
        listener = WakeWordListener("unused", keyword_model_path="unused")
        with self.assertRaises(TypeError):
            listener.start(None)

    def test_only_16khz_model_rate_is_accepted(self):
        with self.assertRaises(ValueError):
            WakeWordListener("unused", sample_rate=48000)

    def test_retry_policy_is_bounded_and_rejects_invalid_values(self):
        self.assertTrue(_retry_stream_allowed(1, True))
        self.assertTrue(_retry_stream_allowed(3, False))
        self.assertFalse(_retry_stream_allowed(0, True))
        self.assertFalse(_retry_stream_allowed(4, True))
        self.assertFalse(_retry_stream_allowed(99, False))
        self.assertFalse(_retry_stream_allowed("invalid", True))

    def test_start_is_idempotent_while_listener_worker_is_starting(self):
        from unittest.mock import patch

        created = []
        class FakeThread:
            def __init__(self, target, **kwargs):
                self.target = target
                self.kwargs = kwargs
                self.started = False
                created.append(self)
            def start(self):
                self.started = True
            def is_alive(self):
                return self.started

        listener = WakeWordListener("unused", keyword_model_path="unused")
        with patch("vice.wakeword._model_is_ready", return_value=True), patch(
            "vice.wakeword.threading.Thread", FakeThread
        ):
            self.assertTrue(listener.start(lambda: None))
            first_worker = listener._thread
            self.assertFalse(listener.start(lambda: None))
        self.assertEqual(len(created), 1)
        self.assertIs(listener._thread, first_worker)
        self.assertTrue(first_worker.started)

    def test_stop_is_idempotent_and_sets_stop_requested(self):
        listener = WakeWordListener("unused", keyword_model_path="unused")
        listener.stop()
        listener.stop()
        self.assertTrue(listener.stop_requested)
        self.assertEqual(listener.state, "STOPPED")

    def test_status_snapshot_is_a_copy(self):
        listener = WakeWordListener("unused", keyword_model_path="unused")
        snapshot = listener.status
        snapshot["state"] = "CORRUPTED"
        self.assertEqual(listener.state, "STOPPED")

    def test_cleanup_stop_does_not_erase_terminal_error_state(self):
        listener = WakeWordListener("unused", keyword_model_path="unused")
        listener._set_status("ERROR", error="simulated capture failure")
        listener.stop(wait=True)
        self.assertEqual(listener.state, "ERROR")
        self.assertIn("simulated capture failure", listener.status["last_error"])



class RuntimeDetectionTests(unittest.TestCase):
    def test_cpu_detector_opens_stream_resamples_and_triggers_exact_keyword(self):
        import sys
        import threading
        from contextlib import ExitStack
        from types import ModuleType
        from unittest.mock import patch
        from vice import voice

        with tempfile.TemporaryDirectory() as root:
            model = ModelValidationTests().make_model(root)
            opened = {}
            resampled = {}
            ready = threading.Event()
            woke = threading.Event()
            errors = []
            detector_names = []

            class ByteCoercibleFrame:
                def __init__(self, payload):
                    self.payload = payload
                def __bytes__(self):
                    return self.payload
                def __len__(self):
                    return len(self.payload)
                def __getitem__(self, _slice):
                    # Deliberately has no buffer protocol: the production code
                    # must use the normalized bytes() result, not this wrapper.
                    return self

            class FakeNativeStream:
                def __enter__(self):
                    return self
                def __exit__(self, *_args):
                    return False
                def read(self, count):
                    return (b"\x00\x00" * count, False)

            class FakeResampledStream:
                def __init__(self, stream, *, input_rate, output_rate):
                    resampled.update(input_rate=input_rate, output_rate=output_rate)
                    self.stream = stream
                def read(self, count):
                    self.stream.read(count * 3)
                    return (ByteCoercibleFrame(b"\x00\x00" * count), False)

            class FakeSamples:
                size = FRAME_SAMPLES
                def astype(self, _dtype):
                    return self
                def __truediv__(self, _value):
                    return self

            fake_numpy = ModuleType("numpy")
            fake_numpy.int16 = object()
            fake_numpy.float32 = object()
            fake_numpy.frombuffer = lambda _data, dtype=None: FakeSamples()

            class FakeKeywordStream:
                def __init__(self):
                    self.sample_rate = None
                def accept_waveform(self, sample_rate, _samples):
                    self.sample_rate = sample_rate

            class FakeSpotter:
                def __init__(self):
                    self.decode_count = 0
                    self.reset_count = 0
                    self.result = ""
                def create_stream(self):
                    return FakeKeywordStream()
                def is_ready(self, _stream):
                    return self.decode_count < 2
                def decode_stream(self, _stream):
                    self.decode_count += 1
                    # The first decode produces a valid result; the next would
                    # clear it. VICE must inspect/reset immediately after decode 1.
                    self.result = "HEY VICE" if self.decode_count == 1 else ""
                def get_result(self, _stream):
                    return self.result
                def reset_stream(self, _stream):
                    self.reset_count += 1
                    self.result = ""

            spotter = FakeSpotter()
            fake_sherpa = ModuleType("sherpa_onnx")
            fake_sherpa.KeywordSpotter = lambda **_kwargs: spotter

            fake_audio = ModuleType("sounddevice")
            devices = [{
                "name": "Fake microphone",
                "max_input_channels": 1,
                "default_samplerate": 48000.0,
                "hostapi": 0,
            }]
            def query_devices(device=None, kind=None):
                if kind == "input":
                    return dict(devices[0])
                return devices if device is None else devices[int(device)]
            fake_audio.query_devices = query_devices
            fake_audio.query_hostapis = lambda _index: {"name": "Windows WASAPI"}
            def raw_input_stream(**kwargs):
                opened.update(kwargs)
                return FakeNativeStream()
            fake_audio.RawInputStream = raw_input_stream

            listener = WakeWordListener(
                str(Path(root) / "unused"),
                input_device="0",
                keyword_model_path=str(model),
            )
            with ExitStack() as stack:
                stack.enter_context(patch.dict(sys.modules, {
                    "numpy": fake_numpy,
                    "sherpa_onnx": fake_sherpa,
                    "sounddevice": fake_audio,
                }))
                stack.enter_context(patch.object(voice, "resolve_input_device", return_value=0))
                stack.enter_context(patch.object(voice, "_select_capture_sample_rate", return_value=48000))
                stack.enter_context(patch.object(voice, "_ResampledInputStream", FakeResampledStream))
                stack.enter_context(patch.object(
                    voice, "_read_audio_frames",
                    side_effect=lambda stream, count, **_kwargs: stream.read(count),
                ))
                stack.enter_context(patch(
                    "vice.core_audio.register_capture_device_notifications", return_value=None
                ))
                listener.start(
                    woke.set,
                    on_error=errors.append,
                    on_ready=ready.set,
                    on_detector=detector_names.append,
                )
                self.assertTrue(ready.wait(3), f"Listener did not become ready: {errors!r}")
                self.assertTrue(woke.wait(3), f"Wake word did not trigger: {errors!r}")
                listener.stop(wait=True, timeout=2)

            self.assertEqual(opened["samplerate"], 48000)
            self.assertEqual(opened["blocksize"], FRAME_SAMPLES * 3)
            self.assertEqual(resampled, {"input_rate": 48000, "output_rate": SAMPLE_RATE})
            self.assertEqual(detector_names, ["Sherpa-ONNX CPU KWS"])
            self.assertEqual(listener.status["state"], "TRIGGERED")
            self.assertGreaterEqual(listener.status["audio_frames"], 1)
            self.assertEqual(spotter.decode_count, 1)
            self.assertEqual(spotter.reset_count, 1)
            self.assertEqual(errors, [])

    def test_porcupine_uses_native_32ms_frames_and_shared_capture_handoff(self):
        import sys
        import threading
        from contextlib import ExitStack
        from types import ModuleType
        from unittest.mock import patch
        from vice import voice

        with tempfile.TemporaryDirectory() as root:
            model = Path(root) / "hey-vice_windows.ppn"
            model.write_bytes(b"test model")
            opened = {}
            ready = threading.Event()
            woke = threading.Event()
            errors = []
            detector_names = []

            class FakeNativeStream:
                def __enter__(self):
                    return self
                def __exit__(self, *_args):
                    return False
                def read(self, count):
                    return b"\x00\x00" * count, False

            class FakePorcupine:
                sample_rate = 16000
                frame_length = 512
                deleted = False
                def process(self, frame):
                    self.last_frame_size = len(frame)
                    return 0
                def delete(self):
                    self.deleted = True

            engine = FakePorcupine()
            fake_porcupine = ModuleType("pvporcupine")
            fake_porcupine.create = lambda **_kwargs: engine

            fake_audio = ModuleType("sounddevice")
            devices = [{
                "name": "Fake microphone",
                "max_input_channels": 1,
                "default_samplerate": 16000.0,
                "hostapi": 0,
            }]
            def query_devices(device=None, kind=None):
                if kind == "input":
                    return dict(devices[0])
                return devices if device is None else devices[int(device)]
            fake_audio.query_devices = query_devices
            fake_audio.query_hostapis = lambda _index: {"name": "Windows WASAPI"}
            def raw_input_stream(**kwargs):
                opened.update(kwargs)
                return FakeNativeStream()
            fake_audio.RawInputStream = raw_input_stream

            listener = WakeWordListener(
                str(Path(root) / "unused"),
                input_device="0",
                detector_engine="porcupine",
                porcupine_access_key="test-access-key",
                porcupine_keyword_path=str(model),
            )
            with ExitStack() as stack:
                stack.enter_context(patch.dict(sys.modules, {
                    "pvporcupine": fake_porcupine,
                    "sounddevice": fake_audio,
                }))
                stack.enter_context(patch.object(voice, "resolve_input_device", return_value=0))
                stack.enter_context(patch.object(voice, "_select_capture_sample_rate", return_value=16000))
                stack.enter_context(patch.object(
                    voice, "_read_audio_frames",
                    side_effect=lambda stream, count, **_kwargs: stream.read(count),
                ))
                stack.enter_context(patch(
                    "vice.core_audio.register_capture_device_notifications", return_value=None
                ))
                listener.start(
                    woke.set,
                    on_error=errors.append,
                    on_ready=ready.set,
                    on_detector=detector_names.append,
                )
                self.assertTrue(ready.wait(3), f"Porcupine listener did not become ready: {errors!r}")
                self.assertTrue(woke.wait(3), f"Porcupine did not trigger: {errors!r}")
                listener.stop(wait=True, timeout=2)

            self.assertEqual(opened["samplerate"], 16000)
            self.assertEqual(opened["blocksize"], 512)
            self.assertEqual(detector_names, ["Picovoice Porcupine"])
            self.assertEqual(engine.last_frame_size, 512)
            self.assertTrue(engine.deleted)
            self.assertEqual(listener.status["state"], "TRIGGERED")
            self.assertEqual(errors, [])

    def test_listener_reopens_on_core_audio_default_device_change(self):
        import sys
        import threading
        from contextlib import ExitStack
        from types import ModuleType
        from unittest.mock import patch
        from vice import voice

        with tempfile.TemporaryDirectory() as root:
            model = ModelValidationTests().make_model(root)
            opened_devices = []
            read_count = {"value": 0}
            ready = threading.Event()
            woke = threading.Event()
            ready_devices = []
            reconnect_messages = []

            class FakeNativeStream:
                def __enter__(self):
                    return self
                def __exit__(self, *_args):
                    return False

            class FakeKeywordStream:
                def accept_waveform(self, *_args):
                    pass

            class FakeSpotter:
                def __init__(self):
                    self.decoded = False
                    self.result = ""
                def create_stream(self):
                    return FakeKeywordStream()
                def is_ready(self, _stream):
                    return bool(opened_devices and opened_devices[-1] == 7 and not self.decoded)
                def decode_stream(self, _stream):
                    self.decoded = True
                    self.result = "VICE"
                def get_result(self, _stream):
                    return self.result
                def reset_stream(self, _stream):
                    self.result = ""

            spotter = FakeSpotter()
            fake_numpy = ModuleType("numpy")
            fake_numpy.int16 = object()
            fake_numpy.float32 = object()
            class FakeSamples:
                size = FRAME_SAMPLES
                def astype(self, _dtype):
                    return self
                def __truediv__(self, _value):
                    return self
            fake_numpy.frombuffer = lambda *_args, **_kwargs: FakeSamples()

            fake_sherpa = ModuleType("sherpa_onnx")
            fake_sherpa.KeywordSpotter = lambda **_kwargs: spotter
            fake_audio = ModuleType("sounddevice")
            devices = [
                {"name": f"Mic {index}", "max_input_channels": 1,
                 "default_samplerate": 16000.0, "hostapi": 0}
                for index in range(8)
            ]
            fake_audio.query_devices = lambda device=None, kind=None: (
                dict(devices[0]) if kind == "input" else
                devices if device is None else devices[int(device)]
            )
            fake_audio.query_hostapis = lambda _index: {"name": "Windows WASAPI"}
            def open_stream(**kwargs):
                opened_devices.append(kwargs["device"])
                return FakeNativeStream()
            fake_audio.RawInputStream = open_stream

            listener = WakeWordListener(
                str(Path(root) / "unused"),
                input_device="default",
                keyword_model_path=str(model),
            )
            def read_frame(_stream, count, **_kwargs):
                read_count["value"] += 1
                if read_count["value"] == 1:
                    listener._device_changed.set()
                    return b"", False
                return b"\x00\x00" * count, False

            class FakeMonitor:
                closed = False
                def close(self):
                    self.closed = True
            monitor = FakeMonitor()
            with ExitStack() as stack:
                stack.enter_context(patch.dict(sys.modules, {
                    "numpy": fake_numpy, "sherpa_onnx": fake_sherpa,
                    "sounddevice": fake_audio,
                }))
                stack.enter_context(patch.object(
                    voice, "resolve_input_device", side_effect=[3, 7]
                ))
                stack.enter_context(patch.object(
                    voice, "_select_capture_sample_rate", return_value=16000
                ))
                stack.enter_context(patch.object(
                    voice, "_read_audio_frames", side_effect=read_frame
                ))
                stack.enter_context(patch(
                    "vice.core_audio.register_capture_device_notifications",
                    return_value=monitor,
                ))
                def on_ready():
                    ready_devices.append(listener.status["input_device"])
                    ready.set()

                listener.start(
                    woke.set,
                    on_ready=on_ready,
                    on_reconnecting=reconnect_messages.append,
                )
                self.assertTrue(ready.wait(3))
                self.assertTrue(woke.wait(3))
                listener.stop(wait=True, timeout=2)

            self.assertEqual(opened_devices, [3, 7])
            self.assertEqual(ready_devices, ["Mic 7"])
            self.assertEqual(len(reconnect_messages), 1)
            self.assertIn("changed", reconnect_messages[0].casefold())
            self.assertTrue(monitor.closed)
            self.assertEqual(listener.status["state"], "TRIGGERED")

    def test_stream_open_without_audio_frames_never_announces_ready(self):
        import sys
        import threading
        from contextlib import ExitStack
        from types import ModuleType
        from unittest.mock import patch
        from vice import voice

        with tempfile.TemporaryDirectory() as root:
            model = ModelValidationTests().make_model(root)
            attempts = []
            errors = []
            failed = threading.Event()
            ready = threading.Event()
            status_snapshots = []

            class FakeNativeStream:
                def __enter__(self):
                    return self
                def __exit__(self, *_args):
                    return False

            class FakeKeywordStream:
                def accept_waveform(self, *_args):
                    pass

            class FakeSpotter:
                def create_stream(self):
                    return FakeKeywordStream()
                def is_ready(self, _stream):
                    return False
                def decode_stream(self, _stream):
                    pass
                def get_result(self, _stream):
                    return ""

            fake_numpy = ModuleType("numpy")
            fake_numpy.int16 = object()
            fake_numpy.float32 = object()
            fake_sherpa = ModuleType("sherpa_onnx")
            fake_sherpa.KeywordSpotter = lambda **_kwargs: FakeSpotter()
            fake_audio = ModuleType("sounddevice")
            devices = [{
                "name": "Silent microphone", "max_input_channels": 1,
                "default_samplerate": 16000.0, "hostapi": 0,
            }]
            fake_audio.query_devices = lambda device=None, kind=None: (
                dict(devices[0]) if kind == "input" else
                devices if device is None else devices[int(device)]
            )
            fake_audio.query_hostapis = lambda _index: {"name": "Windows WASAPI"}

            def open_stream(**_kwargs):
                attempts.append(1)
                return FakeNativeStream()

            fake_audio.RawInputStream = open_stream
            listener = WakeWordListener(
                str(Path(root) / "unused"),
                input_device="default",
                keyword_model_path=str(model),
            )
            listener.first_frame_timeout_seconds = 0.01

            def read_empty(_stream, _count, **_kwargs):
                return b"", False

            with ExitStack() as stack:
                stack.enter_context(patch.dict(sys.modules, {
                    "numpy": fake_numpy, "sherpa_onnx": fake_sherpa,
                    "sounddevice": fake_audio,
                }))
                stack.enter_context(patch.object(voice, "resolve_input_device", return_value=0))
                stack.enter_context(patch.object(voice, "_select_capture_sample_rate", return_value=16000))
                stack.enter_context(patch.object(voice, "_read_audio_frames", side_effect=read_empty))
                stack.enter_context(patch(
                    "vice.core_audio.register_capture_device_notifications", return_value=None
                ))
                stack.enter_context(patch("vice.wakeword._retry_stream_allowed", side_effect=lambda count: count < 2))
                stack.enter_context(patch("vice.wakeword.MAX_RETRY_DELAY_SECONDS", 0.01))
                listener.start(
                    lambda: None,
                    on_ready=ready.set,
                    on_error=lambda message: (errors.append(message), failed.set()),
                    on_status=status_snapshots.append,
                )
                self.assertTrue(failed.wait(3))
                listener._thread.join(timeout=2)

            self.assertFalse(ready.is_set())
            self.assertTrue(any(item.get("stream_open") for item in status_snapshots))
            self.assertFalse(listener.status["stream_open"])
            self.assertEqual(len(attempts), 2)
            self.assertEqual(listener.status["state"], "ERROR")
            self.assertTrue(errors)
            self.assertIn("could not be reopened", errors[0].casefold())

    def test_listener_stops_after_three_failed_stream_retries(self):
        import sys
        import threading
        from contextlib import ExitStack
        from types import ModuleType
        from unittest.mock import patch
        from vice import voice

        with tempfile.TemporaryDirectory() as root:
            model = ModelValidationTests().make_model(root)
            attempts = []
            errors = []
            failed = threading.Event()
            fake_numpy = ModuleType("numpy")
            fake_sherpa = ModuleType("sherpa_onnx")
            fake_sherpa.KeywordSpotter = lambda **_kwargs: SimpleNamespace(
                create_stream=lambda: object()
            )
            fake_audio = ModuleType("sounddevice")
            fake_audio.query_devices = lambda device=None, kind=None: [
                {"name": "Test mic", "max_input_channels": 1,
                 "default_samplerate": 16000.0, "hostapi": 0}
            ]
            fake_audio.query_hostapis = lambda _index: {"name": "Windows WASAPI"}
            def fail_open(**_kwargs):
                attempts.append(1)
                raise OSError("simulated microphone open failure")
            fake_audio.RawInputStream = fail_open

            listener = WakeWordListener(
                str(Path(root) / "unused"),
                input_device="default",
                keyword_model_path=str(model),
            )
            with ExitStack() as stack:
                stack.enter_context(patch.dict(sys.modules, {
                    "numpy": fake_numpy, "sherpa_onnx": fake_sherpa,
                    "sounddevice": fake_audio,
                }))
                stack.enter_context(patch.object(
                    voice, "resolve_input_device", return_value=0
                ))
                stack.enter_context(patch.object(
                    voice, "_select_capture_sample_rate", return_value=16000
                ))
                stack.enter_context(patch(
                    "vice.core_audio.register_capture_device_notifications",
                    return_value=None,
                ))
                listener.start(
                    lambda: None,
                    on_error=lambda message: (errors.append(message), failed.set()),
                )
                self.assertTrue(failed.wait(8), f"Listener did not fail safely: {errors!r}")
                listener.stop(wait=True, timeout=2)

            self.assertEqual(len(attempts), 4)  # initial open plus three retries
            self.assertEqual(listener.status["state"], "ERROR")
            self.assertEqual(len(errors), 1)
            self.assertIn("after 3 recovery attempts", errors[0])


if __name__ == "__main__":
    unittest.main()
