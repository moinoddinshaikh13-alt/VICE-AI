"""Real acoustic acceptance tests for Sherpa's English GigaSpeech KWS model.

CI uses local eSpeak NG speech and SoX resampling. No voice data is uploaded.
It validates upstream sample audio, then calibrates the custom HEY VICE phrase
against ordinary near-sounding words.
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
    MODEL_DIR and shutil.which("espeak-ng") and shutil.which("sox")
    and shutil.which("sherpa-onnx-cli"),
    "requires the pinned English Sherpa model, CLI, eSpeak NG and SoX",
)
class RealWakeWordAcousticSmokeTests(unittest.TestCase):
    @staticmethod
    def _speech(text: str, voice: str, root: Path, name: str):
        raw = root / f"{name}-raw.wav"
        normalized = root / f"{name}-16k.wav"
        subprocess.run(
            ["espeak-ng", "-v", voice, "-s", "130", "-a", "190", "-w", str(raw), text],
            check=True, timeout=20, capture_output=True,
        )
        subprocess.run(
            ["sox", str(raw), "-c", "1", "-r", "16000", "-b", "16", str(normalized)],
            check=True, timeout=20, capture_output=True,
        )
        return normalized

    @staticmethod
    def _audio(path: Path):
        import numpy as np
        with wave.open(str(path), "rb") as source:
            if source.getnchannels() != 1 or source.getsampwidth() != 2:
                raise AssertionError("Expected mono 16-bit PCM.")
            if source.getframerate() != 16000:
                raise AssertionError("Expected 16 kHz audio.")
            samples = np.frombuffer(source.readframes(source.getnframes()), dtype=np.int16)
        return samples.astype(np.float32) / 32768.0

    @staticmethod
    def _detect(model_dir: Path, keywords_file: Path, audio, score=1.0, threshold=0.25):
        import numpy as np
        import sherpa_onnx

        spotter = sherpa_onnx.KeywordSpotter(
            tokens=str(model_dir / "tokens.txt"),
            encoder=str(model_dir / "encoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx"),
            decoder=str(model_dir / "decoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx"),
            joiner=str(model_dir / "joiner-epoch-12-avg-2-chunk-16-left-64.int8.onnx"),
            num_threads=1,
            sample_rate=16000,
            feature_dim=80,
            max_active_paths=4,
            keywords_file=str(keywords_file),
            keywords_score=score,
            keywords_threshold=threshold,
            num_trailing_blanks=1,
            provider="cpu",
        )
        stream = spotter.create_stream()
        stream.accept_waveform(16000, audio)
        stream.accept_waveform(16000, np.zeros(int(0.66 * 16000), dtype=np.float32))
        stream.input_finished()
        while spotter.is_ready(stream):
            spotter.decode_stream(stream)
        return spotter.get_result(stream).strip().casefold()

    def test_upstream_english_samples_validate_the_real_model_and_stream_api(self):
        model_dir = Path(MODEL_DIR)
        sample_dir = model_dir / "test_wavs"
        keywords = sample_dir / "test_keywords.txt"
        if not keywords.is_file():
            self.skipTest("Upstream English sample keywords are not present.")
        with tempfile.TemporaryDirectory(prefix="vice-kws-upstream-") as temp:
            root = Path(temp)
            for filename, expected in (("0.wav", "light up"), ("1.wav", "lovely child")):
                source = sample_dir / filename
                if not source.is_file():
                    self.skipTest(f"Upstream sample {filename} is not present.")
                normalized = root / f"{filename}.16k.wav"
                subprocess.run(
                    ["sox", str(source), "-c", "1", "-r", "16000", "-b", "16", str(normalized)],
                    check=True, timeout=20, capture_output=True,
                )
                result = self._detect(
                    model_dir, keywords, self._audio(normalized)
                )
                self.assertEqual(
                    result, expected,
                    f"Upstream sample {filename} was not detected; got {result!r}.",
                )

    def test_hey_vice_detects_without_voice_device_or_advice_false_triggers(self):
        model_dir = Path(MODEL_DIR)
        with tempfile.TemporaryDirectory(prefix="vice-kws-custom-") as temp:
            root = Path(temp)
            raw = root / "keywords_raw.txt"
            generated = root / "keywords.txt"
            raw.write_text("VICE @VICE\nHEY VICE @HEY_VICE\n", encoding="utf-8")
            subprocess.run(
                [
                    "sherpa-onnx-cli", "text2token",
                    "--tokens", str(model_dir / "tokens.txt"),
                    "--tokens-type", "bpe",
                    "--bpe-model", str(model_dir / "bpe.model"),
                    str(raw), str(generated),
                ],
                check=True, timeout=30, capture_output=True,
            )
            lines = generated.read_text(encoding="utf-8").splitlines()
            hey_line = next(
                (line for line in lines if line.strip().endswith("@HEY_VICE")),
                None,
            )
            self.assertIsNotNone(hey_line, "BPE conversion did not generate HEY_VICE.")
            self.assertTrue(hey_line.rsplit("@", 1)[0].strip(), "HEY_VICE has no BPE tokens.")
            hey_only = root / "hey-vice-only.txt"
            hey_only.write_text(hey_line.strip() + "\n", encoding="utf-8")

            positive = [
                self._audio(self._speech("Hey VICE", voice, root, f"positive-{voice}"))
                for voice in ("en-us", "en-gb")
            ]
            negatives = {
                word: self._audio(self._speech(word, "en-us", root, f"negative-{word}"))
                for word in ("voice", "device", "advice")
            }
            settings = (
                (1.0, 0.25),
                (1.5, 0.20),
                (2.0, 0.15),
                (2.0, 0.10),
                (3.0, 0.05),
            )
            attempts = []
            selected = None
            for score, threshold in settings:
                positive_results = [
                    self._detect(model_dir, hey_only, audio, score, threshold)
                    for audio in positive
                ]
                negative_results = {}
                if any(result == "hey vice" for result in positive_results):
                    negative_results = {
                        word: self._detect(model_dir, hey_only, audio, score, threshold)
                        for word, audio in negatives.items()
                    }
                    if not any(negative_results.values()):
                        selected = {
                            "score": score,
                            "threshold": threshold,
                            "positive": positive_results,
                            "negative": negative_results,
                        }
                        break
                attempts.append({
                    "score": score,
                    "threshold": threshold,
                    "positive": positive_results,
                    "negative": negative_results,
                })
            self.assertIsNotNone(
                selected,
                "No tested configuration detected 'Hey VICE' without triggering on "
                f"voice/device/advice. Attempts: {attempts!r}",
            )
            print(f"Selected HEY VICE acoustic configuration: {selected!r}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
