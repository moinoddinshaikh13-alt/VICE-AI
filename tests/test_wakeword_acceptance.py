import unittest

import numpy as np

from scripts.wakeword_acceptance import detect_wake_phrase


class _FakeStream:
    def __init__(self):
        self.accepted = []
        self.finished = False

    def accept_waveform(self, sample_rate, audio):
        self.accepted.append((sample_rate, audio))

    def input_finished(self):
        self.finished = True


class _FakeSpotter:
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


class WakeWordAcceptanceTests(unittest.TestCase):
    def test_detects_normalized_hey_vice_keyword(self):
        spotter = _FakeSpotter("HEY_VICE")
        detected, elapsed = detect_wake_phrase(
            spotter, np.zeros(16000, dtype=np.int16)
        )
        self.assertEqual(detected, "hey vice")
        self.assertGreaterEqual(elapsed, 0)
        self.assertTrue(spotter.stream.finished)
        self.assertEqual(spotter.stream.accepted[0][0], 16000)

    def test_rejects_near_sounding_non_wake_result(self):
        spotter = _FakeSpotter("voice")
        detected, _elapsed = detect_wake_phrase(
            spotter, np.zeros(16000, dtype=np.int16)
        )
        self.assertIsNone(detected)


if __name__ == "__main__":
    unittest.main()
