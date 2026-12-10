# VICE release packaging

The source/test package is built with:

```powershell
python package_release.py --output C:\\Builds\\VICE_AI-Phase1-Test.zip --android-apk C:\\Builds\\app-debug.apk
```

The Android APK must be a real Gradle-built APK containing `AndroidManifest.xml` and at least one DEX file. The packager validates the APK archive before including it.

## Included
- Windows desktop source and installation scripts
- Android companion source
- Python and Android tests
- Documentation, CI workflows and dependency manifests
- `config.example.json`
- `VICE_RELEASE_MANIFEST.json` with SHA-256 hashes for every included file
- Optional CI-built Android debug APK

## Always excluded
- `config.json` (per-install settings)
- `data/`, SQLite databases and backups
- DPAPI master keys, TLS private keys and certificates
- `.env` files and browser profiles/settings/cache
- logs, temporary files, Python caches and virtual environments
- local Ollama/Vosk model files and Android build outputs
- existing APK/AAB files from the source tree (only the separately verified CI APK can be included)

The installer copies `config.example.json` to `config.json` only when `config.json` does not already exist. Existing user configuration is never overwritten.

## Gated CI release
The `windows-package-and-installer-smoke` job downloads the Linux and Windows dependency evidence (universal `uv.lock`, resolved requirements, pip-audit JSON and CycloneDX SBOMs) and includes it in the archive. It runs only after Linux/Windows regression tests, Windows SQLCipher/DPAPI/ACL tests, and both dependency audits/SBOM generation succeed. Android is validated by its separate Android job and is intentionally not a prerequisite for the Windows package; the APK can be added to a combined package in a later Android-focused validation run. It extracts the package in a disposable Windows runner directory, runs `install_and_run.bat` in install-only mode, imports VICE, validates the first-run config, reruns the packaged test suite and uploads the ZIP plus checksum.

A development source archive built locally is not a Phase 1 test release. Only the gated CI artifact is eligible for the later device-testing stage.


## 0.78.1-dev — verified Phase 1 package

The CI-gated Windows package job downloads Linux/Windows dependency evidence, builds the clean Windows source + security-evidence bundle, verifies the archive manifest/checksum, runs the installer in install-only mode in a disposable Windows runner directory, and uploads the package plus SHA-256 sidecar. The Android APK is deferred and is not required for Windows packaging. The complete gate passed in run #46145862223.

The package is a supervised test build, not a stable production release. Physical target-device acceptance remains Stage 7 and has not been performed.
