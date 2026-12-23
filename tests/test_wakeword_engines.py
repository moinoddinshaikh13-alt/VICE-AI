import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from vice.wakeword_engines import (
    CAPTURE_FRAME_SAMPLES,
    MicroWakeWordDetector,
    OpenWakeWordDetector,
    WakeDetectorUnavailable,
    normalize_engine_name,
)


PCM_FRAME = np.zeros(CAPTURE_FRAME_SAMPLES, dtype=np.int16).tobytes()


def write_micro_manifest(root, cutoff=0.65):
    model = root / 'hey_vice.tflite'
    model.write_bytes(b'test-model')
    config = root / 'hey_vice.json'
    config.write_text(json.dumps({
        'type': 'micro', 'wake_word': 'hey vice', 'author': 'test',
        'model': model.name, 'version': 2, 'trained_languages': ['en'],
        'micro': {'probability_cutoff': cutoff, 'sliding_window_size': 5,
                  'feature_step_size': 10, 'tensor_arena_size': 45672,
                  'minimum_esphome_version': '2024.7'}
    }), encoding='utf-8')
    return config

class WakeDetectorEngineSelectionTests(unittest.TestCase):
    def test_normalizes_only_explicit_supported_engines(self):
        self.assertEqual(normalize_engine_name("sherpa"), "sherpa")
        self.assertEqual(normalize_engine_name("open-wake-word"), "openwakeword")
        self.assertEqual(normalize_engine_name("micro_wake_word"), "microwakeword")
        with self.assertRaisesRegex(ValueError, "Unsupported wake_word_engine"):
            normalize_engine_name("auto")
        with self.assertRaisesRegex(ValueError, "Unsupported wake_word_engine"):
            normalize_engine_name("unsupported-engine")

    def test_openwakeword_requires_local_custom_classifier_and_feature_models(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            for name in ("hey_vice.onnx", "mel.onnx", "embedding.onnx"):
                (base / name).write_bytes(b"test")
            with self.assertRaisesRegex(WakeDetectorUnavailable, "feature models"):
                OpenWakeWordDetector(base / "hey_vice.onnx")

    def test_openwakeword_uses_cpu_and_requires_consecutive_scores(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            for name in ("classifier.onnx", "mel.onnx", "embedding.onnx"):
                (base / name).write_bytes(b"test")
            created = {}

            class FakeModel:
                def __init__(self, **kwargs):
                    created.update(kwargs)
                    self.models = {"hey_vice": object()}
                    self.scores = iter((0.8, 0.2, 0.9, 0.95))

                def predict(self, _samples):
                    return {"hey_vice": next(self.scores)}

                def reset(self):
                    pass

            detector = OpenWakeWordDetector(
                base / "classifier.onnx",
                melspec_model_path=base / "mel.onnx",
                embedding_model_path=base / "embedding.onnx",
                threshold=0.7,
                patience=2,
                model_factory=FakeModel,
            )
            self.assertEqual(created["inference_framework"], "onnx")
            self.assertEqual(created["device"], "cpu")
            self.assertEqual(created["ncpu"], 1)
            self.assertFalse(detector.accept_pcm16_frame(PCM_FRAME))
            self.assertFalse(detector.accept_pcm16_frame(PCM_FRAME))
            self.assertFalse(detector.accept_pcm16_frame(PCM_FRAME))
            self.assertTrue(detector.accept_pcm16_frame(PCM_FRAME))

    def test_openwakeword_resets_patience_on_stream_restart(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            for name in ("classifier.onnx", "mel.onnx", "embedding.onnx"):
                (base / name).write_bytes(b"test")

            class FakeModel:
                def __init__(self, **_kwargs):
                    self.models = {"hey_vice": object()}

                def predict(self, _samples):
                    return {"hey_vice": 0.8}

                def reset(self):
                    self.reset_called = True

            detector = OpenWakeWordDetector(
                base / "classifier.onnx",
                melspec_model_path=base / "mel.onnx",
                embedding_model_path=base / "embedding.onnx",
                threshold=0.7,
                patience=2,
                model_factory=FakeModel,
            )
            self.assertFalse(detector.accept_pcm16_frame(PCM_FRAME))
            detector.reset_stream()
            self.assertFalse(detector.accept_pcm16_frame(PCM_FRAME))


    def test_openwakeword_rejects_non_hey_vice_classifier_key(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            for name in ("hey_vice.onnx", "mel.onnx", "embedding.onnx"):
                (base / name).write_bytes(b"test")

            class WrongModel:
                def __init__(self, **_kwargs):
                    self.models = {"hey_jarvis": object()}

            with self.assertRaisesRegex(WakeDetectorUnavailable, "exact Hey VICE"):
                OpenWakeWordDetector(
                    base / "hey_vice.onnx",
                    melspec_model_path=base / "mel.onnx",
                    embedding_model_path=base / "embedding.onnx",
                    model_factory=WrongModel,
                )

    def test_microwakeword_rejects_missing_model_threshold(self):
        with tempfile.TemporaryDirectory() as root:
            config = write_micro_manifest(Path(root))

            class FakeFeatures:
                def process_streaming(self, _chunk):
                    yield np.zeros((1, 1, 40), dtype=np.float32)

            class MissingThreshold:
                probability_cutoff = None

            with self.assertRaisesRegex(WakeDetectorUnavailable, "missing a numeric"):
                MicroWakeWordDetector(
                    config,
                    detector_factory=lambda _path: MissingThreshold(),
                    features_factory=FakeFeatures,
                )

    def test_microwakeword_splits_one_capture_frame_into_eight_10ms_chunks(self):
        with tempfile.TemporaryDirectory() as root:
            config = write_micro_manifest(Path(root))
            chunks = []

            class FakeFeatures:
                def process_streaming(self, chunk):
                    chunks.append(chunk)
                    yield np.zeros((1, 1, 40), dtype=np.float32)

                def reset(self):
                    pass

            class FakeDetector:
                probability_cutoff = 0.65

                def process_streaming_prob(self, _features):
                    return 0.4

                def reset(self):
                    pass

                def close(self):
                    pass

            detector = MicroWakeWordDetector(
                config,
                detector_factory=lambda _path: FakeDetector(),
                features_factory=FakeFeatures,
            )
            self.assertFalse(detector.accept_pcm16_frame(PCM_FRAME))
            self.assertEqual(len(chunks), 8)
            self.assertTrue(all(len(chunk) == 320 for chunk in chunks))

    def test_microwakeword_reset_recreates_detector_and_feature_state(self):
        with tempfile.TemporaryDirectory() as root:
            config = write_micro_manifest(Path(root))
            created = []
            class FakeFeatures:
                def process_streaming(self, _chunk):
                    yield np.zeros((1, 1, 40), dtype=np.float32)
            class FakeDetector:
                probability_cutoff = 0.65
                def __init__(self):
                    self.closed = False
                    created.append(self)
                def process_streaming_prob(self, _features):
                    return 0.1
                def close(self):
                    self.closed = True
            detector = MicroWakeWordDetector(config, detector_factory=lambda _path: FakeDetector(), features_factory=FakeFeatures)
            first = created[0]
            detector.reset_stream()
            self.assertTrue(first.closed)
            self.assertEqual(len(created), 2)
            self.assertIsNot(first, created[1])
    def test_microwakeword_uses_config_threshold_and_can_override_it(self):
        with tempfile.TemporaryDirectory() as root:
            config = write_micro_manifest(Path(root), cutoff=0.8)

            class FakeFeatures:
                def process_streaming(self, _chunk):
                    yield np.zeros((1, 1, 40), dtype=np.float32)

                def reset(self):
                    pass

            class FakeDetector:
                probability_cutoff = 0.8

                def process_streaming_prob(self, _features):
                    return 0.7

                def reset(self):
                    pass

                def close(self):
                    pass

            base = dict(
                detector_factory=lambda _path: FakeDetector(),
                features_factory=FakeFeatures,
            )
            from_config = MicroWakeWordDetector(config, **base)
            self.assertFalse(from_config.accept_pcm16_frame(PCM_FRAME))
            overridden = MicroWakeWordDetector(config, threshold=0.6, **base)
            self.assertTrue(overridden.accept_pcm16_frame(PCM_FRAME))


if __name__ == "__main__":
    unittest.main()
