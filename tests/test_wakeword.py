import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from vice.wakeword import (
    _create_sherpa_keyword_spotter,
    _has_wake_word,
    _sherpa_model_files,
)


class SherpaWakeWordModelTests(unittest.TestCase):
    def _model(self, root):
        model = Path(root) / "sherpa-kws"
        model.mkdir()
        for path in _sherpa_model_files(model):
            path.write_bytes(b"fixture")
        return model

    def test_creates_cpu_spotter_with_streaming_low_latency_model(self):
        captured = {}
        fake_sherpa = SimpleNamespace(
            KeywordSpotter=lambda **kwargs: captured.update(kwargs) or object()
        )
        with tempfile.TemporaryDirectory() as root:
            model = self._model(root)
            spotter = _create_sherpa_keyword_spotter(model, fake_sherpa)
        self.assertIsNotNone(spotter)
        self.assertEqual(captured["num_threads"], 1)
        self.assertEqual(captured["sample_rate"], 16000)
        self.assertEqual(captured["provider"], "cpu")
        self.assertEqual(captured["keywords_threshold"], 0.25)
        self.assertTrue(captured["encoder"].endswith("chunk-8-left-64.int8.onnx"))

    def test_incomplete_sherpa_model_is_rejected(self):
        fake_sherpa = SimpleNamespace(KeywordSpotter=lambda **kwargs: object())
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaisesRegex(Exception, "incomplete"):
                _create_sherpa_keyword_spotter(Path(root), fake_sherpa)


class WakeWordResultTests(unittest.TestCase):
    def test_detects_confident_exact_wake_word(self):
        self.assertTrue(_has_wake_word(json.dumps({"text":"vice","result":[{"word":"vice","conf":0.91}]})))

    def test_rejects_low_confidence_wake_word(self):
        self.assertFalse(_has_wake_word(json.dumps({"text":"vice","result":[{"word":"vice","conf":0.31}]})))

    def test_rejects_unrelated_speech_and_substrings(self):
        self.assertFalse(_has_wake_word(json.dumps({"text":"device"})))
        self.assertFalse(_has_wake_word(json.dumps({"text":"hello there"})))

    def test_exact_word_matching_is_case_insensitive(self):
        self.assertTrue(_has_wake_word(json.dumps({
            "text": "Hello VICE",
            "result": [{"word": "hello", "conf": 0.98}, {"word": "vice", "conf": 0.91}]
        })))

    def test_exact_partial_wake_word_is_recognized_for_stability_gate(self):
        self.assertTrue(_has_wake_word(json.dumps({"partial": "hey vice"})))

    def test_partial_substrings_are_not_recognized(self):
        self.assertFalse(_has_wake_word(json.dumps({"partial": "device"})))

    def test_rejects_final_text_without_word_confidence(self):
        self.assertFalse(_has_wake_word(json.dumps({"text": "hey vice"})))

    def test_partial_result_does_not_match_substrings(self):
        self.assertFalse(_has_wake_word(json.dumps({"partial": "device"})))

    def test_invalid_payload_is_safe(self):
        self.assertFalse(_has_wake_word(""))
        self.assertFalse(_has_wake_word("not json"))


if __name__ == "__main__":
    unittest.main()
