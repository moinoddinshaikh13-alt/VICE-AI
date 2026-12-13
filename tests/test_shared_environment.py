import os
import tempfile
import unittest
import sys
from pathlib import Path

from scripts.ensure_shared_environment import (
    _portable_shared_environment_root, _shared_environment_path,
    dependency_fingerprint, environment_key, ensure_environment,
    requirement_manifests,
)

class SharedEnvironmentFingerprintTests(unittest.TestCase):
    def test_fingerprint_tracks_shared_manifests_but_not_optional_voice_addons(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "requirements.txt").write_text("requests==2.34.2\n", encoding="utf-8")
            optional = root / "voice-requirements.txt"
            optional.write_text("vosk==0.3.45\n", encoding="utf-8")
            before = dependency_fingerprint(root)
            optional.write_text("vosk==0.3.46\n", encoding="utf-8")
            self.assertNotEqual(before, dependency_fingerprint(root))
            test_manifest = root / "requirements-test.txt"
            test_manifest.write_text("Pillow==13.0.0\n", encoding="utf-8")
            before_test_change = dependency_fingerprint(root)
            test_manifest.write_text("Pillow==13.0.1\n", encoding="utf-8")
            self.assertEqual(before_test_change, dependency_fingerprint(root))
            dev_manifest = root / "dev-security-requirements.txt"
            dev_manifest.write_text("pip-audit==2.10.1\n", encoding="utf-8")
            before_dev_change = dependency_fingerprint(root)
            dev_manifest.write_text("pip-audit==2.10.2\n", encoding="utf-8")
            self.assertEqual(before_dev_change, dependency_fingerprint(root))

            # Qwen's Transformers/PyTorch stack is installed in a separate
            # persistent environment and must not rotate the shared VICE env.
            qwen_manifest = root / "qwen-asr-requirements.txt"
            qwen_manifest.write_text("transformers==5.18.0\n", encoding="utf-8")
            torch_manifest = root / "qwen-asr-torch-requirements.txt"
            torch_manifest.write_text("torch==2.11.0\n", encoding="utf-8")
            before_asr_change = dependency_fingerprint(root)
            qwen_manifest.write_text("transformers==5.18.1\n", encoding="utf-8")
            torch_manifest.write_text("torch==2.11.1\n", encoding="utf-8")
            self.assertEqual(before_asr_change, dependency_fingerprint(root))

            # Optional Core Audio/KWS support is installed on demand into the
            # shared environment. Updating it must not rotate the core cache.
            optional_voice = root / "voice-optional-requirements.txt"
            optional_voice.write_text("sherpa-onnx==2.0.3\n", encoding="utf-8")
            before_optional_voice_change = dependency_fingerprint(root)
            before_optional_voice_key = environment_key(root, Path(sys.executable))
            optional_voice.write_text("sherpa-onnx==2.0.4\n", encoding="utf-8")
            self.assertEqual(before_optional_voice_change, dependency_fingerprint(root))
            self.assertEqual(before_optional_voice_key, environment_key(root, Path(sys.executable)))
            self.assertNotIn("voice-optional-requirements.txt", {
                path.name for path in requirement_manifests(root)
            })

            # The optional PySide6 runtime is reconciled after core setup.
            # Updating it must not create a duplicate shared environment or
            # force core dependencies to be reinstalled.
            desktop_manifest = root / "desktop-requirements.txt"
            desktop_manifest.write_text("PySide6==6.9.3\\n", encoding="utf-8")
            before_desktop_change = dependency_fingerprint(root)
            before_desktop_key = environment_key(root, Path(sys.executable))
            desktop_manifest.write_text("PySide6==6.10.3\\n", encoding="utf-8")
            self.assertEqual(before_desktop_change, dependency_fingerprint(root))
            self.assertEqual(before_desktop_key, environment_key(root, Path(sys.executable)))
            self.assertNotIn("desktop-requirements.txt", {
                path.name for path in requirement_manifests(root)
            })

    def test_environment_key_changes_when_dependency_manifest_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            requirements = root / "requirements.txt"
            requirements.write_text("requests==2.34.2\n", encoding="utf-8")
            first = environment_key(root, Path(sys.executable))
            requirements.write_text("requests==2.34.3\n", encoding="utf-8")
            second = environment_key(root, Path(sys.executable))
            self.assertNotEqual(first, second)

    def test_missing_core_manifest_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                dependency_fingerprint(Path(directory))

    def test_current_and_old_releases_resolve_to_one_portable_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "VICE-AI"
            current = root / "VICE-Current"
            previous = root / "Old-Releases" / "VICE-Previous"
            current.mkdir(parents=True)
            previous.mkdir(parents=True)
            (current / "requirements.txt").write_text("# test requirements\\n", encoding="utf-8")
            (previous / "requirements.txt").write_text("# test requirements\\n", encoding="utf-8")

            expected = root / "Shared-Dependencies" / "python-environments"
            self.assertEqual(_portable_shared_environment_root(current), expected)
            self.assertEqual(_portable_shared_environment_root(previous), expected)
            local = Path(directory) / "LocalAppData"
            self.assertEqual(
                _shared_environment_path(current, local),
                _shared_environment_path(previous, local),
            )

    def test_nonstandard_install_keeps_local_appdata_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "Standalone-VICE"
            root.mkdir()
            (root / "requirements.txt").write_text("# test requirements\\n", encoding="utf-8")
            local = Path(directory) / "LocalAppData"
            self.assertEqual(
                _shared_environment_path(root, local).parent,
                local / "ViceAI" / "python-environments",
            )

@unittest.skipUnless(os.name == "nt", "Windows junction integration test")
class SharedEnvironmentWindowsTests(unittest.TestCase):
    def test_reuse_and_dependency_change_preserve_previous_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "VICE"
            local = Path(directory) / "LocalAppData"
            root.mkdir()
            requirements = root / "requirements.txt"
            requirements.write_text("# empty test requirements\n", encoding="utf-8")

            first_python = ensure_environment(root, local)
            first_target = (root / ".venv").resolve(strict=True)
            self.assertTrue(first_python.is_file())

            second_python = ensure_environment(root, local)
            second_target = (root / ".venv").resolve(strict=True)
            self.assertEqual(first_target, second_target)
            self.assertTrue(second_python.is_file())

            requirements.write_text("# changed dependency manifest\n", encoding="utf-8")
            third_python = ensure_environment(root, local)
            third_target = (root / ".venv").resolve(strict=True)
            self.assertNotEqual(first_target, third_target)
            self.assertTrue(first_target.is_dir(), "Older shared environment must be retained.")
            self.assertTrue(first_python.is_file())
            self.assertTrue(third_python.is_file())

if __name__ == "__main__":
    unittest.main()
