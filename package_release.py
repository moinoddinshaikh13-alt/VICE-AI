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
    "VERSION.txt", "README.md", "LICENSE", "main.py", "launch_vice.py", "vice/pyside6_app.py", "assets/vice.ico", "config.example.json",
    "vice/supplied_ui/__init__.py", "vice/supplied_ui/main.py",
    "vice/supplied_ui/main_window.py", "vice/supplied_ui/neural_orb.py",
    "vice/supplied_ui/vice_backend.py", "vice/supplied_ui/voice_engine.py",
    "vice/supplied_ui/gfg_ui_service.py", "vice/supplied_ui/browser_ui_service.py",
    "vice/supplied_ui/document_ui_service.py", "vice/cancellation.py",
    "vice/action_feedback.py",
    "tests/test_action_feedback.py", "tests/test_verified_action_results.py",
    "tests/test_local_intents.py", "tests/test_natural_reminders.py",
    "tests/test_supplied_ui_conversation_routing.py",
    "tests/test_system_control_postconditions.py", "tests/test_system_controls.py",
    "tests/test_emergency_stop_coordinator.py", "tests/test_shared_policy_stop.py",
    "tests/test_microphone_capture.py", "tests/test_microphone_handoff_contract.py",
    "tests/test_worker_thread_affinity_contract.py", "tests/test_stale_ui_callback_contract.py",
    "tests/test_supplied_ui_recurring_reminders_contract.py",
    "tests/test_runtime_context.py", "tests/test_runtime_context_integration.py", "tests/test_config_migrations.py",
    "tests/test_supplied_ui_navigation_contract.py", "tests/test_supplied_ui_skills_contract.py",
    "tests/test_browser_workspace_service.py", "tests/test_document_workspace_service.py",
    "vice/documents.py", "document-requirements.txt", "install_document_extras.bat",
    "install_and_run.bat", "requirements.txt", "requirements-test.txt", "desktop-requirements.txt",
    "tests/test_pyside6_ui.py", "docs/PYSIDE6_UI_MIGRATION.md", "docs/PYSIDE6_GFG_ACCEPTANCE.md",
    "scripts/ensure_shared_environment.py", "scripts/ensure_desktop_environment.py", "scripts/voice_acceptance.py",
    "setup_voice_model.bat", "setup_wakeword_model.py",
    "setup_asr_models.bat", "setup_asr_models.py", "setup_vad_model.py",
    "qwen-asr-requirements.txt", "qwen-asr-torch-requirements.txt",
    "voice-requirements.txt", "voice-optional-requirements.txt",
    "gfg-requirements.txt", "setup_gfg.bat",
    "vice/gfg_browser.py", "vice/gfg_companion.py", "vice/gfg_audio.py",
    "vice/gfg_lecture.py", "vice/gfg_runner.py",
    "tests/test_gfg_audio.py", "tests/test_gfg_browser.py",
    "tests/test_gfg_companion.py", "tests/test_gfg_lecture.py",
    "tests/test_gfg_runner.py",
    "vice/core_audio.py", "vice/wakeword.py", "vice/dictation.py",
    "vice/asr.py", "vice/qwen_asr_worker.py",
    "tests/test_desktop_environment.py", "tests/test_core_audio.py", "tests/test_wakeword.py", "tests/test_asr.py",
    "tests/test_asr_setup.py", "tests/test_vad_setup.py", "tests/test_voice_acceptance.py",
    "tests/test_wakeword_setup.py", "tests/test_dictation.py",
    "vice/gfg_orchestrator.py", "vice/gfg_scheduler.py",
    "vice/gfg_wake_tasks.py", "vice/gfg_wake_task.py",
    "tests/test_gfg_orchestrator.py", "tests/test_gfg_scheduler.py",
    "tests/test_gfg_wake_tasks.py",
    "tests/test_gfg_wake_task.py",
    "tests/test_gfg_database.py",
    "android/app/build.gradle.kts",
    "android/app/src/main/java/com/viceai/app/MainActivity.kt",
    "android/app/src/main/java/com/viceai/app/VicePairingClient.kt",
    "android/app/src/main/java/com/viceai/app/ViceRequestSigning.kt",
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


def build(source: Path, output: Path, apk: Path | None = None, evidence_dir: Path | None = None) -> dict:
    source = source.resolve(strict=True)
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
            "windows/vice-release-requirements-win.txt": "release-evidence/vice-release-requirements-windows.txt",
            "windows/pip-audit-windows.json": "release-evidence/pip-audit-windows.json",
            "windows/sbom-windows.cdx.json": "release-evidence/sbom-windows.cdx.json",
        }
        for source_name, archive_name in evidence_files.items():
            evidence_path = evidence_dir / source_name
            if evidence_path.is_symlink() or not evidence_path.is_file():
                raise ValueError(f"Required release evidence is missing or unsafe: {source_name}")
            files[archive_name] = evidence_path.read_bytes()

    manifest = {
        "product": "VICE AI",
        "version": version,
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
    return {"path": str(output), "sha256": digest, "files": len(files), "version": version}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default=str(Path(__file__).resolve().parent))
    parser.add_argument("--output", required=True)
    parser.add_argument("--android-apk")
    parser.add_argument("--evidence-dir")
    args = parser.parse_args()
    result = build(
        Path(args.source), Path(args.output),
        Path(args.android_apk) if args.android_apk else None,
        Path(args.evidence_dir) if args.evidence_dir else None
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
