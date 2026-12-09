## Unreleased — Core Audio and local ASR reliability

- Resolve Windows default capture through Core Audio, preferring eConsole and falling back to eCommunications; match the actual IMMDevice endpoint ID to PortAudio/WASAPI and reject ambiguous mappings.
- Share microphone resolution between wake-word and push-to-talk. Both react to Core Audio endpoint notifications and recover after headset/default-device changes.
- Use Sherpa-ONNX keyword spotting as the primary VICE wake-word detector, with Vosk retained only as a compatibility wake-word fallback. Correct the Vosk small-model archive validation so it does not require graph/words.txt.
- Integrate Qwen3-ASR 0.6B-HF in an isolated persistent Python 3.12 Transformers worker, NVIDIA Parakeet TDT 0.6B v3 int8 ONNX through sherpa-onnx, and Faster-Whisper as the multilingual fallback.
- Add setup_asr_models.bat with an immutable Qwen model revision, the current 2026-11-07 Parakeet archive size/SHA-256 pin, safe extraction/retry logic and persistent LocalAppData model caches. Qwen uses CUDA only when at least 4 GiB VRAM is free and retries model initialization on CPU if CUDA loading fails; the installer also verifies the PyTorch import and force-reinstalls the CPU wheel after a CUDA package/import failure.
- Keep Windows Auto on Qwen then Faster-Whisper until Parakeet's NeMo-TDT decoder passes HP Victus acceptance. Parakeet remains explicitly selectable for supervised testing; Hindi/Hinglish are never routed to it.
- Reject Vosk for full-sentence transcription; it is used only by the wake-word compatibility path.
- Add ASR routing, model-installer, Core Audio, push-to-talk recovery and shared-environment regression tests. The new PR HEAD still requires a fresh CI run and physical HP Victus acceptance.
- DICTATE remains local and copies the exact transcript to the clipboard. Global hotkey dictation and automatic text insertion are not part of this increment.

## Unreleased — shared Windows Python environment

- New ZIP extractions reuse a VICE-wide Python environment under %LOCALAPPDATA%\ViceAI\python-environments instead of downloading core dependencies into every package folder.
- Each shared environment is keyed by the Python runtime and all shipped dependency manifests. A changed dependency set gets a new environment; older environments are retained so older VICE folders are not silently broken.
- Each package keeps its familiar .venv path as a Windows directory junction, preserving compatibility with existing launchers, optional installers, tests and the background scheduler.
- Existing real per-folder .venv installations are preserved. The installer no longer upgrades pip on every launch.
- Added Windows integration tests for reuse, dependency-change isolation and retention of previous environments.

## 0.85.0-dev — Windows integration and voice recognition sync (2026-12-06)

