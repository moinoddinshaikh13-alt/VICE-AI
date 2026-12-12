import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from vice.wakeword import (
    FRAME_SAMPLES,
    SAMPLE_RATE,
    WakeWordListener,
    WakeWordUnavailable,
    _create_sherpa_keyword_spotter,
    _is_vice_keyword,
    _model_is_ready,
    _normalize_keyword_result,
    _retry_stream_allowed,
    _sherpa_model_files,
)


class ModelValidationTests(unittest.TestCase):
    def make_model(self, root):
        model = Path(root) / "sherpa-kws"
        model.mkdir()
        for path in _sherpa_model_files(model):
            path.write_bytes(b"fixture")
        (model / "keywords.txt").write_text(
            "v i s @VICE\nh e y v i s @HEY_VICE\n", encoding="utf-8"
        )
        return model

    def test_model_requires_all_nonempty_assets_and_both_keywords(self):
        with tempfile.TemporaryDirectory() as root:
            model = self.make_model(root)
            self.assertTrue(_model_is_ready(model))
            (model / "keywords.txt").write_text("v i s @VICE\n", encoding="utf-8")
            self.assertFalse(_model_is_ready(model))

    def test_model_rejects_empty_asset(self):
        with tempfile.TemporaryDirectory() as root:
            model = self.make_model(root)
            (model / "tokens.txt").write_bytes(b"")
            self.assertFalse(_model_is_ready(model))

    def test_creates_single_thread_cpu_streaming_spotter(self):
        captured = {}
        fake = SimpleNamespace(
            KeywordSpotter=lambda **kwargs: captured.update(kwargs) or object()
        )
        with tempfile.TemporaryDirectory() as root:
            model = self.make_model(root)
            spotter = _create_sherpa_keyword_spotter(model, fake)
        self.assertIsNotNone(spotter)
        self.assertEqual(captured["num_threads"], 1)
        self.assertEqual(captured["provider"], "cpu")
        self.assertEqual(captured["sample_rate"], SAMPLE_RATE)
        self.assertEqual(captured["keywords_file"], str(model / "keywords.txt"))

    def test_incomplete_model_fails_with_setup_guidance(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaisesRegex(WakeWordUnavailable, "setup_voice_model"):
                _create_sherpa_keyword_spotter(Path(root), SimpleNamespace(KeywordSpotter=lambda **_: object()))


class KeywordResultTests(unittest.TestCase):
    def test_normalizes_supported_sherpa_result_shapes(self):
        self.assertEqual(_normalize_keyword_result(" VICE "), "vice")
        self.assertEqual(_normalize_keyword_result("HEY_VICE"), "hey vice")
        self.assertEqual(_normalize_keyword_result({"keyword": "HEY VICE"}), "hey vice")
        self.assertEqual(_normalize_keyword_result(SimpleNamespace(keyword="VICE")), "vice")

    def test_accepts_only_configured_keywords(self):
        self.assertTrue(_is_vice_keyword("VICE"))
        self.assertTrue(_is_vice_keyword("hey vice"))
        self.assertFalse(_is_vice_keyword("device"))
        self.assertFalse(_is_vice_keyword("advice"))
        self.assertFalse(_is_vice_keyword("hello vice assistant"))
        self.assertFalse(_is_vice_keyword(""))
        self.assertFalse(_is_vice_keyword(None))


class LifecycleTests(unittest.TestCase):
    def test_initial_state_is_stopped_and_not_listening(self):
        listener = WakeWordListener("unused", keyword_model_path="unused")
        self.assertEqual(listener.state, "STOPPED")
        self.assertFalse(listener.is_alive)
        self.assertFalse(listener.listening)
        self.assertFalse(listener.stop_requested)

    def test_invalid_model_fails_before_creating_worker(self):
        errors = []
        listener = WakeWordListener("unused", keyword_model_path="missing")
        with self.assertRaises(WakeWordUnavailable):
            listener.start(lambda: None, on_error=errors.append)
        self.assertEqual(listener.state, "ERROR")
        self.assertFalse(listener.is_alive)
        self.assertEqual(len(errors), 1)

    def test_start_requires_callable_callback(self):
        listener = WakeWordListener("unused", keyword_model_path="unused")
        with self.assertRaises(TypeError):
            listener.start(None)

    def test_only_16khz_model_rate_is_accepted(self):
        with self.assertRaises(ValueError):
            WakeWordListener("unused", sample_rate=48000)

    def test_retry_policy_accepts_recovery_and_rejects_invalid_values(self):
        self.assertTrue(_retry_stream_allowed(1, True))
        self.assertTrue(_retry_stream_allowed(99, False))
        self.assertFalse(_retry_stream_allowed(0, True))
        self.assertFalse(_retry_stream_allowed("invalid", True))

    def test_stop_is_idempotent_and_sets_stop_requested(self):
        listener = WakeWordListener("unused", keyword_model_path="unused")
        listener.stop()
        listener.stop()
        self.assertTrue(listener.stop_requested)
        self.assertEqual(listener.state, "STOPPED")

    def test_status_snapshot_is_a_copy(self):
        listener = WakeWordListener("unused", keyword_model_path="unused")
        snapshot = listener.status
        snapshot["state"] = "CORRUPTED"
        self.assertEqual(listener.state, "STOPPED")


if __name__ == "__main__":
    unittest.main()
