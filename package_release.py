"""Build and verify a clean VICE source/test package.

Runtime databases, credentials, user configuration, browser state, logs,
caches, build outputs and local model files are deliberately excluded.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import uuid
import zipfile

EXCLUDED_DIRS = {
    ".git", ".venv", "__pycache__", ".pytest_cache", ".idea", ".gradle", "build", "dist",
    "data", "backups", "models", "browser-profile", "browser-state",
    "browser-cache", "logs",
}
EXCLUDED_NAMES = {
    "config.json", "local.properties", ".env", ".env.local",
    "master-key.dpapi", "browser-settings.json",
}
EXCLUDED_SUFFIXES = {
    ".pyc", ".pyo", ".db", ".sqlite", ".sqlite3", ".log", ".bak",
    ".tmp", ".vicebackup", ".pem", ".p12", ".pfx", ".jks", ".keystore",
    ".apk", ".aab",
}
REQUIRED = {
    "VERSION.txt", "README.md", "LICENSE", "THIRD_PARTY_NOTICES.md", "third_party_licenses/fpdf2-LGPL-3.0.txt", "main.py", "launch_vice.py", "vice/pyside6_app.py", "assets/vice.ico", "config.example.json",
    "vice/supplied_ui/__init__.py", "vice/supplied_ui/main.py",
    "vice/supplied_ui/main_window.py", "vice/supplied_ui/neural_orb.py",
    "vice/supplied_ui/vice_backend.py", "vice/supplied_ui/voice_engine.py",
    "vice/supplied_ui/browser_ui_service.py",
    "vice/browser_bridge.py", "vice/browser_bridge_adapter.py",
    "vice/browser_planner.py", "vice/browser.py",
    "browser-extension/manifest.json", "browser-extension/service_worker.js",
    "browser-extension/options.html", "browser-extension/options.js",
    "browser-extension/README.md",
    "vice/supplied_ui/document_ui_service.py", "vice/supplied_ui/database_recovery.py",
    "vice/supplied_ui/background_workers.py", "vice/cancellation.py",
    "vice/action_feedback.py", "vice/database.py", "vice/database_protection.py",
    "vice/key_store.py", "vice/key_recovery.py", "vice/key_rotation.py", "vice/credential_vault.py",
    "vice/provider_registry.py", "vice/byok_transport.py", "vice/byok_consent.py",
    "vice/byok_budget.py", "vice/openai_responses.py", "vice/byok_service.py", "vice/freellmapi_gateway.py",
    "vice/sqlcipher_backend.py", "vice/security_settings.py", "vice/windows_acl.py",
    "vice/image_processing.py", "tests/test_image_processing.py",
    "security-requirements.txt", "install_security_extras.bat",
    "scripts/windows_security_acceptance.py",
    "tests/test_database_protection.py", "tests/test_key_recovery.py",
    "docs/VICE_FREELLMAPI_GATEWAY_INTEGRATION.md", "tests/test_key_rotation.py", "tests/test_credential_vault.py", "tests/test_supplied_ui_byok_contract.py", "tests/test_provider_registry.py", "tests/test_byok_transport.py", "tests/test_byok_consent.py", "tests/test_byok_budget.py", "tests/test_openai_responses.py", "tests/test_byok_service.py", "tests/test_byok_red_team.py", "tests/test_freellmapi_gateway.py", "tests/test_sqlcipher_backend.py",
    "tests/test_sqlcipher_integration.py", "vice/notifications.py",
    "vice/scheduler_worker.py", "vice/windows_notifications.py",
    "tests/test_notifications.py", "tests/test_scheduler_worker.py",
    "tests/test_scheduler_worker_notifications.py",
    "tests/test_supplied_ui_notifications_contract.py",
    "vice/backup.py", "tests/test_backup_restore.py", "tests/test_encrypted_backup.py",
    "vice/privacy_storage.py", "tests/test_privacy_storage.py",
    "vice/audio_temp.py", "tests/test_audio_temp.py",
    "tests/test_action_feedback.py", "tests/test_verified_action_results.py",
    "tests/test_local_intents.py", "tests/test_natural_reminders.py",
    "tests/test_supplied_ui_conversation_routing.py",
    "tests/test_system_control_postconditions.py", "tests/test_system_controls.py",
    "vice/ui_automation.py", "vice/visual_automation.py",
    "vice/desktop_inspection.py", "vice/windows_control.py",
    "vice/agent.py", "vice/policy.py", "vice/permission_policy.py",
    "vice/task_planner.py", "vice/system_controls.py",
    "system-requirements-pinned.txt",
    "tests/test_ui_automation.py", "tests/test_ui_automation_integration.py",
    "tests/test_visual_automation.py", "tests/test_windows_control.py",
    "tests/test_supplied_ui_action_plan.py",
    "tests/test_emergency_stop_coordinator.py", "tests/test_shared_policy_stop.py",
    "tests/test_microphone_capture.py", "tests/test_microphone_handoff_contract.py",
    "tests/test_worker_thread_affinity_contract.py", "tests/test_stale_ui_callback_contract.py",
    "tests/test_supplied_ui_recurring_reminders_contract.py",
    "tests/test_runtime_context.py", "tests/test_runtime_context_integration.py", "tests/test_config_migrations.py",
    "tests/test_supplied_ui_navigation_contract.py", "tests/test_supplied_ui_skills_contract.py",
    "tests/test_browser_workspace_service.py", "tests/test_document_workspace_service.py",
    "vice/documents.py", "document-requirements.txt", "pdf-requirements.txt", "install_document_extras.bat",
    "install_and_run.bat", "requirements.txt", "requirements-test.txt", "desktop-requirements.txt",
    "tests/test_pyside6_ui.py", "docs/PYSIDE6_UI_MIGRATION.md",
    "scripts/ensure_shared_environment.py", "scripts/ensure_desktop_environment.py", "scripts/voice_acceptance.py",
    "setup_voice_model.bat", "setup_wakeword_model.py",
    "setup_asr_models.bat", "setup_asr_models.py", "setup_vad_model.py",
    "qwen-asr-requirements.txt", "qwen-asr-torch-requirements.txt",
    "voice-requirements.txt", "voice-optional-requirements.txt",
    "vice/core_audio.py", "vice/wakeword.py", "vice/dictation.py",
    "vice/asr.py", "vice/qwen_asr_worker.py",
    "tests/test_desktop_environment.py", "tests/test_core_audio.py", "tests/test_wakeword.py", "tests/test_asr.py",
    "tests/test_asr_setup.py", "tests/test_vad_setup.py", "tests/test_voice_acceptance.py",
    "tests/test_wakeword_setup.py", "tests/test_dictation.py",
    "android/app/build.gradle.kts",
    "android/app/src/main/java/com/viceai/app/MainActivity.kt",
    "android/app/src/main/java/com/viceai/app/VicePairingClient.kt",
    "android/app/src/main/java/com/viceai/app/ViceRequestSigning.kt",
    "android/app/src/main/java/com/viceai/app/ViceNotificationStore.kt",
    "android/app/src/test/java/com/viceai/app/ViceNotificationStoreTest.kt",
}


def _is_junction(path: Path) -> bool:
    checker = getattr(path, "is_junction", None)
    if checker is not None:
        return checker()
    if os.name != "nt":
        return False
    import ctypes
    get_attributes = ctypes.windll.kernel32.GetFileAttributesW
    get_attributes.argtypes = [ctypes.c_wchar_p]
    get_attributes.restype = ctypes.c_uint32
    attributes = get_attributes(str(path))
    return attributes != 0xFFFFFFFF and bool(attributes & 0x400) and bool(attributes & 0x10)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def excluded(rel: Path) -> bool:
    parts = {part.casefold() for part in rel.parts}
    if parts & {name.casefold() for name in EXCLUDED_DIRS}:
        return True
    name = rel.name.casefold()
    if name in {x.casefold() for x in EXCLUDED_NAMES}:
        return True
    if rel.suffix.casefold() in EXCLUDED_SUFFIXES:
        return True
    if name.endswith((".crt", ".cer")) and "android" not in parts:
        return True
    return False


def _git_value(source: Path, *arguments: str) -> str:
    try:
        result = subprocess.run(
            ["git", *arguments],
            cwd=source,
            capture_output=True,
            text=True,
            timeout=2,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout.strip()


def _provenance(source: Path, source_ref=None, source_commit=None, build_id=None) -> dict:
    """Resolve traceable build identity without requiring network access."""
    resolved_ref = str(
        source_ref or os.environ.get("GITHUB_REF_NAME")
        or _git_value(source, "rev-parse", "--abbrev-ref", "HEAD") or "unknown"
    ).strip()
    resolved_commit = str(
        source_commit or os.environ.get("GITHUB_SHA")
        or _git_value(source, "rev-parse", "HEAD") or "unknown"
    ).strip()
    run_id = str(os.environ.get("GITHUB_RUN_ID", "")).strip()
    run_attempt = str(os.environ.get("GITHUB_RUN_ATTEMPT", "1")).strip() or "1"
    resolved_build_id = str(
        build_id or (f"github-{run_id}.{run_attempt}" if run_id else f"local-{uuid.uuid4().hex}")
    ).strip()
    for label, value in (
        ("source_ref", resolved_ref),
        ("source_commit", resolved_commit),
        ("build_id", resolved_build_id),
    ):
        if not value or len(value) > 512 or any(ord(char) < 32 for char in value):
            raise ValueError(f"Release provenance field {label} is invalid.")
    if resolved_commit != "unknown" and not re.fullmatch(r"[0-9a-fA-F]{40,64}", resolved_commit):
        raise ValueError("Release source commit must be a full Git SHA-1 or SHA-256 value.")
    return {
        "source_ref": resolved_ref,
        "source_commit": resolved_commit.lower() if resolved_commit != "unknown" else resolved_commit,
        "build_id": resolved_build_id,
    }


def build(
    source: Path,
    output: Path,
    apk: Path | None = None,
    evidence_dir: Path | None = None,
    *,
    source_ref=None,
    source_commit=None,
    build_id=None,
) -> dict:
    source = source.resolve(strict=True)
    provenance = _provenance(source, source_ref, source_commit, build_id)
    output = output.expanduser().resolve()
    if output == source or source in output.parents:
        raise ValueError("Package output must be outside the source tree.")
    version = (source / "VERSION.txt").read_text(encoding="utf-8").splitlines()[0].strip()
    files: dict[str, bytes] = {}
    for current, dirnames, filenames in os.walk(source, followlinks=False):
        current_path = Path(current)
        dirnames[:] = sorted(
            name for name in dirnames
            if not excluded(Path(name))
            and not (current_path / name).is_symlink()
            and not _is_junction(current_path / name)
        )
        for name in sorted(filenames):
            path = current_path / name
            if not path.is_file():
                continue
            rel = path.relative_to(source)
            # This file is generated for each output archive. Do not hash or copy
            # a stale source-tree manifest into the package before replacing it.
            if rel.as_posix() == "VICE_RELEASE_MANIFEST.json":
                continue
            if excluded(rel):
                continue
            if path.is_symlink() or _is_junction(path):
                raise ValueError(f"Refusing to package symbolic link: {rel}")
            files[rel.as_posix()] = path.read_bytes()

    missing = REQUIRED - files.keys()
    if missing:
        raise ValueError("Package is missing required files: " + ", ".join(sorted(missing)))

    if apk is not None:
        apk = apk.expanduser().resolve(strict=True)
        if not zipfile.is_zipfile(apk):
            raise ValueError("Android APK is not a valid ZIP archive.")
        with zipfile.ZipFile(apk) as zf:
            names = set(zf.namelist())
            if "AndroidManifest.xml" not in names or not any(
                n.startswith("classes") and n.endswith(".dex") for n in names
            ):
                raise ValueError("Android APK is missing its manifest or DEX payload.")
        files["android-artifacts/VICE-Android-debug.apk"] = apk.read_bytes()

    if evidence_dir is not None:
        evidence_dir = evidence_dir.expanduser().resolve(strict=True)
        evidence_files = {
            "linux/uv.lock": "release-evidence/uv.lock",
            "linux/vice-release-requirements.txt": "release-evidence/vice-release-requirements-linux.txt",
            "linux/pip-audit.json": "release-evidence/pip-audit-linux.json",
            "linux/sbom.cdx.json": "release-evidence/sbom-linux.cdx.json",
            "linux/pip-audit-pdf.json": "release-evidence/pip-audit-pdf-linux.json",
            "linux/sbom-pdf.cdx.json": "release-evidence/sbom-pdf-linux.cdx.json",
            "windows/vice-release-requirements-win.txt": "release-evidence/vice-release-requirements-windows.txt",
            "windows/pip-audit-windows.json": "release-evidence/pip-audit-windows.json",
            "windows/sbom-windows.cdx.json": "release-evidence/sbom-windows.cdx.json",
            "windows/pip-audit-pdf-windows.json": "release-evidence/pip-audit-pdf-windows.json",
            "windows/sbom-pdf-windows.cdx.json": "release-evidence/sbom-pdf-windows.cdx.json",
        }
        for source_name, archive_name in evidence_files.items():
            evidence_path = evidence_dir / source_name
            if evidence_path.is_symlink() or not evidence_path.is_file():
                raise ValueError(f"Required release evidence is missing or unsafe: {source_name}")
            files[archive_name] = evidence_path.read_bytes()

    manifest = {
        "product": "VICE AI",
        "version": version,
        **provenance,
        "package_type": "phase1-test-source-android-debug-and-security-evidence" if apk and evidence_dir else ("phase1-test-source-and-security-evidence" if evidence_dir else ("phase1-test-source-and-android-debug" if apk else "development-source")),
        "file_count": len(files) + 1,
        "files": {name: sha256(data) for name, data in sorted(files.items())},
        "excluded_runtime_data": True,
    }
    files["VICE_RELEASE_MANIFEST.json"] = json.dumps(
        manifest, indent=2, sort_keys=True
    ).encode("utf-8") + b"\n"

    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in sorted(files.items()):
            archive.writestr(name, data)

    with zipfile.ZipFile(output, "r") as archive:
        names = set(archive.namelist())
        if any(Path(name).name.casefold() in {x.casefold() for x in EXCLUDED_NAMES} for name in names):
            raise RuntimeError("Sensitive runtime configuration leaked into the package.")
        if any(Path(name).suffix.casefold() in EXCLUDED_SUFFIXES - {".apk"} for name in names):
            raise RuntimeError("A forbidden runtime or secret file leaked into the package.")
        embedded = json.loads(archive.read("VICE_RELEASE_MANIFEST.json"))
        for name, digest in embedded["files"].items():
            if sha256(archive.read(name)) != digest:
                raise RuntimeError(f"Package integrity check failed for {name}.")
        if embedded["file_count"] != len(names):
            raise RuntimeError("Package manifest file count does not match the archive.")

    digest = sha256(output.read_bytes())
    checksum = output.with_suffix(output.suffix + ".sha256")
    checksum.write_text(f"{digest}  {output.name}\n", encoding="ascii")
    return {
        "path": str(output),
        "sha256": digest,
        "files": len(files),
        "version": version,
        **provenance,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default=str(Path(__file__).resolve().parent))
    parser.add_argument("--output", required=True)
    parser.add_argument("--android-apk")
    parser.add_argument("--evidence-dir")
    parser.add_argument("--source-ref")
    parser.add_argument("--source-commit")
    parser.add_argument("--build-id")
    args = parser.parse_args()
    result = build(
        Path(args.source), Path(args.output),
        Path(args.android_apk) if args.android_apk else None,
        Path(args.evidence_dir) if args.evidence_dir else None,
        source_ref=args.source_ref,
        source_commit=args.source_commit,
        build_id=args.build_id,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
