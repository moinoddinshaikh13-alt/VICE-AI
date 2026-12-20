"""Opt-in acoustic smoke test using the pinned real Sherpa KWS model.

CI synthesizes a short local "Hey VICE" utterance with eSpeak NG and feeds the
waveform through the same Sherpa streaming API used by VICE. No audio is sent
to a network service.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path



MODEL_DIR = os.environ.get("VICE_WAKEWORD_MODEL_DIR")


@unittest.skipUnless(
    MODEL_DIR and shutil.which("espeak-ng"),
    "requires the pinned Sherpa model and local eSpeak NG",
)
class RealWakeWordAcousticSmokeTests(unittest.TestCase):
    def test_real_sherpa_model_detects_hey_vice_from_local_speech(self):
        model_dir = Path(MODEL_DIR)
        with tempfile.TemporaryDirectory(prefix="vice-kws-smoke-") as root:
            wav_path = Path(root) / "hey-vice.wav"
            subprocess.run(
                ["espeak-ng", "-v", "en-us", "-s", "130", "-a", "190",
                 "-w", str(wav_path), "Hey VICE"],
                check=True,
                timeout=20,
                capture_output=True,
            )
            import numpy as np

            with wave.open(str(wav_path), "rb") as source:
                self.assertEqual(source.getnchannels(), 1)
                self.assertEqual(source.getsampwidth(), 2)
                source_rate = source.getframerate()
                samples = np.frombuffer(source.readframes(source.getnframes()), dtype=np.int16)
            audio = samples.astype(np.float32) / 32768.0
            if source_rate != 16000:
                target_count = max(1, round(len(audio) * 16000 / source_rate))
                audio = np.interp(
                    np.linspace(0, len(audio) - 1, target_count),
                    np.arange(len(audio)),
                    audio,
                ).astype(np.float32)
            audio = np.concatenate((audio, np.zeros(int(0.66 * 16000), dtype=np.float32)))

            import sherpa_onnx

            spotter = sherpa_onnx.KeywordSpotter(
                tokens=str(model_dir / "tokens.txt"),
                encoder=str(model_dir / "encoder-epoch-13-avg-2-chunk-8-left-64.int8.onnx"),
                decoder=str(model_dir / "decoder-epoch-13-avg-2-chunk-8-left-64.onnx"),
                joiner=str(model_dir / "joiner-epoch-13-avg-2-chunk-8-left-64.int8.onnx"),
                num_threads=1,
                sample_rate=16000,
                feature_dim=80,
                max_active_paths=4,
                keywords_file=str(model_dir / "keywords.txt"),
                keywords_score=1.0,
                keywords_threshold=0.25,
                num_trailing_blanks=1,
                provider="cpu",
            )
            stream = spotter.create_stream()
            stream.accept_waveform(16000, audio)
            stream.input_finished()
            while spotter.is_ready(stream):
                spotter.decode_stream(stream)
            detected = spotter.get_result(stream).strip().casefold()
            self.assertEqual(
                detected,
                "hey vice",
                f"The real Sherpa model did not detect the synthesized wake phrase: {detected!r}",
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
