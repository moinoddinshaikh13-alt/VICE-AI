import unittest

import numpy as np

from scripts.wakeword_acceptance import (
    NEGATIVE_CONTROL_PHRASES,
    audio_quality_metrics,
    detect_wake_phrase,
)


class _FakeStream:
    def __init__(self):
        self.accepted = []

    def accept_waveform(self, sample_rate, audio):
        self.accepted.append((sample_rate, audio))

class _FakeSpotter:
    frame_length = 512

    def __init__(self, result):
        self.stream = _FakeStream()
        self.result = result
        self.decoded = False

    def create_stream(self):
        return self.stream

    def is_ready(self, _stream):
        return not self.decoded

    def decode_stream(self, _stream):
        self.decoded = True

    def get_result(self, _stream):
        return self.result

    def reset_stream(self, _stream):
        pass


class WakeWordAcceptanceTests(unittest.TestCase):
    def test_all_four_negative_controls_are_included(self):
        self.assertEqual(NEGATIVE_CONTROL_PHRASES, ("voice", "device", "advice", "VICE"))

    def test_detects_normalized_hey_vice_keyword(self):
        spotter = _FakeSpotter("HEY_VICE")
        detected, elapsed = detect_wake_phrase(
            spotter, np.zeros(16000, dtype=np.int16)
        )
        self.assertEqual(detected, "hey vice")
        self.assertGreaterEqual(elapsed, 0)
        self.assertGreaterEqual(len(spotter.stream.accepted), 1)
        self.assertEqual(len(spotter.stream.accepted[0][1]), 512)
        self.assertEqual(spotter.stream.accepted[0][0], 16000)

    def test_rejects_near_sounding_non_wake_result(self):
        spotter = _FakeSpotter("voice")
        detected, _elapsed = detect_wake_phrase(
            spotter, np.zeros(16000, dtype=np.int16)
        )
        self.assertIsNone(detected)

    def test_audio_quality_metrics_report_silence_and_clipping(self):
        silence = audio_quality_metrics(np.zeros(1600, dtype=np.int16))
        self.assertLess(silence["rms_dbfs"], -100)
        loud = audio_quality_metrics(np.full(1600, 32767, dtype=np.int16))
        self.assertGreater(loud["clipped_percent"], 99.0)
        self.assertGreater(loud["peak_dbfs"], -0.1)


if __name__ == "__main__":
    unittest.main()
