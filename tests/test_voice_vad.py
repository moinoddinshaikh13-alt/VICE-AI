import unittest
from array import array
from pathlib import Path

from vice.voice import _capture_speech_frames


class FakeStream:
    def __init__(self, frames):
        self.frames = iter(frames)
        self.read_count = 0

    def read(self, _frame_samples):
        self.read_count += 1
        try:
            return next(self.frames), False
        except StopIteration:
            return array("h", [0] * 480), False


def frame(value, count=480):
    return array("h", [value] * count)


class VoiceActivityDetectionTests(unittest.TestCase):
    def test_capture_starts_on_speech_and_stops_after_silence(self):
        stream = FakeStream([frame(20) for _ in range(5)] +
                            [frame(1200) for _ in range(12)] +
                            [frame(0) for _ in range(40)])
        audio = _capture_speech_frames(
            stream, max_seconds=20, silence_seconds=0.6,
            start_timeout_seconds=2, vad_model_path=Path('missing-silero-vad.onnx'),
        )
        self.assertGreater(len(audio), 480 * 12)
        self.assertLess(stream.read_count, 5 + 12 + 40)

    def test_long_utterance_is_not_cut_off_at_seven_seconds(self):
        stream = FakeStream([frame(900) for _ in range(400)] +
                            [frame(0) for _ in range(40)])
        audio = _capture_speech_frames(
            stream, max_seconds=20, silence_seconds=0.6,
            start_timeout_seconds=2, vad_model_path=Path('missing-silero-vad.onnx'),
        )
        self.assertGreater(len(audio), 16000 * 7)

    def test_no_speech_returns_empty_audio(self):
        stream = FakeStream([frame(10) for _ in range(100)])
        audio = _capture_speech_frames(
            stream, max_seconds=10, silence_seconds=0.6,
            start_timeout_seconds=0.6, vad_model_path=Path('missing-silero-vad.onnx'),
        )
        self.assertEqual(len(audio), 0)


if __name__ == "__main__":
    unittest.main()
