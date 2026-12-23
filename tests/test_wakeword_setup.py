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

    def test_existing_verified_model_is_reused_and_keywords_are_regenerated(self):
        with tempfile.TemporaryDirectory() as root:
            model_dir = Path(root) / "ViceAI" / "models" / setup.MODEL_NAME
            model_dir.mkdir(parents=True)
            for name in setup.REQUIRED_FILES:
                (model_dir / name).write_bytes(b"model fixture")
            (model_dir / "keywords.txt").write_text(
                "V AY1 S :2.0 #0.15 @VICE\nHH EY1 V AY1 S :2.0 #0.12 @HEY_VICE\n", encoding="utf-8"
            )
            with patch.dict(os.environ, {"LOCALAPPDATA": root}), patch.object(
                setup, "_download", side_effect=AssertionError("unexpected network download")
            ), patch.object(setup, "_generate_keywords") as generate:
                self.assertEqual(setup.main(), 0)
                generate.assert_called_once_with(model_dir)

    def test_keyword_generation_uses_phonetic_lexicon_and_phrase_sensitivity(self):
        with tempfile.TemporaryDirectory() as root:
            model_dir = Path(root)
            (model_dir / "tokens.txt").write_text("fixture", encoding="utf-8")
            (model_dir / "en.phone").write_bytes(b"fixture")
            def generate(*args, **kwargs):
                temporary = model_dir / "keywords.txt.tmp"
                temporary.write_text(
                    "V AY1 S :2.0 #0.15 @VICE\\n"
                    "HH EY1 V AY1 S :2.0 #0.12 @HEY_VICE\\n",
                    encoding="utf-8",
                )
            with patch.object(setup, "shutil") as mocked_shutil, patch.object(
                setup.subprocess, "run", side_effect=generate
            ) as run:
                mocked_shutil.which.return_value = "sherpa-onnx-cli.exe"
                setup._generate_keywords(model_dir)
            args = run.call_args.args[0]
            self.assertIn("--tokens-type", args)
            self.assertEqual(args[args.index("--tokens-type") + 1], "phone+ppinyin")
            self.assertIn("--lexicon", args)
            self.assertEqual(args[args.index("--lexicon") + 1], str(model_dir / "en.phone"))
            generated = (model_dir / "keywords.txt").read_text(encoding="utf-8")
            self.assertIn("#0.15", generated)
            self.assertIn("#0.12", generated)

    def test_failed_keyword_regeneration_preserves_previous_keywords(self):
        with tempfile.TemporaryDirectory() as root:
            model_dir = Path(root)
            for name in setup.REQUIRED_FILES:
                (model_dir / name).write_bytes(b"model fixture")
            keyword_file = model_dir / "keywords.txt"
            original = "V AY1 S @VICE\nHH EY1 V AY1 S @HEY_VICE\n"
            keyword_file.write_text(original, encoding="utf-8")
            with patch.object(setup, "shutil") as mocked_shutil, patch.object(
                setup.subprocess, "run", side_effect=RuntimeError("text2token failed")
            ):
                mocked_shutil.which.return_value = "sherpa-onnx-cli.exe"
                with self.assertRaisesRegex(RuntimeError, "text2token failed"):
                    setup._generate_keywords(model_dir)
            self.assertEqual(keyword_file.read_text(encoding="utf-8"), original)


if __name__ == "__main__":
    unittest.main()
