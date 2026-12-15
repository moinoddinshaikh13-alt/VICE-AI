import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from package_release import build


ROOT = Path(__file__).resolve().parents[1]


class PackageReleaseTests(unittest.TestCase):
    def test_project_metadata_version_matches_release_version(self):
        import tomllib

        metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        release_version = (
            (ROOT / "VERSION.txt").read_text(encoding="utf-8").splitlines()[0].split()[-1]
        )
        expected = release_version.replace("-dev", ".dev0")
        self.assertEqual(metadata["project"]["version"], expected)
        from vice import __version__
        self.assertEqual(__version__, expected)
        self.assertIn(release_version.split()[-1], (ROOT / "README.md").read_text(encoding="utf-8"))

    def test_builds_verified_source_apk_and_security_evidence_bundle(self):
        with tempfile.TemporaryDirectory() as folder:
            temp = Path(folder)
            apk = temp / "app-debug.apk"
            with zipfile.ZipFile(apk, "w") as archive:
                archive.writestr("AndroidManifest.xml", b"manifest")
                archive.writestr("classes.dex", b"dex")

            evidence = temp / "evidence"
            (evidence / "linux").mkdir(parents=True)
            (evidence / "windows").mkdir(parents=True)
            files = {
                "linux/uv.lock": "lock",
                "linux/vice-release-requirements.txt": "linux requirements",
                "linux/pip-audit.json": "{}",
                "linux/sbom.cdx.json": "{}",
                "windows/vice-release-requirements-win.txt": "windows requirements",
                "windows/pip-audit-windows.json": "{}",
                "windows/sbom-windows.cdx.json": "{}",
            }
            for name, value in files.items():
                (evidence / name).write_text(value, encoding="utf-8")

            output = temp / "VICE-test.zip"
            result = build(ROOT, output, apk, evidence)
            expected_version = (ROOT / "VERSION.txt").read_text(encoding="utf-8").splitlines()[0].strip()
            self.assertEqual(result["version"], expected_version)
            self.assertTrue(output.is_file())
            self.assertTrue(output.with_suffix(".zip.sha256").is_file())

            with zipfile.ZipFile(output) as archive:
                names = set(archive.namelist())
                self.assertNotIn("config.json", names)
                self.assertIn("config.example.json", names)
                self.assertIn("assets/vice.ico", names)
                self.assertIn("vice/pyside6_app.py", names)
                self.assertIn("launch_vice.py", names)
                self.assertIn("vice/supplied_ui/main_window.py", names)
                self.assertIn("vice/supplied_ui/vice_backend.py", names)
                self.assertIn("tests/test_supplied_ui_navigation_contract.py", names)
                self.assertIn("tests/test_supplied_ui_skills_contract.py", names)
                self.assertIn("tests/test_browser_workspace_service.py", names)
                self.assertIn("tests/test_document_workspace_service.py", names)
                self.assertIn("vice/supplied_ui/browser_ui_service.py", names)
                self.assertIn("vice/supplied_ui/document_ui_service.py", names)
                self.assertIn("vice/cancellation.py", names)
                self.assertIn("vice/microphone_capture.py", names)
                self.assertIn("vice/runtime_context.py", names)
                self.assertIn("tests/test_emergency_stop_coordinator.py", names)
                self.assertIn("tests/test_shared_policy_stop.py", names)
                self.assertIn("tests/test_microphone_capture.py", names)
                self.assertIn("tests/test_microphone_handoff_contract.py", names)
                self.assertIn("tests/test_worker_thread_affinity_contract.py", names)
                self.assertIn("tests/test_stale_ui_callback_contract.py", names)
                self.assertIn("tests/test_supplied_ui_recurring_reminders_contract.py", names)
                self.assertIn("tests/test_runtime_context.py", names)
                self.assertIn("tests/test_runtime_context_integration.py", names)
                self.assertIn("vice/documents.py", names)
                self.assertIn("document-requirements.txt", names)
                self.assertIn("install_document_extras.bat", names)
                self.assertIn("tests/test_pyside6_ui.py", names)
                self.assertIn("docs/PYSIDE6_UI_MIGRATION.md", names)
                self.assertIn("docs/PYSIDE6_GFG_ACCEPTANCE.md", names)
                self.assertIn("scripts/ensure_shared_environment.py", names)
                self.assertIn("scripts/voice_acceptance.py", names)
                self.assertIn("setup_wakeword_model.py", names)
                self.assertIn("voice-optional-requirements.txt", names)
                for required_gfg_file in (
                    "gfg-requirements.txt",
                    "setup_gfg.bat",
                    "vice/gfg_browser.py",
                    "vice/gfg_companion.py",
                    "vice/gfg_audio.py",
                    "vice/gfg_lecture.py",
                    "vice/gfg_runner.py",
                    "tests/test_gfg_audio.py",
                    "tests/test_gfg_browser.py",
                    "tests/test_gfg_companion.py",
                    "tests/test_gfg_lecture.py",
                    "tests/test_gfg_runner.py",
                ):
                    self.assertIn(required_gfg_file, names)
                for required_asr_file in (
                    "setup_asr_models.bat",
                    "setup_asr_models.py",
                    "setup_vad_model.py",
                    "qwen-asr-requirements.txt",
                    "qwen-asr-torch-requirements.txt",
                    "vice/asr.py",
                    "vice/qwen_asr_worker.py",
                    "tests/test_asr.py",
                    "tests/test_asr_setup.py",
                    "tests/test_vad_setup.py",
                    "tests/test_voice_acceptance.py",
                ):
                    self.assertIn(required_asr_file, names)
                self.assertIn("vice/core_audio.py", names)
                self.assertIn("vice/dictation.py", names)
                self.assertIn("android-artifacts/VICE-Android-debug.apk", names)
                self.assertIn("release-evidence/uv.lock", names)
                manifest = json.loads(archive.read("VICE_RELEASE_MANIFEST.json"))
                self.assertEqual(manifest["package_type"], "phase1-test-source-android-debug-and-security-evidence")
                for name, digest in manifest["files"].items():
                    import hashlib
                    self.assertEqual(hashlib.sha256(archive.read(name)).hexdigest(), digest)

    def test_builds_windows_source_and_security_evidence_without_android_apk(self):
        with tempfile.TemporaryDirectory() as folder:
            temp = Path(folder)
            evidence = temp / "evidence"
            (evidence / "linux").mkdir(parents=True)
            (evidence / "windows").mkdir(parents=True)
            files = {
                "linux/uv.lock": "lock",
                "linux/vice-release-requirements.txt": "linux requirements",
                "linux/pip-audit.json": "{}",
                "linux/sbom.cdx.json": "{}",
                "windows/vice-release-requirements-win.txt": "windows requirements",
                "windows/pip-audit-windows.json": "{}",
                "windows/sbom-windows.cdx.json": "{}",
            }
            for name, value in files.items():
                (evidence / name).write_text(value, encoding="utf-8")

            output = temp / "VICE-windows-test.zip"
            result = build(ROOT, output, evidence_dir=evidence)
            self.assertTrue(output.is_file())
            self.assertTrue(output.with_suffix(".zip.sha256").is_file())
            with zipfile.ZipFile(output) as archive:
                names = set(archive.namelist())
                self.assertNotIn("android-artifacts/VICE-Android-debug.apk", names)
                self.assertIn("launch_vice.py", names)
                self.assertIn("vice/supplied_ui/main_window.py", names)
                self.assertIn("release-evidence/uv.lock", names)
                manifest = json.loads(archive.read("VICE_RELEASE_MANIFEST.json"))
                self.assertEqual(
                    manifest["package_type"],
                    "phase1-test-source-and-security-evidence",
                )
                self.assertEqual(manifest["file_count"], len(names))

    def test_refuses_output_inside_source_tree(self):
        with self.assertRaisesRegex(ValueError, "outside the source tree"):
            build(ROOT, ROOT / "should-not-be-created.zip")

    def test_rejects_invalid_android_apk(self):
        with tempfile.TemporaryDirectory() as folder:
            bad_apk = Path(folder) / "bad.apk"
            bad_apk.write_bytes(b"not an apk")
            with self.assertRaisesRegex(ValueError, "valid ZIP"):
                build(ROOT, Path(folder) / "out.zip", bad_apk)


if __name__ == "__main__":
    unittest.main()
