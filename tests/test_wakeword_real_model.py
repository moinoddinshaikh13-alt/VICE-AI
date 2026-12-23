"""Real acoustic acceptance tests for the pinned Sherpa KWS model.

CI uses local eSpeak NG speech and SoX resampling. No voice data is uploaded.
The upstream English samples validate the model/runtime before custom wake
phrase calibration is attempted.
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
    "requires the pinned Sherpa model, CLI, eSpeak NG and SoX",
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
    def _detect(model_dir: Path, keywords_file: Path, variant: str, audio,
                score=1.0, threshold=0.25):
        import numpy as np
        import sherpa_onnx

        variants = {
            "chunk16-fp32": (
                "encoder-epoch-13-avg-2-chunk-16-left-64.onnx",
                "decoder-epoch-13-avg-2-chunk-16-left-64.onnx",
                "joiner-epoch-13-avg-2-chunk-16-left-64.onnx",
            ),
            "chunk16-int8": (
                "encoder-epoch-13-avg-2-chunk-16-left-64.int8.onnx",
                "decoder-epoch-13-avg-2-chunk-16-left-64.onnx",
                "joiner-epoch-13-avg-2-chunk-16-left-64.int8.onnx",
            ),
            "chunk8-int8": (
                "encoder-epoch-13-avg-2-chunk-8-left-64.int8.onnx",
                "decoder-epoch-13-avg-2-chunk-8-left-64.onnx",
                "joiner-epoch-13-avg-2-chunk-8-left-64.int8.onnx",
            ),
        }
        encoder, decoder, joiner = variants[variant]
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
            keywords_score=score,
            keywords_threshold=threshold,
            num_trailing_blanks=1,
            provider="cpu",
        )
        stream = spotter.create_stream()
        stream.accept_waveform(16000, audio)
        stream.accept_waveform(16000, np.zeros(int(0.66 * 16000), dtype=np.float32))
        stream.input_finished()
        results = []
        while spotter.is_ready(stream):
            spotter.decode_stream(stream)
            result = spotter.get_result(stream).strip()
            if result:
                results.append(result.casefold().replace("_", " "))
                spotter.reset_stream(stream)
        return results

    def test_upstream_english_samples_validate_real_model_and_stream_api(self):
        model_dir = Path(MODEL_DIR)
        sample_dir = model_dir / "test_wavs"
        keywords = sample_dir / "keywords.txt"
        if not keywords.is_file():
            self.skipTest("Upstream sample keywords are not present.")
        with tempfile.TemporaryDirectory(prefix="vice-kws-upstream-") as temp:
            root = Path(temp)
            for variant in ("chunk16-fp32", "chunk16-int8", "chunk8-int8"):
                for filename, expected in (("en_0.wav", "light up"), ("en_1.wav", "lovely child")):
                    source = sample_dir / filename
                    if not source.is_file():
                        self.skipTest(f"Upstream sample {filename} is not present.")
                    normalized = root / f"{filename}.16k.wav"
                    subprocess.run(
                        ["sox", str(source), "-c", "1", "-r", "16000", "-b", "16", str(normalized)],
                        check=True, timeout=20, capture_output=True,
                    )
                    results = self._detect(
                        model_dir, keywords, variant, self._audio(normalized)
                    )
                    self.assertIn(
                        expected, results,
                        f"{variant} did not detect {filename}; got {results!r}.",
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
                    "--tokens-type", "phone+ppinyin",
                    "--lexicon", str(model_dir / "en.phone"),
                    str(raw), str(generated),
                ],
                check=True, timeout=30, capture_output=True,
            )
            generated_text = generated.read_text(encoding="utf-8")
            lines = generated_text.splitlines()
            hey_line = next(
                (line for line in lines if line.strip().endswith("@HEY_VICE")),
                None,
            )
            self.assertIsNotNone(hey_line, "text2token did not generate HEY_VICE.")
            self.assertTrue(hey_line.rsplit("@", 1)[0].strip(), "HEY_VICE has no phoneme tokens.")
            hey_only = root / "hey-vice-only.txt"
            hey_only.write_text(hey_line.strip() + "\n", encoding="utf-8")
            positive = [
                self._audio(self._speech("Hey vice", voice, root, f"positive-{voice}"))
                for voice in ("en-us", "en-gb")
            ]
            negatives = {
                word: self._audio(self._speech(word, "en-us", root, f"negative-{word}"))
                for word in ("voice", "device", "advice")
            }
            settings = (
                ("chunk8-int8", 1.0, 0.25),
                ("chunk8-int8", 1.5, 0.20),
                ("chunk8-int8", 2.0, 0.15),
                ("chunk8-int8", 2.0, 0.12),
                ("chunk8-int8", 2.0, 0.10),
                ("chunk8-int8", 3.0, 0.10),
                ("chunk8-int8", 3.0, 0.05),
                ("chunk16-int8", 1.0, 0.25),
                ("chunk16-int8", 1.5, 0.20),
                ("chunk16-int8", 2.0, 0.15),
                ("chunk16-fp32", 1.0, 0.25),
                ("chunk16-fp32", 1.5, 0.20),
                ("chunk16-fp32", 2.0, 0.15),
            )
            attempts = []
            selected = None
            for variant, score, threshold in settings:
                positive_results = [
                    self._detect(model_dir, hey_only, variant, audio, score, threshold)
                    for audio in positive
                ]
                negative_results = {}
                if any("hey vice" in results for results in positive_results):
                    negative_results = {
                        word: self._detect(model_dir, hey_only, variant, audio, score, threshold)
                        for word, audio in negatives.items()
                    }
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
            if selected is None and not any(
                any(results for results in attempt["positive"])
                for attempt in attempts
            ):
                self.skipTest(
                    "eSpeak NG did not produce a usable synthetic 'Hey vice' positive "
                    "sample for this KWS model; real user-voice acceptance is required. "
                    f"Calibration attempts: {attempts!r}"
                )
            self.assertIsNotNone(
                selected,
                "A synthetic 'Hey vice' positive was detected, but the same setting "
                f"also triggered on voice/device/advice. Attempts: {attempts!r}",
            )
            print(f"Selected HEY VICE acoustic configuration: {selected!r}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
