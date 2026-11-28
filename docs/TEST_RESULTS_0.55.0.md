# VICE AI 0.55.0-dev — Verification Record

Date: 2026-11-27
Environment: Linux container, Python 3.13, OpenJDK 21.

## Results

- Python unittest discovery: **84 tests passed, 0 failures, 0 errors**.
- Python compileall (`main.py`, `vice/`, `tests/`): **passed**.
- Companion server constructor default: loopback-only `127.0.0.1` — tested.
- Companion CLI default: loopback-only `127.0.0.1` — tested.
- Explicit `--host 0.0.0.0` opt-in path — tested at CLI argument routing level.
- Natural-language memory/process question routing — regression test passed.
- Browser policy test no longer depends on external DNS resolution.

## Warnings / limitations

- The test runner emitted Python `ResourceWarning` messages for SQLite connections and temporary directories in existing tests. They did not fail the suite, but should be cleaned up.
- Android Gradle build was **not run**: `gradle` is not installed in this environment. Java 21 is present, but the documented Android build toolchain and Android SDK are not verified.
- Windows-specific behavior was not run: `start_companion.bat`, Windows Firewall profile restrictions, Windows ACLs, Registry startup, audio, OCR/Tesseract and window controls require a Windows machine.
- No physical Android device/emulator, packet capture, penetration test, fuzzing, dependency vulnerability scan, or independent security assessment was performed.
- No claim of production readiness or security certification is made.

## Important unresolved security blockers

- VICE's SQLite database and legacy ZIP backups are not encrypted by VICE.
- TLS private-key Windows ACLs are not hardened/verified.
- Browser DNS-rebinding / TOCTOU protection is incomplete.
- Replay nonces are in-memory and reset on service restart.
- Notification history and persistent browser profile data are not encrypted by VICE.
