import unittest

from scripts.microwakeword_engine_benchmark import classify_clip, pcm10ms_chunks
from pathlib import Path


class MicroWakeWordBenchmarkTests(unittest.TestCase):
    def test_pcm_chunks_are_10ms_and_final_chunk_is_padded(self):
        chunks = list(pcm10ms_chunks(bytes(400)))
        self.assertEqual(len(chunks), 2)
        self.assertTrue(all(len(chunk) == 320 for chunk in chunks))
        self.assertEqual(chunks[-1], bytes(320))

    def test_pcm_chunks_reject_odd_byte_count(self):
        with self.assertRaisesRegex(ValueError, "16-bit samples"):
            list(pcm10ms_chunks(b"abc"))

    def test_clip_classification_uses_explicit_prefixes(self):
        self.assertEqual(classify_clip(Path("positive_hey_vice.wav")), "positive")
        self.assertEqual(classify_clip(Path("negative_voice.wav")), "negative")
        self.assertEqual(classify_clip(Path("room_noise.wav")), "unlabelled")


if __name__ == "__main__":
    unittest.main()
