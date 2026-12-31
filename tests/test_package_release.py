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
        self.assertIn("version", metadata["project"]["dynamic"])
        self.assertNotIn("version", metadata["project"])
        self.assertEqual(
            metadata["tool"]["setuptools"]["dynamic"]["version"]["attr"],
            "vice.__version__",
        )
        from vice import __version__
        self.assertEqual(__version__, expected)
        display_version = expected.replace(".dev0", "-dev")
        self.assertIn(display_version, (ROOT / "README.md").read_text(encoding="utf-8"))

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
                "linux/pip-audit-pdf.json": "{}",
                "linux/sbom-pdf.cdx.json": "{}",
                "windows/vice-release-requirements-win.txt": "windows requirements",
                "windows/pip-audit-windows.json": "{}",
                "windows/sbom-windows.cdx.json": "{}",
                "windows/pip-audit-pdf-windows.json": "{}",
                "windows/sbom-pdf-windows.cdx.json": "{}",
            }
            for name, value in files.items():
                (evidence / name).write_text(value, encoding="utf-8")

            output = temp / "VICE-test.zip"
            result = build(
                ROOT, output, apk, evidence,
                source_ref="refs/heads/feature/vice-complete-refinement",
                source_commit="a" * 40,
                build_id="github-123456.1",
            )
            expected_version = (ROOT / "VERSION.txt").read_text(encoding="utf-8").splitlines()[0].strip()
            self.assertEqual(result["version"], expected_version)
            self.assertEqual(result["source_ref"], "refs/heads/feature/vice-complete-refinement")
            self.assertEqual(result["source_commit"], "a" * 40)
            self.assertEqual(result["build_id"], "github-123456.1")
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
                for required_database_security_file in (
                    "scripts/windows_security_acceptance.py",
                    "vice/image_processing.py",
                    "tests/test_image_processing.py",
                    "vice/supplied_ui/database_recovery.py",
                    "vice/supplied_ui/background_workers.py",
                    "vice/database_protection.py",
                    "vice/key_store.py",
                    "vice/credential_vault.py",
                    "vice/provider_registry.py",
                    "vice/byok_transport.py",
                    "vice/byok_consent.py",
                    "vice/byok_budget.py",
                    "vice/openai_responses.py",
                    "vice/byok_service.py",
                    "vice/freellmapi_gateway.py",
                    "tests/test_freellmapi_gateway.py",
                    "docs/VICE_FREELLMAPI_GATEWAY_INTEGRATION.md",
                    "tests/test_provider_registry.py",
                    "tests/test_byok_transport.py",
                    "tests/test_byok_consent.py",
                    "tests/test_byok_budget.py",
                    "tests/test_openai_responses.py",
                    "tests/test_byok_service.py",
                    "tests/test_byok_red_team.py",
                    "vice/key_recovery.py",
                    "vice/key_rotation.py",
                    "vice/sqlcipher_backend.py",
                    "vice/security_settings.py",
                    "vice/windows_acl.py",
                    "security-requirements.txt",
                    "install_security_extras.bat",
                    "tests/test_database_protection.py",
                    "tests/test_key_recovery.py",
                    "tests/test_key_rotation.py",
                    "tests/test_credential_vault.py",
                    "tests/test_supplied_ui_byok_contract.py",
                    "tests/test_sqlcipher_backend.py",
                    "tests/test_sqlcipher_integration.py",
                ):
                    self.assertIn(required_database_security_file, names)
                self.assertIn("vice/supplied_ui/vice_backend.py", names)
                self.assertIn("vice/request_outcome.py", names)
                self.assertIn("tests/test_supplied_ui_navigation_contract.py", names)
                self.assertIn("tests/test_supplied_ui_skills_contract.py", names)
                self.assertIn("tests/test_browser_workspace_service.py", names)
                self.assertIn("tests/test_document_workspace_service.py", names)
                self.assertIn("vice/supplied_ui/browser_ui_service.py", names)
                for required_browser_agent_file in (
                    "vice/browser_bridge.py",
                    "vice/browser_bridge_adapter.py",
                    "vice/browser_planner.py",
                    "browser-extension/manifest.json",
                    "browser-extension/service_worker.js",
                    "browser-extension/options.html",
                    "browser-extension/options.js",
                    "browser-extension/README.md",
                ):
                    self.assertIn(required_browser_agent_file, names)
                self.assertIn("vice/supplied_ui/document_ui_service.py", names)
                self.assertIn("vice/ui_automation.py", names)
                self.assertIn("vice/visual_automation.py", names)
                self.assertIn("vice/desktop_inspection.py", names)
                self.assertIn("vice/windows_control.py", names)
                self.assertIn("vice/agent.py", names)
                self.assertIn("vice/policy.py", names)
                self.assertIn("vice/permission_policy.py", names)
                self.assertIn("vice/task_planner.py", names)
                self.assertIn("vice/system_controls.py", names)
                self.assertIn("system-requirements-pinned.txt", names)
                self.assertIn("tests/test_ui_automation.py", names)
                self.assertIn("tests/test_ui_automation_integration.py", names)
                self.assertIn("tests/test_visual_automation.py", names)
                self.assertIn("tests/test_windows_control.py", names)
                self.assertIn("tests/test_supplied_ui_action_plan.py", names)
                self.assertIn("vice/cancellation.py", names)
                self.assertIn("vice/privacy_storage.py", names)
                self.assertIn("tests/test_privacy_storage.py", names)
                self.assertIn("vice/audio_temp.py", names)
                self.assertIn("tests/test_audio_temp.py", names)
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
                self.assertIn("pdf-requirements.txt", names)
                self.assertIn("THIRD_PARTY_NOTICES.md", names)
                self.assertIn("third_party_licenses/fpdf2-LGPL-3.0.txt", names)
                self.assertIn("install_document_extras.bat", names)
                self.assertIn("tests/test_pyside6_ui.py", names)
                self.assertIn("docs/PYSIDE6_UI_MIGRATION.md", names)
                self.assertIn("scripts/ensure_shared_environment.py", names)
                self.assertIn("scripts/voice_acceptance.py", names)
                self.assertIn("setup_wakeword_model.py", names)
                self.assertIn("voice-optional-requirements.txt", names)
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
                self.assertIn("android/app/src/main/java/com/viceai/app/ViceNotificationStore.kt", names)
                self.assertIn("android/app/src/test/java/com/viceai/app/ViceNotificationStoreTest.kt", names)
                self.assertIn("release-evidence/uv.lock", names)
                manifest = json.loads(archive.read("VICE_RELEASE_MANIFEST.json"))
                self.assertEqual(manifest["package_type"], "phase1-test-source-android-debug-and-security-evidence")
                self.assertEqual(manifest["source_ref"], "refs/heads/feature/vice-complete-refinement")
                self.assertEqual(manifest["source_commit"], "a" * 40)
                self.assertEqual(manifest["build_id"], "github-123456.1")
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
                "linux/pip-audit-pdf.json": "{}",
                "linux/sbom-pdf.cdx.json": "{}",
                "windows/vice-release-requirements-win.txt": "windows requirements",
                "windows/pip-audit-windows.json": "{}",
                "windows/sbom-windows.cdx.json": "{}",
                "windows/pip-audit-pdf-windows.json": "{}",
                "windows/sbom-pdf-windows.cdx.json": "{}",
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
                self.assertIn("scripts/windows_security_acceptance.py", names)
                self.assertIn("vice/image_processing.py", names)
                self.assertIn("tests/test_image_processing.py", names)
                self.assertIn("vice/supplied_ui/database_recovery.py", names)
                self.assertIn("vice/database_protection.py", names)
                self.assertIn("vice/key_rotation.py", names)
                self.assertIn("vice/key_recovery.py", names)
                self.assertIn("security-requirements.txt", names)
                self.assertIn("install_security_extras.bat", names)
                self.assertIn("vice/notifications.py", names)
                self.assertIn("tests/test_notifications.py", names)
                self.assertIn("tests/test_supplied_ui_notifications_contract.py", names)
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