- Integrated Faster-Whisper as the preferred local push-to-talk recognizer, with cached model loading, language/initial-prompt settings, Windows NVIDIA pip-DLL discovery, CUDA-to-CPU fallback and Vosk fallback.
- Improved the opt-in Vosk wake-word listener to inspect partial hypotheses as well as final results.
- Integrated the exact-name direct app-launch route for unambiguous application requests while preserving PolicyBroker approval and the existing allowlist.
- Synced the latest response-panel idle behavior and chat Rename/Delete control placement.
- Added regression coverage for Faster-Whisper readiness/transcription selection, partial wake-word results and exact app-launch matching.
- Updated the optional voice requirements, example configuration, setup documentation, current-state/acceptance records and runtime-data .gitignore exclusions.
- Set the example Quick-mode model to `qwen3:4b-instruct-2507-q4_K_M` while retaining `qwen3:4b` for reasoning; documented that the optional fast model must already be installed in Ollama.
- No database schema, user database, runtime config, Piper/Windows TTS implementation or permission policy changes.
- Focused isolated tests: 13 voice/wake-word tests and 10 app-launch planner tests passed. The user also reported Windows Python 3.12 compilation, voice tests, pip check and VICE launch passed.
- Integrated source commit: `ec9cb933715ff4fad30b49d8a27019e5265dbd6d`. GitHub Actions push run [#735](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47590604141) passed **13/13 jobs**, including Linux/Windows Python matrices, Windows SQLCipher/DPAPI/ACL, Android debug build/tests, Linux/Windows dependency audit/SBOM, and the Windows clean-install/package smoke. The source + Android APK test package and checksum were uploaded.
- Target Windows action-launch/wake-word acceptance, microphone recovery and ambiguous “open settings” routing remain open.

## 0.78.0-dev — authenticated key rotation and release evidence

- Strengthened master-key rotation to authenticate and structurally validate the encrypted VICE backup ZIP before a staged database rekey.
- Added bounds, CRC, SQLite header, metadata and archive-path validation; arbitrary authenticated payloads are rejected.
- Added a negative backup-validation regression test.
- Extended Windows SQLCipher/DPAPI/ACL CI through Python 3.14.
- Extended the final package with the universal lockfile, Linux/Windows resolved requirements, pip-audit reports and CycloneDX SBOMs. Packaging remains gated on all validation jobs.

## 0.77.0-dev — gated Phase 1 release packaging

- Added `config.example.json`; the Windows installer creates `config.json` only when none exists and never overwrites user settings.
- Added non-interactive installer smoke-test mode for Windows CI.
- Added a clean source/APK packager with strict runtime-data exclusions, embedded file hashes and a SHA-256 checksum.
- Added a Windows-native dependency audit/SBOM job.
- Added a final Windows CI job gated on every Python, Windows security, dependency audit and Android build job. It extracts the package, runs the installer in install-only mode, imports VICE, executes the packaged regression suite and uploads the test bundle.
- The final CI workflow has not run yet; no Phase 1 test-ready package is claimed.

## 0.76.0-dev — crash-recoverable key rotation and release packaging

- Added staged SQLCipher master-key rotation with a DPAPI-protected crash-recovery journal and startup recovery.
- Added `/rotatekey` with an authenticated encrypted backup, new recovery envelope, separate passphrases and explicit approval.
- Added five key-rotation unit tests and a real SQLCipher rotation integration test for Windows CI.
- Added a clean package generator and installer smoke-test mode; runtime config and user data are excluded from packages.

## 0.76.0-dev — companion protocol correction and release validation improvements

- Fixed a critical Android PC-to-phone download authentication defect: that request previously encoded literal backslash-n separators, while the PC expects actual newline separators.
- Centralized Android HMAC request signing for chat, ping, and shared-file downloads.
- Added pure-JVM signing helper and three Android unit tests, including a fixed cross-language HMAC vector matching the Python companion implementation.
- Added Python-side contract tests that guard the Android signer wiring and the shared HMAC vector.
- Added pinned regression-test dependencies; repaired the malformed Excel optional-dependency requirements file.
- Added a pinned desktop-extras requirements file and updated the desktop installer to use it.
- Expanded project optional-dependency metadata so the future lockfile/SBOM can include optional feature dependencies.
- Repaired CI dependency installation and removed an unsupported `uv lock --all-extras` argument.
- Local Python suite: 265 passed, 0 failed, 7 skipped; Python compilation passed.
- Pure Kotlin signing helper compiled with kotlinc and passed the shared HMAC test vector.
- Full Android Gradle build, Windows/SQLCipher runner, dependency lock/audit/SBOM and hardware acceptance remain unverified.

# Changelog

## 0.74.0-dev — action audit review
- Added bounded `list_audit_events()` database access (1–200 newest records).
- Added `/audit [1-200]` desktop command for reviewing persistent local action events.
- Capped each displayed detail field at 500 characters and normalized line breaks.
- Added three audit-event tests.
- Added an Ollama model setup helper that reads the configured model, checks Ollama availability, and asks before downloading; subprocess calls use argument arrays, strict model-name validation and bounded timeouts.
- Added Python 3.10–3.14 checks to the Windows installer, including validation of an existing virtual environment before package installation.
- Added six model-setup tests.
- Added two companion integration tests for expired approvals and explicit rejection.
- Re-ran the complete Python regression suite: 250 passed.
- SQLCipher real-driver, dependency supply-chain and Windows/Android host acceptance remain release blockers.

## 0.73.0-dev — image previews and approved batch move
- Extended `/preview` to recognize local image files, show metadata/dimensions and optionally request a concise description from the configured local Ollama vision model.
- Local image reads now reject symlinks and require the image to be inside a configured search root.
- `/vision` now uses the same configured-root and symlink restrictions.
- Generalized batch file operations and added `/batchmove source | destination | pattern`.
- Batch move previews the complete bounded manifest, requires explicit confirmation, uses per-file PolicyBroker approvals and never overwrites existing destinations.
- Batch move warns that earlier successful moves remain completed if a later file fails; no unsafe automatic rollback is attempted.
- Added three batch-move tests and two local-vision path security tests.
- Phase 2 Windows feature code is now implemented; real Windows host acceptance tests remain pending.


## 0.72.0-dev — dependency pin refresh and supply-chain workflows
- Updated core exact pins: requests 2.34.2, pypdf 7.2.0, python-docx 1.2.0 and cryptography 50.0.2.
- Added a separate exact-pinned Windows system dependency file: psutil 7.2.2, pycaw 20260927, screen-brightness-control 0.27.2, Pillow 13.0.0 and pytesseract 0.3.13.
- Kept SQLCipher and Winotify as separately installed optional dependencies.
- Added `pyproject.toml`, `lock_dependencies.bat` and `audit_dependencies.bat`.
- Added pinned pip-audit 2.10.1; audit workflow produces JSON vulnerability report and CycloneDX JSON SBOM.
- Added `install_system_extras_pinned.bat`; existing read-only legacy system installer is unchanged.
- Added four dependency pin/workflow tests.
- **No full transitive lock, SBOM or vulnerability scan was generated** because PyPI DNS resolution failed in this environment. `uv.lock` is not present. The audit scripts are ready to run when package-index connectivity is available.


## 0.71.0-dev — managed storage inventory and privacy deletion
- Added `/privacy inventory` for metadata-only inventory of VICE configuration, database, protected key location, pairing TLS directory, app watchlist, browser profile/settings, backups and runtime logs.
- Inventory reports existence, file/directory counts, byte totals and paths; it never reads file contents.
- Directory scans are bounded to 5,000 entries and do not follow symlinks.
- Added `/privacy delete backups|logs|browser-profile|browser-settings|app-watchlist` with explicit confirmation.
- Backup deletion is restricted to VICE-generated backup naming patterns; log deletion is restricted to VICE runtime log names.
- Browser profile deletion uses the isolated VICE profile and refuses while persistent browser mode/session is active.
- Database row deletion remains separate under `/delete-data`.
- Protected master keys and pairing TLS identities are inventory-only and deliberately not deletable through the generic privacy command to avoid locking out an encrypted DB or paired devices.
- User-selected exports/downloads and Android-local storage are not automatically inventoried.
- Added eight storage inventory/deletion tests.


## 0.70.0-dev — SQLCipher-aware database routing and migration workflow
- Added explicit `database_encryption_enabled` config flag (default false).
- `vice/database.py` now routes all managed DB connections through SQLCipher when the flag is enabled; it fails closed if the key/driver is missing.
- Plaintext mode now refuses a database file that does not have the normal SQLite header, preventing silent fallback against an encrypted DB.
- Added `/dbsecurity`, `/encryptdb`, `/exportkey` and `/importkey`.
- `/encryptdb` requires the real SQLCipher driver, creates a passphrase-encrypted pre-migration backup, exports a separate passphrase-protected recovery key, then migrates and enables SQLCipher.
- Recovery import never overwrites an existing protected key.
- Encrypted backups now support SQLCipher live databases through an in-memory plaintext export, and still exclude paired-device credentials and replay nonces.
- Encrypted restore re-encrypts the staged DB before replacing an encrypted live DB.
- Legacy plaintext ZIP backup/restore are disabled while database encryption is enabled.
- Diagnostics use the configured database connection mode.
- Added tests for DB routing, encryption settings, key recovery installation, encrypted backup branch and plaintext-backup refusal.
- **Real SQLCipher package/API and Windows migration are still unverified in this environment.** Database encryption remains OFF by default until explicitly enabled.


## 0.69.0-dev — Windows private-key ACL hardening
- Added `vice/windows_acl.py` to disable inherited ACLs and grant full control to the current Windows account and SYSTEM only.
- DPAPI master-key directory and file ACLs are hardened on Windows during key load/create.
- Companion TLS private-key directory and file ACLs are hardened on Windows during certificate create/reuse.
- ACL changes use `icacls.exe` through argument arrays (no shell); failures are reported instead of silently ignored.
- Incomplete TLS certificate/key pairs are no longer silently overwritten.
- Added six ACL tests and three TLS certificate tests.
- Actual Windows ACL behavior, domain account names, UAC/elevation and recovery access still require Windows-host validation.


## 0.68.0-dev — SQLCipher backend foundation
- Added optional `sqlcipher3==0.6.5` security dependency and `install_security_extras.bat`.
- Added `vice/sqlcipher_backend.py` with SQLCipher driver detection, key-first encrypted connection, SQLCipher 4 compatibility and guarded plaintext-to-encrypted export.
- Migration requires an existing VICE encrypted `.vicebackup`, checks source integrity, checkpoints WAL, exports to a staging file, validates encrypted staging integrity and row counts, then atomically replaces the source DB.
- The migration utility never creates a plaintext rollback copy.
- Diagnostics now reports whether the SQLCipher Python driver is installed.
- Added seven mocked backend/migration tests.
- **Important:** live VICE database connections are not yet switched to SQLCipher; the live database remains plaintext. The SQLCipher wheel and migration SQL were not executable in this build environment because package download/network access was unavailable. Do not run the migration utility until the real driver is installed and Windows validation is completed.


## 0.67.0-dev — Windows notifications and opt-in app monitoring
- Added `/notifications status|enable|disable`; Windows toast notifications are OFF by default and require explicit opt-in because text may appear on the lock screen.
- Added optional `winotify==1.1.0` installer (`install_notifications.bat`); notifications gracefully fall back to the in-app transcript if unavailable.
- Due one-time and recurring reminders can produce Windows toast notifications when enabled.
- Added `/appwatch add|remove|list|status|start|stop` for user-selected process names.
- App monitoring is OFF until explicitly started and requires at least one process in the watchlist.
- The watchlist is stored under the current user's LOCALAPPDATA; monitor records only PID and exact selected process name, not command lines, window titles, executable paths or file contents.
- Monitor reports process start/exit events in the VICE transcript and optionally as Windows toasts.
- Added nine app-monitor tests, four toast tests and four notification-setting tests.
- Actual Windows toast display, lock-screen behavior and process monitoring remain untested on Windows.


## 0.66.0-dev — DNS-pinned web transport and safe downloads
- Replaced the public page reader's urllib transport with direct HTTP/HTTPS connections pinned to validated numeric DNS addresses.
- Every resolved DNS answer must be globally routable; mixed public/private answers are rejected.
- DNS is re-resolved and pinned for every redirect; redirects are bounded and HTTPS-to-HTTP downgrade is blocked.
- Environment proxies are bypassed; TLS certificate validation and hostname SNI remain enabled.
- Only default HTTP/HTTPS ports are allowed.
- Added `/download URL | destination path`, with explicit confirmation, configured-root destination restriction, 100 MB response cap, no-overwrite exclusive creation and SHA-256 result.
- Added 9 safe-transport tests and 5 download tests.
- This is source-level DNS-rebinding/TOCTOU mitigation; external security review and live Windows testing remain pending.


## 0.65.0-dev — safe ZIP archive workflows
- Added `/archive create source | destination.zip | pattern` with file manifest preview and explicit confirmation.
- Added `/archive inspect file.zip` with bounded entry listing and CRC validation.
- Added `/archive extract file.zip | new folder` with preview, explicit confirmation and staging-directory extraction.
- Archive sources, archive files and extraction destinations are restricted to configured search roots.
- ZIP validation rejects traversal, absolute/drive-qualified paths, duplicate/case-colliding entries, symlinks, oversized entries, excessive total expansion and suspicious compression ratios.
- Archive create is limited to 1,000 entries, 100 MB per file and 500 MB total uncompressed size.
- Existing archive destinations and extraction folders are never merged or overwritten.
- Added 12 tests covering safe archive workflows and malicious archive structures.


## 0.64.0-dev — file preview and approved batch copy
- Added `/preview <file>` with file metadata and bounded document text preview; reads are subject to the existing file-read approval and configured search-root policy.
- Added `/batchcopy source | destination | pattern` with a preview manifest and one explicit batch confirmation.
- Batch copy is non-recursive, limited to 25 files, 50 MB per file and 250 MB total.
- All individual copies are represented by existing PolicyBroker proposals and use the existing SHA-256 verified copy executor.
- Existing destinations, symlink folders, unsafe glob patterns and files outside configured roots are refused.
- Batch stops on the first failure and reports completed copies; it does not silently roll back already completed copies.
- Pending approvals are rejected when a batch is cancelled or fails; no stale unexecuted batch proposals remain.
- Added 12 tests for preview metadata, bounds, root checks, no-overwrite, symlinks, and partial-failure reporting.


## 0.63.0-dev — local vision model integration
- Added `OllamaClient.chat_with_image()` for image input to the already-enforced loopback-only Ollama API.
- Added `/vision "image path" | question`, requiring explicit UI confirmation and a configured `vision_model` in `config.json`.
- Added bounded image preprocessing with Pillow: supported image formats, 20 MB source cap, EXIF orientation correction, 2048×2048 resize cap and JPEG conversion.
- Image bytes are sent only to the configured local Ollama endpoint; no cloud fallback is implemented.
- The selected model must support vision and already be installed locally; default `vision_model` is empty.
- Added seven tests for image validation, preprocessing, bounds and local API payload.
- Vision output is informational only and cannot trigger PC actions.


## 0.62.0-dev — multi-monitor-aware window tiling
- Added Windows monitor work-area enumeration through `EnumDisplayMonitors` / `GetMonitorInfoW`; taskbar work areas are used.
- Added `/monitors` to list monitor work areas.
- Added `/tile exact title | layout | monitor` with left/right halves, four quadrants and centered layout presets.
- Window layout requires an exact title matching exactly one visible window and explicit UI confirmation.
- Minimized/maximized windows are restored before positioning/resizing.
- Added eight mocked layout tests for geometry bounds, duplicate title refusal, monitor validation and operation order.
- Actual monitor DPI/scaling, mixed-resolution and application-specific minimum-size behavior require Windows host testing.


## 0.61.0-dev — Windows Wi-Fi and Bluetooth controls
- Added `/wifi status` and `/wifi profiles` read-only commands.
- Added approved `/wifi connect <saved profile>` and `/wifi disconnect` commands. Connections are limited to existing Windows saved profiles; VICE never reads or displays saved passwords.
- Added `/bluetooth status` to inspect the current Windows Bluetooth PnP inventory.
- Added approved `/bluetooth enable <device number>` and `/bluetooth disable <device number>` commands. Actions re-check the exact device against current inventory and may require administrator permission.
- All Windows command execution uses argument arrays without `shell=True`; PowerShell action scripts are encoded and device IDs are quoted as literals.
- Added nine mocked wireless-control tests. Real hardware and elevation behavior still require Windows-host validation.
- Live SQLite remains plaintext; Phase 1 is not complete.


## 0.60.0-dev — encrypted backups and guarded restore
- Added `/securebackup`, `/securebackups`, `/inspectsecurebackup` and `/restoresafebackup` commands.
- Encrypted backup payloads use Scrypt (N=32768, r=8, p=1) and AES-256-GCM authenticated encryption.
- Backup snapshots are created in an in-memory SQLite database; paired-device credentials and replay nonces are excluded.
- Encrypted restore validates archive structure, schema, configuration size and database integrity before replacing live data.
- Restore creates an encrypted pre-restore backup using the same passphrase and keeps a rollback copy until initialization succeeds.
- Added tests for round-trip, wrong passphrase, tampering, no-overwrite, malformed plaintext input and restore rollback safety.
- Fixed backup schema validation to accept the additive `request_nonces` table introduced in 0.56.
- The live SQLite database remains plaintext; SQLCipher migration is still pending.


## 0.59.0-dev — encrypted master-key recovery envelope
- Added optional passphrase-protected recovery export/import for the 256-bit VICE master key.
- Uses Scrypt (N=32768, r=8, p=1) for passphrase derivation and AES-256-GCM for authenticated encryption.
- Recovery exports are written exclusively and never overwrite an existing file.
- Import validates the format, KDF parameters, field lengths and authentication tag; wrong passphrases and tampering fail closed.
- The passphrase is never stored. The recovery utility is not automatically invoked and does not yet rotate or install a key.
- Added seven isolated recovery tests.
- SQLite and backup data remain unencrypted; SQLCipher integration and safe migration are still required.


## 0.58.0-dev — protected master-key storage foundation
- Added a Windows DPAPI-backed master-key store that creates and stores a random 256-bit key protected for the current Windows user.
- Protected key files are created with exclusive-create semantics; concurrent creation does not overwrite an existing key.
- Corrupt, oversized, unreadable or invalid key files fail closed.
- Non-Windows platforms have no plaintext fallback; tests inject a fake protector.
- The key store is not yet connected to SQLite or backup encryption. Database migration, recovery-key workflow, rotation and Windows ACL verification must be completed before enabling encryption.
- Added five isolated key-store tests; full Python suite passes with 96 tests.


## 0.57.0-dev — local data inventory and deletion controls
- Added `/data` to show row counts and database size/path without displaying stored content.
- Added `/delete-data` with strict category allowlisting and a confirmation dialog before permanent deletion.
- Supported categories: chat, audit, tasks, memories, reminders and paired devices.
- Chat deletion also clears the visible transcript; paired-device deletion removes associated replay nonces and requires phones to pair again.
- The database file, configuration, backups, browser profile, logs, exports and Android-local data are not deleted by these category controls.
- Added isolated temporary-database tests for inventory, category scoping, reminder deletion, paired-device cleanup and invalid categories.
- This milestone does not encrypt SQLite or backups.


## 0.56.0-dev — persistent companion replay protection
- Added an additive SQLite `request_nonces` table with a unique `(device_id, nonce)` key and expiry index.
- Authenticated companion requests now pass both the existing in-memory replay guard and an atomic persistent nonce insert.
- Replayed signed requests remain rejected across companion service restarts for the timestamp acceptance window.
- Added isolated tests for replay persistence, device scoping, stale timestamps and malformed nonce values.
- Existing user databases are upgraded additively when VICE initializes; no existing table or user record is rewritten.
- This does not encrypt the database, protect the TLS private key with Windows ACLs, or complete the Phase 1 security work.
- Android Gradle build and Windows/Android physical-device validation remain pending.


## 0.8.0 — 2026-11-27
- Added authenticated PC-to-phone file sharing from `Documents/ViceShare`, with bounded listing/download, no arbitrary path requests, metadata revalidation and SHA-256 response verification on Android.
- Added optional Android NotificationListenerService, local-only recent-notification history, view and clear controls, and explicit Settings handoff.
- Added opt-in Vosk “Vice” wake-word listener to the Windows desktop UI; off by default, local processing, explicit stop and shutdown cleanup.
- Added explicit SQLite memory CRUD commands with category validation and delete-all confirmation.
- Added timezone-aware local reminders, one-time due claims, list/cancel commands and desktop polling.
- Added constrained structured planner for up to five explicit allowlisted app-launch steps; retains separate approval for each action.
- Added automated tests for new Python modules and HTTPS PC-to-phone transfers.
- Android build and physical Windows/Android integration remain unverified.

## 0.7.0
- Authenticated companion capabilities, Android app-launch approval, emergency stop/resume and phone-to-PC upload.


## 0.9.0 — Natural-language task planning
- Added local Ollama JSON-mode task intent parsing.
- Normal user messages can now become validated action plans instead of requiring slash commands.
- Added supported steps for allowlisted app launch, filename search, file read/summary, copy/move, open URL and public webpage extraction.
- Added whole-plan preview followed by independent per-action approvals.
- Added strict plan size, operation, field, target, destination and URL validation; unsupported or ambiguous tasks are rejected.
- Existing policy broker and execution handlers remain the only route to action execution.
- New milestone testing is intentionally deferred until the planned build work is complete.


## 0.10.0 — isolated browser workflow foundation
- Added optional Playwright/Chromium browser adapter with a VICE-only isolated context; no attachment to personal browser profiles.
- Added bounded page inspection and temporary semantic element IDs for visible links, controls and safe text fields.
- Added individually approved navigation, safe clicks, text entry, browser history actions and exact-host allowlisting.
- Added explicit opt-in persistent browser profile, opt-out and profile-clear controls.
- Added network restrictions, form/download/popup protections, sensitive-field exclusions, per-session navigation caps and emergency-stop cancellation.
- Added optional browser installer; core VICE dependencies remain unchanged.
- Browser automation source has not been tested yet; comprehensive tests remain deferred until the build phase is complete.


## 0.11.0–0.15.0 — Personal-agent capability expansion
### 0.11.0
- Added local-model, one-action-at-a-time natural-language browser workflows.
- Added public search form submission restricted to GET forms on Google, Bing and DuckDuckGo.
- Added fresh page inspection after each approved action, exact-host approvals and eight-action cap.

### 0.12.0
- Added local SQLite task-run and task-step history, status summaries and safe recovery review commands.
- Added SHA-256 verification for file copy/move.
- Recovery never automatically replays an old action.

### 0.13.0
- Added approved folder creation, no-overwrite file rename and Recycle Bin operations within configured search roots.
- Added optional focused-window typing and allowlisted keyboard shortcuts, bound to active-window title.
- Added optional bounded XLSX text extraction and installer scripts for desktop/document extras.

### 0.14.0
- Added Android local phone status, launchable-app discovery and explicit app launching.
- Added local clipboard copy of phone status; phone details are not forwarded to the PC.

### 0.15.0
- Added queued stoppable local TTS with configurable rate/volume and push-to-talk interruption.
- Added one-shot wake-word handling, listener error reporting and idle-only wake-word rearming.
- Added configurable push-to-talk duration.
- New source changes have not been tested; final Windows/Android, audio and security validation remains pending.


## 0.16.0 — responsive desktop actions
- Windows keyboard actions now execute on a dedicated worker instead of blocking the Tkinter UI.
- Emergency Stop signals cancellation during the approved-window focus wait.
- Focus and approval checks remain in place; cancellation cannot retract keystrokes already delivered.

## 0.17.0 — local diagnostics
- Added `/diagnostics` for configuration, local Ollama/model availability, SQLite integrity, Python/OS and optional capability checks.
- Diagnostics contact only a loopback Ollama endpoint and do not upload reports.

## 0.18.0 — privacy-aware backups
- Added `/backup`, `/backups` and `/inspectbackup`.
- Backups use SQLite's online backup API for a consistent snapshot.
- Paired-device credential records are excluded. Chat, memories, reminders and task history may still be personal; keep backups private.
- Restore is deliberately not automatic in this release; inspection never changes live data.

## 0.19.0 — portable user data
- Added `/exportdata` and `/importdata` for memories and pending reminders.
- Imports validate the complete file before writing and are additive; existing data is never replaced.
- Import requires an explicit confirmation. Chat history, paired devices and browser cookies are not included in this portable export.


## 0.49.1-dev — natural-language local device reports
- Added deterministic routing for clear natural-language questions about PC specifications, battery, storage, running processes, network adapters and open windows.
- Read-only device questions are answered from local system APIs without asking the language model to interpret them.
- Educational/how-to questions and ambiguous wording deliberately fall through to normal chat.
- Added focused unit-test coverage; tests remain unexecuted until the final verification phase.


## 0.53.0-dev — phone chat, on-device speech and security hardening
- Added an authenticated, TLS-pinned Android-to-PC chat endpoint processed by the local Ollama model. The endpoint is chat-only and cannot execute actions.
- Added Android on-device speech transcription on supported API 31+ devices; no cloud speech fallback is attempted. Recognized text must be reviewed and sent by the user.
- Tightened Ollama URL parsing to exact loopback hosts, closing a deceptive-hostname prefix validation weakness. The Ollama HTTP client also ignores environment proxy settings so local prompts are not silently routed through a configured HTTP proxy.
- Hardened replay nonce handling so unexpired nonces are never evicted; fail closed at cache capacity.
- Added per-client pairing attempt limits, a global attempt cap, bounded companion request workers and socket timeouts.
- Android validates pinned TLS certificate validity dates.
- Added security hardening regression tests and `docs/SECURITY_AUDIT.md`. Tests and Android build remain deferred.


## 0.54.0-dev — adaptive local model and memory retrieval
- Added conservative adaptive selection between configured fast and reasoning Ollama models, selecting only models reported as installed by the loopback Ollama service. Missing models fall back to the configured default.
- Added optional local-model memory relevance reranking with strict candidate-ID validation and lexical fallback. It is disabled by default because it adds inference latency; enable `semantic_memory_enabled` in config to use it. This is local LLM reranking, not a vector-embedding database.
- Applied the same optional memory retrieval and model selection to authenticated phone chat.
- Added model-routing tests; not run.


## 0.55.0-dev — network exposure defaults and regression fixes
- Companion server class and CLI now bind to `127.0.0.1` by default.
- Windows companion launcher asks before opting into `0.0.0.0` LAN listening for Android connectivity; it warns about Private-only firewall rules and no router port forwarding.
- Natural-language local device intent now recognizes “What is using the most memory?” without swallowing educational “What is memory?” questions.
- Browser policy unit test now mocks public DNS validation so the test suite does not require live internet.
- Added tests for companion class/CLI localhost defaults and explicit all-interface opt-in.
- Full Python suite: 84 tests passed in the development environment. Python compileall passed.
- Android Gradle build skipped because Gradle is not installed; Windows runtime, firewall behavior, and physical Android tests remain unverified.
- SQLite database and legacy ZIP backups remain unencrypted by VICE. This is not a stable or production-security release.


## 0.75.0-dev — repeatable platform validation
- Added GitHub Actions jobs for Linux Python regression tests, Windows SQLCipher/DPAPI/ACL validation, dependency locking/audit/SBOM generation and Android debug APK builds.
- Added real SQLCipher integration tests for migration, encrypted readback, wrong-key rejection and plaintext SQLite rejection.
- Added Windows-only DPAPI round-trip and disposable-file ACL smoke tests.
- Local suite: 250 passed, 0 failed, 6 skipped because SQLCipher and Windows APIs are unavailable in this Linux container.
- CI has not yet run because no GitHub repository is connected in this session. This remains a development snapshot, not a test-ready installer.

## 0.78.1-dev — Phase 1 CI-verified test package (2026-11-28)

- Fixed Windows SQLite file-handle cleanup and backup fixture transaction handling.
- Fixed path canonicalization in Windows backup/key-rotation tests and made the installer select an explicit supported Python 3.11–3.14 interpreter.
- Added SQLCipher encrypted-backup snapshot serialization for the real sqlcipher3 driver without writing plaintext snapshots to disk; preserves schema, data, indexes, triggers, views, row identifiers and autoincrement state.
- Added real-driver encrypted backup/restore and pairing/nonce redaction tests.
- Passed 274-test Linux and Windows Python matrices, real Windows SQLCipher/DPAPI/ACL checks, Android Gradle build/unit tests, both dependency audits/SBOMs and Windows clean install-only/package smoke.
- Built and checksum-verified the Phase 1 source + Android debug APK package.
- Stage 7 physical Windows/Android acceptance and independent security review remain pending; database encryption stays OFF by default.
