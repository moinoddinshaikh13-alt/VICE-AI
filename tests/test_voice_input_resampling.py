import sys
import types
import unittest
from unittest.mock import patch

try:
    import numpy as np
except ImportError:
    np = None

from vice.voice import _ResampledInputStream, _select_capture_sample_rate


class FakeInputStream:
    def __init__(self, samples, overflow=False):
        self.samples = np.asarray(samples, dtype=np.int16)
        self.overflow = overflow
        self.read_sizes = []

    def read(self, count):
        self.read_sizes.append(count)
        chunk = self.samples[:count]
        self.samples = self.samples[count:]
        if len(chunk) < count:
            chunk = np.pad(chunk, (0, count - len(chunk)))
        return chunk.reshape(-1, 1), self.overflow


class FakeAudioFrame:
    def __init__(self, samples):
        self.samples = samples
        self.sample_rate = None

    @classmethod
    def from_ndarray(cls, samples, format, layout):
        if format != "s16" or layout != "mono":
            raise AssertionError("Unexpected audio frame format")
        return cls(samples.reshape(-1))


class FakeConvertedFrame:
    def __init__(self, samples):
        self.samples = samples

    def to_ndarray(self):
        return self.samples.reshape(1, -1)


class FakeAudioResampler:
    def __init__(self, *, format, layout, rate):
        if (format, layout, rate) != ("s16", "mono", 16000):
            raise AssertionError("Unexpected resampler configuration")

    def resample(self, frame):
        # Deterministic 48 kHz -> 16 kHz stand-in: one output per three inputs.
        return [FakeConvertedFrame(frame.samples[::3])]


class CaptureRateSelectionTests(unittest.TestCase):
    def test_uses_16khz_when_device_supports_it(self):
        class SoundDevice:
            @staticmethod
            def check_input_settings(**kwargs):
                if kwargs["samplerate"] != 16000:
                    raise AssertionError("Unexpected rate")

        self.assertEqual(_select_capture_sample_rate(SoundDevice, 14), 16000)

    def test_preserves_16khz_for_legacy_audio_test_doubles(self):
        class LegacySoundDevice:
            pass

        self.assertEqual(_select_capture_sample_rate(LegacySoundDevice, 14), 16000)

    def test_falls_back_to_device_native_rate(self):
        class SoundDevice:
            @staticmethod
            def check_input_settings(**kwargs):
                if kwargs["samplerate"] == 16000:
                    raise ValueError("Invalid sample rate")

            @staticmethod
            def query_devices(device, kind):
                if device != 14 or kind != "input":
                    raise AssertionError("Unexpected device query")
                return {"default_samplerate": 48000.0}

        self.assertEqual(_select_capture_sample_rate(SoundDevice, 14), 48000)


@unittest.skipIf(np is None, "NumPy is an optional voice dependency")
class ResampledInputStreamTests(unittest.TestCase):
    def test_accepts_rawinputstream_byte_buffers(self):
        class FakeRawInputStream:
            def __init__(self):
                self.samples = np.arange(1440, dtype=np.int16)
                self.read_sizes = []
            def read(self, count):
                self.read_sizes.append(count)
                return self.samples[:count].tobytes(), False

        fake_av = types.SimpleNamespace(
            AudioFrame=FakeAudioFrame,
            AudioResampler=FakeAudioResampler,
        )
        native = FakeRawInputStream()
        with patch.dict(sys.modules, {"av": fake_av}):
            stream = _ResampledInputStream(
                native, input_rate=48000, output_rate=16000
            )
            frame, overflow = stream.read(480)

        self.assertEqual(frame.shape, (480, 1))
        self.assertEqual(frame.dtype, np.int16)
        np.testing.assert_array_equal(frame.reshape(-1), np.arange(1440, dtype=np.int16)[::3])
        self.assertFalse(overflow)
        self.assertEqual(native.read_sizes, [1440])

    def test_returns_fixed_size_16khz_frames_from_48khz_input(self):
        fake_av = types.SimpleNamespace(
            AudioFrame=FakeAudioFrame,
            AudioResampler=FakeAudioResampler,
        )
        native = FakeInputStream(np.arange(1440, dtype=np.int16))
        with patch.dict(sys.modules, {"av": fake_av}):
            stream = _ResampledInputStream(
                native, input_rate=48000, output_rate=16000
            )
            frame, overflow = stream.read(480)

        self.assertEqual(frame.shape, (480, 1))
        self.assertEqual(frame.dtype, np.int16)
        np.testing.assert_array_equal(frame.reshape(-1), np.arange(1440, dtype=np.int16)[::3])
        self.assertFalse(overflow)
        self.assertEqual(native.read_sizes, [1440])


if __name__ == "__main__":
    unittest.main()
