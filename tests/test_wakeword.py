import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from vice.wakeword import (
    _create_sherpa_keyword_spotter,
    _has_wake_word,
    _sherpa_model_files,
    WakeWordListener,
)


class SherpaWakeWordModelTests(unittest.TestCase):
    def _model(self, root):
        model = Path(root) / "sherpa-kws"
        model.mkdir()
        for path in _sherpa_model_files(model):
            path.write_bytes(b"fixture")
        return model

    def test_creates_cpu_spotter_with_streaming_low_latency_model(self):
        captured = {}
        fake_sherpa = SimpleNamespace(
            KeywordSpotter=lambda **kwargs: captured.update(kwargs) or object()
        )
        with tempfile.TemporaryDirectory() as root:
            model = self._model(root)
            spotter = _create_sherpa_keyword_spotter(model, fake_sherpa)
        self.assertIsNotNone(spotter)
        self.assertEqual(captured["num_threads"], 1)
        self.assertEqual(captured["sample_rate"], 16000)
        self.assertEqual(captured["provider"], "cpu")
        self.assertEqual(captured["keywords_threshold"], 0.25)
        self.assertTrue(captured["encoder"].endswith("chunk-8-left-64.int8.onnx"))

    def test_incomplete_sherpa_model_is_rejected(self):
        fake_sherpa = SimpleNamespace(KeywordSpotter=lambda **kwargs: object())
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaisesRegex(Exception, "incomplete"):
                _create_sherpa_keyword_spotter(Path(root), fake_sherpa)


class SherpaWakeWordRuntimeTests(unittest.TestCase):
    def test_listener_uses_sherpa_model_without_requiring_vosk(self):
        import sys
        import threading
        from types import ModuleType
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as root:
            model = Path(root) / "sherpa-kws"
            model.mkdir()
            for path in _sherpa_model_files(model):
                path.write_bytes(b"fixture")

            class FakeStream:
                def __enter__(self):
                    return self
                def __exit__(self, *_args):
                    return False
                def read(self, count):
                    return (b"\\x00\\x00" * count, False)

            class FakeKeywordStream:
                def __init__(self):
                    self.pending = True

                def accept_waveform(self, _sample_rate, _samples):
                    self.pending = True

            class FakeSpotter:
                def create_stream(self):
                    return FakeKeywordStream()
                def is_ready(self, stream):
                    return stream.pending
                def decode_stream(self, stream):
                    stream.pending = False
                def get_result(self, _stream):
                    return "VICE"

            fake_audio = ModuleType("sounddevice")
            fake_audio.RawInputStream = lambda **_kwargs: FakeStream()
            fake_sherpa = ModuleType("sherpa_onnx")
            fake_sherpa.KeywordSpotter = lambda **_kwargs: FakeSpotter()

            class FakeSamples:
                def astype(self, _dtype):
                    return self
                def __truediv__(self, _value):
                    return self

            fake_numpy = ModuleType("numpy")
            fake_numpy.int16 = object()
            fake_numpy.float32 = object()
            fake_numpy.frombuffer = lambda _data, dtype=None: FakeSamples()
            woke = threading.Event()
            ready = threading.Event()
            errors = []
            detector_modes = []
            listener = WakeWordListener(
                str(Path(root) / "missing-vosk"),
                keyword_model_path=str(model),
            )
            with patch("vice.core_audio.get_default_capture_endpoint", return_value=None), patch.dict(
                sys.modules,
                {
                    "sounddevice": fake_audio,
                    "sherpa_onnx": fake_sherpa,
                    "numpy": fake_numpy,
                },
            ):
                try:
                    listener.start(
                        woke.set,
                        on_error=errors.append,
                        on_ready=ready.set,
                        on_detector=detector_modes.append,
                    )
                    self.assertTrue(
                        ready.wait(3),
                        f"Wake-word listener did not become ready; errors: {errors!r}",
                    )
                    self.assertEqual(detector_modes, ["Sherpa ONNX KWS"])
                    self.assertTrue(
                        woke.wait(3),
                        f"Sherpa listener became ready but did not detect the fake wake word; errors: {errors!r}",
                    )
                finally:
                    listener.stop()

    def test_listener_resamples_native_48khz_capture_to_16khz(self):
        import sys
        import threading
        from types import ModuleType
        from unittest.mock import patch
        from vice import voice

        with tempfile.TemporaryDirectory() as root:
            model = Path(root) / "sherpa-kws"
            model.mkdir()
            for path in _sherpa_model_files(model):
                path.write_bytes(b"fixture")

            opened = {}
            adapter = {}

            class FakeStream:
                def __enter__(self):
                    return self
                def __exit__(self, *_args):
                    return False
                def read(self, count):
                    return (b"\\x00\\x00" * count, False)

            class FakeSoundDevice(ModuleType):
                def __init__(self):
                    super().__init__("sounddevice")
                def check_input_settings(self, *, samplerate, **_kwargs):
                    if samplerate == 16000:
                        raise ValueError("Invalid sample rate")
                def query_devices(self, device=None, kind=None):
                    # Model the PortAudio device inventory explicitly. The test
                    # selects legacy index 14, so that index must exist in this
                    # isolated fake inventory rather than relying on a real host.
                    devices = [
                        {"name": f"Fake output {index}", "max_input_channels": 0,
                         "default_samplerate": 44100.0}
                        for index in range(14)
                    ]
                    devices.append({
                        "name": "Fake 48 kHz microphone",
                        "max_input_channels": 1,
                        "default_samplerate": 48000.0,
                    })
                    return devices if device is None else devices[int(device)]
                def RawInputStream(self, **kwargs):
                    opened.update(kwargs)
                    return FakeStream()

            class FakeResampledStream:
                def __init__(self, stream, *, input_rate, output_rate):
                    adapter.update(input_rate=input_rate, output_rate=output_rate)
                    self.stream = stream
                def read(self, count):
                    return self.stream.read(count)

            class FakeKeywordStream:
                def accept_waveform(self, _sample_rate, _samples):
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

            fake_audio = FakeSoundDevice()
            fake_sherpa = ModuleType("sherpa_onnx")
            fake_sherpa.KeywordSpotter = lambda **_kwargs: FakeSpotter()
            class FakeSamples:
                def astype(self, _dtype):
                    return self
                def __truediv__(self, _value):
                    return self
            fake_numpy = ModuleType("numpy")
            fake_numpy.int16 = object()
            fake_numpy.float32 = object()
            fake_numpy.frombuffer = lambda _data, dtype=None: FakeSamples()

            ready = threading.Event()
            errors = []
            listener = WakeWordListener(
                str(Path(root) / "missing-vosk"),
                input_device="14",
                keyword_model_path=str(model),
            )
            with patch("vice.core_audio.get_default_capture_endpoint", return_value=None), \
                 patch.object(voice, "_ResampledInputStream", FakeResampledStream), \
                 patch.dict(sys.modules, {
                     "sounddevice": fake_audio,
                     "sherpa_onnx": fake_sherpa,
                     "numpy": fake_numpy,
                 }):
                try:
                    listener.start(lambda: None, on_error=errors.append, on_ready=ready.set)
                    self.assertTrue(
                        ready.wait(3),
                        f"Wake-word listener did not become ready; errors: {errors!r}",
                    )
                finally:
                    listener.stop()

            self.assertEqual(opened["samplerate"], 48000)
            self.assertEqual(opened["blocksize"], 4800)
            self.assertEqual(adapter, {"input_rate": 48000, "output_rate": 16000})
            self.assertEqual(opened["device"], 14)

    def test_listener_can_start_with_kws_model_even_without_vosk_files(self):
        with tempfile.TemporaryDirectory() as root:
            model = Path(root) / "sherpa-kws"
            model.mkdir()
            for path in _sherpa_model_files(model):
                path.write_bytes(b"fixture")
            listener = WakeWordListener(
                str(Path(root) / "missing-vosk"),
                keyword_model_path=str(model),
            )
            self.assertTrue(
                all(path.is_file() for path in _sherpa_model_files(listener.keyword_model_path))
            )


