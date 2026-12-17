import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import setup_vad_model


class SileroVADSetupTests(unittest.TestCase):
    def test_model_path_uses_persistent_localappdata_cache(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(
            os.environ, {"LOCALAPPDATA": root}
        ):
            self.assertEqual(
                setup_vad_model.model_path(),
                Path(root) / "ViceAI" / "models" / "silero-vad" / "silero_vad.onnx",
            )

    def test_upstream_vad_artifact_is_pinned(self):
        self.assertEqual(setup_vad_model.MODEL_SIZE, 643854)
        self.assertEqual(
            setup_vad_model.MODEL_SHA256,
            "9e2449e1087496d8d4caba907f23e0bd3f78d91fa552479bb9c23ac09cbb1fd6",
        )
        self.assertTrue(setup_vad_model.MODEL_URL.endswith("/silero_vad.onnx"))

    def test_model_integrity_check_validates_size_and_sha256(self):
        payload = b"silero-vad-test"
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "silero_vad.onnx"
            path.write_bytes(payload)
            with patch.object(setup_vad_model, "MODEL_SIZE", len(payload)), patch.object(
                setup_vad_model, "MODEL_SHA256", hashlib.sha256(payload).hexdigest()
            ):
                self.assertTrue(setup_vad_model.verify_model(path))

    def test_model_integrity_check_rejects_wrong_digest(self):
        payload = b"silero-vad-test"
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "silero_vad.onnx"
            path.write_bytes(payload)
            with patch.object(setup_vad_model, "MODEL_SIZE", len(payload)), patch.object(
                setup_vad_model, "MODEL_SHA256", "0" * 64
            ):
                self.assertFalse(setup_vad_model.verify_model(path))

    def test_install_reuses_a_valid_cached_model_without_downloading(self):
        payload = b"cached-silero"
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "models" / "silero-vad" / "silero_vad.onnx"
            path.parent.mkdir(parents=True)
            path.write_bytes(payload)
            with patch.object(setup_vad_model, "model_path", return_value=path), patch.object(
                setup_vad_model, "MODEL_SIZE", len(payload)
            ), patch.object(
                setup_vad_model, "MODEL_SHA256", hashlib.sha256(payload).hexdigest()
            ), patch.object(setup_vad_model, "_download") as download:
                self.assertTrue(setup_vad_model.install())
            download.assert_not_called()

    def test_install_downloads_verifies_and_atomically_publishes_model(self):
        payload = b"new-silero"
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "models" / "silero-vad" / "silero_vad.onnx"

            def fake_download(_url, destination):
                destination.write_bytes(payload)

            with patch.object(setup_vad_model, "model_path", return_value=path), patch.object(
                setup_vad_model, "MODEL_SIZE", len(payload)
            ), patch.object(
                setup_vad_model, "MODEL_SHA256", hashlib.sha256(payload).hexdigest()
            ), patch.object(setup_vad_model, "_download", side_effect=fake_download):
                self.assertTrue(setup_vad_model.install())
            self.assertEqual(path.read_bytes(), payload)
            self.assertTrue((path.parent / "MODEL_NOTICE.txt").is_file())
            self.assertFalse(path.with_suffix(".onnx.part").exists())

    def test_check_mode_returns_failure_when_model_is_missing(self):
        with tempfile.TemporaryDirectory() as root, patch.object(
            setup_vad_model, "model_path", return_value=Path(root) / "missing.onnx"
        ):
            self.assertEqual(setup_vad_model.main(["--check"]), 1)


if __name__ == "__main__":
    unittest.main()
