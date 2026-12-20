"""Real acoustic acceptance tests for the pinned Sherpa keyword model.

CI uses local eSpeak NG speech and SoX resampling. No voice data is uploaded.
The test first verifies the upstream English examples, then calibrates the
custom HEY VICE phrase against ordinary near-sounding words.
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
    MODEL_DIR and shutil.which("espeak-ng") and shutil.which("sox"),
    "requires the pinned Sherpa model, eSpeak NG and SoX",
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
                raise AssertionError("SoX did not produce mono 16-bit PCM.")
            if source.getframerate() != 16000:
                raise AssertionError("SoX did not produce 16 kHz audio.")
            samples = np.frombuffer(source.readframes(source.getnframes()), dtype=np.int16)
        return samples.astype(np.float32) / 32768.0

    @staticmethod
    def _detect(model_dir: Path, keywords_file: Path, variant: str, audio):
        import numpy as np
        import sherpa_onnx

        files = {
            "chunk16-fp32": (
                "encoder-epoch-13-avg-2-chunk-16-left-64.onnx",
                "decoder-epoch-13-avg-2-chunk-16-left-64.onnx",
                "joiner-epoch-13-avg-2-chunk-16-left-64.onnx",
            ),
            "chunk8-int8": (
                "encoder-epoch-13-avg-2-chunk-8-left-64.int8.onnx",
                "decoder-epoch-13-avg-2-chunk-8-left-64.onnx",
                "joiner-epoch-13-avg-2-chunk-8-left-64.int8.onnx",
            ),
        }
        encoder, decoder, joiner = files[variant]
        spotter = sherpa_onnx.KeywordSpotter(
            tokens=str(model_dir / "tokens.txt"),
            encoder=str(model_dir / encoder),
            decoder=str(model_dir / decoder),
            joiner=str(model_dir / joiner),
            num_threads=1,
            sample_rate=16000,
            feature_dim=80,
            max_active_paths=4,
            keywords_file=str(keywords_file),
            keywords_score=1.0,
            keywords_threshold=0.25,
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

    def test_official_english_samples_validate_model_and_stream_api(self):
        model_dir = Path(MODEL_DIR)
        sample_dir = model_dir / "test_wavs"
        keywords = sample_dir / "keywords.txt"
        if not keywords.is_file():
            self.skipTest("The upstream model archive does not include test_wavs/keywords.txt.")
        with tempfile.TemporaryDirectory(prefix="vice-kws-upstream-") as temp:
            root = Path(temp)
            for filename, expected in (("en_0.wav", "light_up"), ("en_1.wav", "lovely_child")):
                source = sample_dir / filename
                if not source.is_file():
                    self.skipTest(f"The upstream model archive does not include {filename}.")
                normalized = root / f"{filename}.16k.wav"
                subprocess.run(
                    ["sox", str(source), "-c", "1", "-r", "16000", "-b", "16", str(normalized)],
                    check=True, timeout=20, capture_output=True,
                )
                result = self._detect(
                    model_dir, keywords, "chunk16-fp32", self._audio(normalized)
                )
                self.assertEqual(
                    result, expected,
                    f"Upstream sample {filename} was not detected; got {result!r}.",
                )

    def test_hey_vice_has_a_usable_acoustic_configuration_without_near_word_triggers(self):
        import numpy as np

        model_dir = Path(MODEL_DIR)
        keyword_lines = (model_dir / "keywords.txt").read_text(encoding="utf-8").splitlines()
        hey_line = next(
            (line for line in keyword_lines if line.strip().endswith("@HEY_VICE")),
            None,
        )
        self.assertIsNotNone(hey_line, "Installer did not generate the HEY_VICE keyword line.")
        self.assertTrue(hey_line.rsplit("@", 1)[0].strip(), "HEY_VICE has no pronunciation tokens.")

        with tempfile.TemporaryDirectory(prefix="vice-kws-custom-") as temp:
            root = Path(temp)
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

            # Try both upstream-supported model variants and conservative
            # sensitivity settings. Keep only a setting that detects the
            # activation phrase without triggering on ordinary near-sounding words.
            settings = (
                ("chunk16-fp32", 1.0, 0.25),
                ("chunk16-fp32", 1.5, 0.20),
                ("chunk16-fp32", 2.0, 0.15),
                ("chunk16-fp32", 2.0, 0.10),
                ("chunk8-int8", 1.0, 0.25),
                ("chunk8-int8", 1.5, 0.20),
                ("chunk8-int8", 2.0, 0.15),
                ("chunk8-int8", 2.0, 0.10),
            )
            attempts = []
            selected = None
            for variant, score, threshold in settings:
                import sherpa_onnx

                encoder, decoder, joiner = {
                    "chunk16-fp32": (
                        "encoder-epoch-13-avg-2-chunk-16-left-64.onnx",
                        "decoder-epoch-13-avg-2-chunk-16-left-64.onnx",
                        "joiner-epoch-13-avg-2-chunk-16-left-64.onnx",
                    ),
                    "chunk8-int8": (
                        "encoder-epoch-13-avg-2-chunk-8-left-64.int8.onnx",
                        "decoder-epoch-13-avg-2-chunk-8-left-64.onnx",
                        "joiner-epoch-13-avg-2-chunk-8-left-64.int8.onnx",
                    ),
                }[variant]
                spotter = sherpa_onnx.KeywordSpotter(
                    tokens=str(model_dir / "tokens.txt"),
                    encoder=str(model_dir / encoder),
                    decoder=str(model_dir / decoder),
                    joiner=str(model_dir / joiner),
                    num_threads=1,
                    sample_rate=16000,
                    feature_dim=80,
                    max_active_paths=4,
                    keywords_file=str(hey_only),
                    keywords_score=score,
                    keywords_threshold=threshold,
                    num_trailing_blanks=1,
                    provider="cpu",
                )
                positive_results = []
                for audio in positive:
                    stream = spotter.create_stream()
                    stream.accept_waveform(16000, audio)
                    stream.accept_waveform(16000, np.zeros(int(0.66 * 16000), dtype=np.float32))
                    stream.input_finished()
                    while spotter.is_ready(stream):
                        spotter.decode_stream(stream)
                    positive_results.append(spotter.get_result(stream).strip().casefold())
                negative_results = {}
                if any(result == "hey vice" for result in positive_results):
                    for word, audio in negatives.items():
                        stream = spotter.create_stream()
                        stream.accept_waveform(16000, audio)
                        stream.accept_waveform(16000, np.zeros(int(0.66 * 16000), dtype=np.float32))
                        stream.input_finished()
                        while spotter.is_ready(stream):
                            spotter.decode_stream(stream)
                        negative_results[word] = spotter.get_result(stream).strip().casefold()
                    if not any(negative_results.values()):
                        selected = {
                            "variant": variant, "score": score, "threshold": threshold,
                            "positive": positive_results, "negative": negative_results,
                        }
                        break
                attempts.append({
                    "variant": variant, "score": score, "threshold": threshold,
                    "positive": positive_results, "negative": negative_results,
                })

            self.assertIsNotNone(
                selected,
                "No tested Sherpa configuration reliably detected 'Hey VICE' without "
                f"triggering on voice/device/advice. Attempts: {attempts!r}",
            )
            print(f"Selected HEY VICE acoustic configuration: {selected!r}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