class WakeWordResultTests(unittest.TestCase):
    def test_endpoint_recovery_retries_are_bounded(self):
        from vice.wakeword import _retry_stream_allowed
        self.assertTrue(_retry_stream_allowed(1, True))
        self.assertTrue(_retry_stream_allowed(8, True))
        self.assertFalse(_retry_stream_allowed(9, True))
        self.assertTrue(_retry_stream_allowed(1, False))
        self.assertTrue(_retry_stream_allowed(8, False))
        self.assertFalse(_retry_stream_allowed(9, False))
        self.assertFalse(_retry_stream_allowed(0, True))
        self.assertFalse(_retry_stream_allowed("invalid", True))
    def test_detects_confident_exact_wake_word(self):
        self.assertTrue(_has_wake_word(json.dumps({"text":"vice","result":[{"word":"vice","conf":0.91}]})))

    def test_rejects_low_confidence_wake_word(self):
        self.assertFalse(_has_wake_word(json.dumps({"text":"vice","result":[{"word":"vice","conf":0.31}]})))

    def test_rejects_unrelated_speech_and_substrings(self):
        self.assertFalse(_has_wake_word(json.dumps({"text":"device"})))
        self.assertFalse(_has_wake_word(json.dumps({"text":"hello there"})))

    def test_exact_word_matching_is_case_insensitive(self):
        self.assertTrue(_has_wake_word(json.dumps({
            "text": "Hello VICE",
            "result": [{"word": "hello", "conf": 0.98}, {"word": "vice", "conf": 0.91}]
        })))

    def test_exact_partial_wake_word_is_recognized_for_stability_gate(self):
        self.assertTrue(_has_wake_word(json.dumps({"partial": "hey vice"})))

    def test_partial_substrings_are_not_recognized(self):
        self.assertFalse(_has_wake_word(json.dumps({"partial": "device"})))

    def test_rejects_final_text_without_word_confidence(self):
        self.assertFalse(_has_wake_word(json.dumps({"text": "hey vice"})))

    def test_partial_result_does_not_match_substrings(self):
        self.assertFalse(_has_wake_word(json.dumps({"partial": "device"})))

    def test_invalid_payload_is_safe(self):
        self.assertFalse(_has_wake_word(""))
        self.assertFalse(_has_wake_word("not json"))


class WakeWordLifecycleTests(unittest.TestCase):
    def test_listener_reports_alive_and_stop_requested_state(self):
        listener = WakeWordListener("missing-model")
        self.assertFalse(listener.is_alive)
        self.assertFalse(listener.stop_requested)
        listener.stop()
        self.assertTrue(listener.stop_requested)
        self.assertFalse(listener.is_alive)

    def test_stop_is_nonblocking_by_default_and_can_wait_when_requested(self):
        listener = WakeWordListener("missing-model")

        class FakeThread:
            def __init__(self):
                self.join_calls = []
            def is_alive(self):
                return True
            def join(self, timeout=None):
                self.join_calls.append(timeout)

        worker = FakeThread()
        listener._thread = worker
        listener.stop()
        self.assertEqual(worker.join_calls, [])
        listener.stop(wait=True, timeout=0.5)
        self.assertEqual(worker.join_calls, [0.5])


if __name__ == "__main__":
    unittest.main()
