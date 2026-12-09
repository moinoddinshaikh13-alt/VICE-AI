import hashlib
import io
import os
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import setup_wakeword_model as setup


class WakeWordModelInstallerTests(unittest.TestCase):
    def test_pinned_archive_digest_is_verified(self):
        with tempfile.TemporaryDirectory() as root:
            archive = Path(root) / "model.tar.bz2"
            archive.write_bytes(b"model-fixture")
            with patch.object(
                setup, "MODEL_SHA256", hashlib.sha256(b"model-fixture").hexdigest()
            ):
                setup._verify_sha256(archive)
            with patch.object(setup, "MODEL_SHA256", "0" * 64):
                with self.assertRaisesRegex(RuntimeError, "SHA-256"):
                    setup._verify_sha256(archive)

    def test_archive_path_traversal_is_rejected_before_extraction(self):
        with tempfile.TemporaryDirectory() as root:
            root_path = Path(root)
            archive_path = root_path / "malicious.tar.bz2"
            with tarfile.open(archive_path, "w:bz2") as archive:
                data = b"not allowed"
                member = tarfile.TarInfo("../escape.txt")
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
            with self.assertRaisesRegex(RuntimeError, "path traversal"):
                setup._safe_extract(archive_path, root_path / "target")
            self.assertFalse((root_path / "escape.txt").exists())

    def test_existing_verified_model_is_reused_without_network_download(self):
        with tempfile.TemporaryDirectory() as root:
            model_dir = Path(root) / "ViceAI" / "models" / setup.MODEL_NAME
            model_dir.mkdir(parents=True)
            for name in setup.REQUIRED_FILES:
                (model_dir / name).write_bytes(b"model fixture")
            (model_dir / "keywords.txt").write_text(
                "V AY1 S @VICE\nHH EY1 V AY1 S @HEY_VICE\n",
                encoding="utf-8",
            )
            with patch.dict(os.environ, {"LOCALAPPDATA": root}), patch.object(
                setup, "_download", side_effect=AssertionError("unexpected network download")
            ):
                self.assertEqual(setup.main(), 0)


if __name__ == "__main__":
    unittest.main()
