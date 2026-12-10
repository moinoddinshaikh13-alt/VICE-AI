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
    def test_qwen_sidecar_dependency_versions_are_pinned_compatibly(self):
        requirements = Path(__file__).resolve().parents[1] / "qwen-asr-requirements.txt"
        entries = {
            line.strip()
            for line in requirements.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        }
        self.assertIn("transformers==5.27.0", entries)
        self.assertIn("huggingface_hub==2.6.0", entries)
        self.assertIn("setuptools==84.2.1", entries)
        torch_requirements = requirements.with_name("qwen-asr-torch-requirements.txt")
        self.assertIn("torch==2.13.0", torch_requirements.read_text(encoding="utf-8"))

    def test_qwen_installer_uses_supported_patched_cuda_wheel_channel(self):
        script = (Path(__file__).resolve().parents[1] / "setup_asr_models.py").read_text(encoding="utf-8")
        self.assertIn("https://download.pytorch.org/whl/cu130", script)
        self.assertNotIn("https://download.pytorch.org/whl/cu128", script)

    def test_upstream_model_artifacts_are_pinned_to_current_revisions(self):
        self.assertEqual(
            setup_asr_models.PARAKEET_ARCHIVE_SIZE,
            487211443,
        )
        self.assertEqual(
            setup_asr_models.PARAKEET_SHA256,
            "1495e91b59d7fc53ddca91f3431758ec99f8fa253fdb0e1e851be0f72b14b0f9",
        )
        self.assertEqual(
            setup_asr_models.QWEN_MODEL_REVISION,
            "7f1569a48a89f3e3f4dc3a5c9d28bddd903bc76c",
        )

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
            with tarfile.open(archive_path, "w:bz2") as archive:
                payload = b"bad"
                member = tarfile.TarInfo("../outside.txt")
                member.size = len(payload)
                archive.addfile(member, io.BytesIO(payload))
            with self.assertRaisesRegex(RuntimeError, "unsafe|traversal"):
                setup_asr_models._safe_extract(archive_path, Path(root) / "out")

    def test_safe_extractor_rejects_nul_in_archive_member_name(self):
        class FakeArchive:
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def getmembers(self):
                return [type("Member", (), {"name": "model/\x00escape"})()]

        with tempfile.TemporaryDirectory() as root:
            destination = Path(root) / "out"
            destination.mkdir()
            with patch("setup_asr_models.tarfile.open", return_value=FakeArchive()):
                with self.assertRaisesRegex(RuntimeError, "unsafe Parakeet archive entry"):
                    setup_asr_models._safe_extract(Path(root) / "unused.tar", destination)

    def test_safe_extractor_rejects_symbolic_links(self):
        with tempfile.TemporaryDirectory() as root:
            archive_path = Path(root) / "link.tar"
            with tarfile.open(archive_path, "w:bz2") as archive:
                member = tarfile.TarInfo("model/link")
                member.type = tarfile.SYMTYPE
                member.linkname = "../../outside"
                archive.addfile(member)
            with self.assertRaisesRegex(RuntimeError, "unsafe"):
                setup_asr_models._safe_extract(archive_path, Path(root) / "out")

    def test_safe_extractor_rejects_drive_qualified_paths(self):
        with tempfile.TemporaryDirectory() as root:
            archive_path = Path(root) / "drive.tar.bz2"
            with tarfile.open(archive_path, "w:bz2") as archive:
                payload = b"outside"
                member = tarfile.TarInfo("C:/outside.txt")
                member.size = len(payload)
                archive.addfile(member, io.BytesIO(payload))
            with self.assertRaisesRegex(RuntimeError, "unsafe"):
                setup_asr_models._safe_extract(archive_path, Path(root) / "out")

    def test_model_download_retries_transient_network_errors(self):
        with tempfile.TemporaryDirectory() as root:
            destination = Path(root) / "model.tar.bz2"
            response = io.BytesIO(b"verified")
            with patch(
                "setup_asr_models.urllib.request.urlopen",
                side_effect=[OSError("temporary network failure"), response],
            ) as open_url, patch("setup_asr_models.time.sleep"):
                setup_asr_models._download("https://example.invalid/model", destination)
            self.assertEqual(destination.read_bytes(), b"verified")
            self.assertEqual(open_url.call_count, 2)

    def test_safe_extractor_uses_data_filter_on_supported_python(self):
        class FakeArchive:
            def __init__(self):
                self.extract_kwargs = None
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def getmembers(self):
                return [tarfile.TarInfo("model/tokens.txt")]
            def extractall(self, _destination, members, **kwargs):
                self.members = members
                self.extract_kwargs = kwargs

        with tempfile.TemporaryDirectory() as root:
            destination = Path(root) / "out"
            destination.mkdir()
            archive = FakeArchive()
            with patch("setup_asr_models.tarfile.open", return_value=archive), patch.object(
                setup_asr_models.sys, "version_info", (3, 12, 0)
            ):
                setup_asr_models._safe_extract(Path(root) / "unused.tar", destination)
            self.assertEqual(archive.extract_kwargs, {"filter": "data"})

    def test_safe_extractor_keeps_python311_compatible_call(self):
        class FakeArchive:
            def __init__(self):
                self.extract_kwargs = None
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def getmembers(self):
                return [tarfile.TarInfo("model/tokens.txt")]
            def extractall(self, _destination, members, **kwargs):
                self.members = members
                self.extract_kwargs = kwargs

        with tempfile.TemporaryDirectory() as root:
            destination = Path(root) / "out"
            destination.mkdir()
            archive = FakeArchive()
            with patch("setup_asr_models.tarfile.open", return_value=archive), patch.object(
                setup_asr_models.sys, "version_info", (3, 11, 9)
            ):
                setup_asr_models._safe_extract(Path(root) / "unused.tar", destination)
            self.assertEqual(archive.extract_kwargs, {})

    def test_safe_extractor_accepts_regular_model_files(self):
        with tempfile.TemporaryDirectory() as root:
            archive_path = Path(root) / "safe.tar"
            with tarfile.open(archive_path, "w:bz2") as archive:
                payload = b"model"
                member = tarfile.TarInfo("model/tokens.txt")
                member.size = len(payload)
                archive.addfile(member, io.BytesIO(payload))
            destination = Path(root) / "out"
            destination.mkdir()
            setup_asr_models._safe_extract(archive_path, destination)
            self.assertEqual((destination / "model" / "tokens.txt").read_bytes(), b"model")

    def test_qwen_model_readiness_requires_all_processor_and_weight_assets(self):
        with tempfile.TemporaryDirectory() as root:
            model = Path(root)
            self.assertFalse(setup_asr_models._qwen_ready(model))
            (model / "config.json").write_text("{}", encoding="utf-8")
            (model / "model.safetensors").write_bytes(b"weights")
            self.assertFalse(setup_asr_models._qwen_ready(model))
            for name in setup_asr_models.QWEN_REQUIRED_FILES:
                asset = model / name
                if name == "model.safetensors":
                    continue
                asset.write_text("{}", encoding="utf-8")
            self.assertTrue(setup_asr_models._qwen_ready(model))

    def test_parakeet_readiness_requires_all_model_files(self):
        with tempfile.TemporaryDirectory() as root:
            model = Path(root)
            for name in setup_asr_models.PARAKEET_REQUIRED_FILES[:-1]:
                (model / name).write_bytes(b"model")
            self.assertFalse(setup_asr_models._parakeet_ready(model))
            (model / "tokens.txt").write_text("token 0\\n", encoding="utf-8")
            self.assertTrue(setup_asr_models._parakeet_ready(model))

    def test_parakeet_install_reuses_complete_cached_model_without_download(self):
        with tempfile.TemporaryDirectory() as root:
            root_path = Path(root)
            model = root_path / "models" / setup_asr_models.PARAKEET_MODEL_NAME
            model.mkdir(parents=True)
            for name in setup_asr_models.PARAKEET_REQUIRED_FILES:
                (model / name).write_bytes(b"cached")
            with patch.object(setup_asr_models, "_data_root", return_value=root_path), patch.object(
                setup_asr_models, "_download"
            ) as download:
                self.assertTrue(setup_asr_models.install_parakeet())
            download.assert_not_called()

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
