import hashlib
import io
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import setup_asr_models


class ASRSetupSafetyTests(unittest.TestCase):
    def test_parakeet_archive_hash_verification_uses_pinned_digest(self):
        with tempfile.TemporaryDirectory() as root:
            archive = Path(root) / "archive.tar.bz2"
            archive.write_bytes(b"abc")
            digest = hashlib.sha256(b"abc").hexdigest()
            with patch.object(setup_asr_models, "PARAKEET_ARCHIVE_SIZE", 3), patch.object(
                setup_asr_models, "PARAKEET_SHA256", digest
            ):
                setup_asr_models._verify_parakeet_archive(archive)

    def test_parakeet_archive_hash_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            archive = Path(root) / "archive.tar.bz2"
            archive.write_bytes(b"abc")
            with patch.object(setup_asr_models, "PARAKEET_ARCHIVE_SIZE", 3), patch.object(
                setup_asr_models, "PARAKEET_SHA256", "0" * 64
            ):
                with self.assertRaisesRegex(RuntimeError, "SHA-256"):
                    setup_asr_models._verify_parakeet_archive(archive)

    def test_safe_extractor_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as root:
            archive_path = Path(root) / "unsafe.tar"
            with tarfile.open(archive_path, "w") as archive:
                payload = b"bad"
                member = tarfile.TarInfo("../outside.txt")
                member.size = len(payload)
                archive.addfile(member, io.BytesIO(payload))
            with self.assertRaisesRegex(RuntimeError, "unsafe|traversal"):
                setup_asr_models._safe_extract(archive_path, Path(root) / "out")

    def test_safe_extractor_rejects_symbolic_links(self):
        with tempfile.TemporaryDirectory() as root:
            archive_path = Path(root) / "link.tar"
            with tarfile.open(archive_path, "w") as archive:
                member = tarfile.TarInfo("model/link")
                member.type = tarfile.SYMTYPE
                member.linkname = "../../outside"
                archive.addfile(member)
            with self.assertRaisesRegex(RuntimeError, "unsafe"):
                setup_asr_models._safe_extract(archive_path, Path(root) / "out")

    def test_safe_extractor_accepts_regular_model_files(self):
        with tempfile.TemporaryDirectory() as root:
            archive_path = Path(root) / "safe.tar"
            with tarfile.open(archive_path, "w") as archive:
                payload = b"model"
                member = tarfile.TarInfo("model/tokens.txt")
                member.size = len(payload)
                archive.addfile(member, io.BytesIO(payload))
            destination = Path(root) / "out"
            destination.mkdir()
            setup_asr_models._safe_extract(archive_path, destination)
            self.assertEqual((destination / "model" / "tokens.txt").read_bytes(), b"model")

    def test_qwen_model_readiness_requires_config_and_weights(self):
        with tempfile.TemporaryDirectory() as root:
            model = Path(root)
            self.assertFalse(setup_asr_models._qwen_ready(model))
            (model / "config.json").write_text("{}", encoding="utf-8")
            self.assertFalse(setup_asr_models._qwen_ready(model))
            (model / "model.safetensors").write_bytes(b"weights")
            self.assertTrue(setup_asr_models._qwen_ready(model))

    def test_all_cli_option_installs_both_models(self):
        with patch.object(sys, "argv", ["setup_asr_models.py", "--all"]), patch.object(
            setup_asr_models, "install_qwen", return_value=True
        ) as qwen, patch.object(
            setup_asr_models, "install_parakeet", return_value=True
        ) as parakeet:
            self.assertEqual(setup_asr_models.main(), 0)
        qwen.assert_called_once()
        parakeet.assert_called_once()


if __name__ == "__main__":
    unittest.main()
