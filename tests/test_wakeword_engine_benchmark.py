import tempfile
import unittest
import wave
from pathlib import Path

from scripts.wakeword_engine_benchmark import (
    classify_clip,
    pcm16_frames,
    read_pcm16_wav,
)


class WakeWordEngineBenchmarkTests(unittest.TestCase):
    def test_pcm_frames_are_fixed_size_and_last_frame_is_padded(self):
        frames = list(pcm16_frames(bytes(range(10)), frame_samples=3))
        self.assertEqual([len(frame) for frame in frames], [6, 6])
        self.assertEqual(frames[-1], bytes([6, 7, 8, 9, 0, 0]))

    def test_pcm_frames_reject_odd_byte_count(self):
        with self.assertRaisesRegex(ValueError, "16-bit samples"):
            list(pcm16_frames(b"abc", frame_samples=2))

    def test_pcm_frames_reject_non_positive_frame_size(self):
        with self.assertRaisesRegex(ValueError, "positive"):
            list(pcm16_frames(b"", frame_samples=0))

    def test_wav_reader_requires_mono_16khz_pcm16(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.wav"
            with wave.open(str(path), "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(16000)
                wav.writeframes(bytes(3200))
            data, duration = read_pcm16_wav(path)
            self.assertEqual(len(data), 3200)
            self.assertAlmostEqual(duration, 0.1)

    def test_wav_reader_rejects_stereo_audio(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stereo.wav"
            with wave.open(str(path), "wb") as wav:
                wav.setnchannels(2)
                wav.setsampwidth(2)
                wav.setframerate(16000)
                wav.writeframes(bytes(3200))
            with self.assertRaisesRegex(ValueError, "mono"):
                read_pcm16_wav(path)

    def test_wav_reader_rejects_wrong_sample_rate(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wrong-rate.wav"
            with wave.open(str(path), "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(48000)
                wav.writeframes(bytes(9600))
            with self.assertRaisesRegex(ValueError, "16000 Hz"):
                read_pcm16_wav(path)

    def test_clip_classification_requires_explicit_filename_prefix(self):
        self.assertEqual(classify_clip(Path("positive_hey_vice.wav")), "positive")
        self.assertEqual(classify_clip(Path("negative_advice.wav")), "negative")
        self.assertEqual(classify_clip(Path("recording.wav")), "unlabelled")


if __name__ == "__main__":
    unittest.main()
