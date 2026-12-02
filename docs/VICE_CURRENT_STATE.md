# VICE_CURRENT_STATE

Last updated: 2026-11-27
Version: 0.78.0-dev

## Implemented in source
- Windows desktop chat UI with local Ollama integration and SQLite history.
- Optional push-to-talk voice input/output (requires local Vosk model and voice dependencies).
- Commands: `/help`, `/apps`, `/open`, `/plan`, `/find`, `/read`, `/summarize`, `/copy`, `/move`, `/web`, `/readweb`, `/browser`, `/tasks`, `/task`, `/recover`, `/window`, `/folder`, `/rename`, `/recycle`, `/type`, `/hotkey`, `/remember`, `/memories`, `/forget`, `/recall`, `/remind`, `/reminders`, `/cancelreminder`, `/repeatremind`, `/repeatreminders`, `/cancelrepeat`, `/diagnostics`, `/backup`, `/backups`, `/inspectbackup`, `/restorebackup`, `/exportdata`, `/importdata`, `/system`, `/storage`, `/battery`, `/processes`, `/network`, `/inventory`, `/duplicates`, `/windows`, `/volume`, `/brightness`, `/screenshot`, `/ocr`, `/calendar`, `/emaildraft`, and `/startup`, `/security`.
- Application discovery from Windows Start Menu shortcuts and known built-in executables; discovery does not launch anything.
- Launching discovered apps only after explicit per-action approval; process-level early-exit check for spawned executables, with a truthful caveat for shortcuts.
- Structured constrained planner for up to five explicit allowlisted app-launch steps; per-step approval.
- Short-lived, single-use, action-fingerprinted approvals and emergency stop.
- File search in configured roots, skipping symlink dirs/files.
- Text, PDF, DOCX and optional XLSX extraction, bounded to 10 MB source file and 80,000 extracted characters; XLSX extraction is capped to 10 sheets, 500 rows per sheet and 50 columns per row.
- Local Ollama summarization of user-approved document text.
- Approved copy/move with no-overwrite checks and SHA-256 verification; approved folder creation, same-folder rename and Recycle Bin operations are restricted to configured roots.
- Approved browser URL opening for HTTP/HTTPS only.
- Approved, bounded read-only public webpage extraction via `/readweb`: text/HTML only, 2 MB response cap, 30,000-character output cap, 12-second timeout, at most 5 redirects, standard ports only; no scripts, cookies, forms, clicks, or browser-session access. Private/loopback/link-local/reserved address targets are rejected at URL validation and on redirects.

- Optional Playwright/Chromium browser workflow via `/browser`: isolated VICE context, bounded visible-page inspection, temporary element IDs, individually approved navigation/click/text-entry/history actions, exact-host allowlist, and explicit opt-in persistent VICE-only profile.
- Browser restrictions include public-address checks, a five-hop redirect cap, read-only HTTP methods, blocked general form submissions/downloads/popups/uploads/WebSockets, sensitive-field exclusion, same-origin network requests after text entry, 80-element/12,000-character inspection caps, 20 navigations per session, and emergency-stop cancellation. A separate approved search action is restricted to same-origin GET forms on Google, Bing and DuckDuckGo.
- Android Kotlin/Compose companion pairing UI with TLS certificate pinning and Android Keystore-encrypted token storage.
- Opt-in Windows HTTPS companion API v2 with one-use 5-minute pairing, TLS 1.2+, token hash storage, HMAC request authentication, timestamp checks, in-memory and persistent per-device nonce replay detection (SQLite-backed across service restarts), and local device revocation CLI.
- Authenticated Android app discovery and allowlisted Windows app launch requests. Each launch is proposed first and requires a separate approval tap on the initiating Android device; proposals are single-use, device-bound and expire after 60 seconds.
- Companion emergency stop/resume endpoints. This stop applies to actions submitted through the companion API; the desktop UI has its own independent emergency-stop state.
- Phone-to-PC file upload to Documents/ViceTransfers (configurable server constructor path), 25 MB maximum, sanitized filename, generated destination name, SHA-256 verification, temporary write and atomic no-overwrite placement. Upload requires confirmation in the Android app.
- PC-to-phone read-only file sharing from the dedicated Documents/ViceShare folder. The phone can list and download manually placed regular files up to 25 MB; requests are HMAC-authenticated, TLS-pinned on Android, and downloaded bytes are SHA-256 checked. No arbitrary PC paths are accepted.
- Android optional NotificationListenerService. The user must enable access in Android Settings; the app stores a capped recent-notification list locally on the phone, with view and clear controls. Notification content is not forwarded to the PC.
- Optional Windows Vosk grammar-based wake-word listener for “Vice”. It is OFF by default, requires an explicit UI action, uses the local Vosk model and microphone, and stops when disabled or the desktop app closes. It triggers once, pauses during capture/assistant work/speech, and rearms when idle. Push-to-talk duration and local TTS rate/volume are configurable. It is not a production-grade acoustic wake-word engine and needs microphone/false-trigger testing.
- Explicit local memory commands backed by SQLite: add, list, delete one, or clear all. No automatic memory extraction or background saving is performed.
- Local reminders with timezone-aware due times, one-time delivery claims, list and cancellation. The desktop UI polls every 10 seconds while running; reminders are not delivered while the app is closed.
- Structured constrained planner for explicit allowlisted app-opening sequences (up to five steps). It creates proposals only; the existing desktop flow still asks for separate approval at each step.

## Automated verification
- The 0.8.0 baseline had 45 passing Python unit/integration tests; these do not validate releases 0.9.0–0.15.0.
- The 0.9.0–0.15.0 planner, browser, workflow-history, Windows, Android and voice changes have not yet been tested, in accordance with the build-first/testing-at-the-end workflow.
- Application discovery tested only for return shape; no Windows target device test has been run.
- PDF/DOCX extraction depends on optional libraries; XLSX extraction requires `openpyxl`. None of these document formats has been revalidated with fixtures in the 0.9.0–0.15.0 source.

## Not implemented
- Reliable Windows process/window-level verification for all apps.
- General-purpose browser automation, login, password entry, form submission, payments, account changes, destructive actions, downloads/uploads, and unrestricted automation remain unsupported.
- Folder moves, recursive folder operations, permanent deletion and unrestricted file-system operations remain unsupported. File rename and Recycle Bin operations are implemented within configured roots.
- OCR/scanned PDF support.
- Android notification mirroring to the PC, phone camera integration, Android spoken replies and always-on Android wake-word operation remain unimplemented. Android on-device speech-to-text is now available as an opt-in feature on supported Android versions.
- The Android companion does not expose arbitrary remote PC control, shell/PowerShell execution, remote file reads/deletes/renames or unrestricted file-system access.
- Durable semantic embedding/vector memory and automatic memory extraction remain unimplemented. Optional local LLM memory reranking is available but disabled by default. Reminder delivery while the desktop app is closed remains unimplemented; recurring reminders are supported while the app runs.

## Verification and release blockers
- The previous 0.8.0 baseline includes 45 passing Python tests. Releases 0.9.0–0.15.0 are intentionally awaiting the final comprehensive test phase.
- Android Gradle build, Android emulator/physical-device tests, Windows microphone/wake-word tests, Windows firewall/LAN tests, and cross-device transfer tests have NOT been run in this environment.
- Source implementations now extend through 0.15.0, but comprehensive regression/integration testing, physical device validation and security review remain release blockers. Do not treat this as a production-ready assistant.


## Browser automation verification status (0.10.0)
- Playwright is optional and was not installed or run in this development pass.
- The source integration and installer are present, but no browser launch, navigation, click, text-entry, session persistence, emergency-stop, SSRF, or Windows UI test has been performed.
- Browser network policy is a defense-in-depth application control, not a guarantee against all browser/Chromium vulnerabilities or DNS rebinding. Do not use it for sensitive accounts or confidential data before independent security review.
- Run the browser checklist in `docs/TESTING.md` during the final test phase.


## Milestone 0.11.0 — Natural-language browser workflows
- Added `vice/browser_planner.py`: local-model planning of one next browser action using a bounded current-page snapshot and the latest safe element inventory.
- Ordinary-language requests with browser/website/search intent are routed to this planner.
- Actions are individually approved and executed through the existing policy broker and isolated Playwright context. The page is reinspected after each approved action.
- Workflow limit: eight actions. Cross-domain navigation/clicks require a separately approved temporary domain allowlist entry.
- Added explicit public search submission only for GET forms on Google, Bing and DuckDuckGo. General form submission remains blocked.
- Workflow page text is passed as untrusted context; page content cannot directly issue actions.

## Milestone 0.12.0 — Task history, verification and recovery
- Added additive SQLite tables `task_runs` and `task_steps`; existing messages, reminders, memories and pairing records are retained.
- Added `/tasks`, `/task ID` and `/recover ID`.
- Task history records step proposals, completion, rejection and failures. It stores summaries and action targets, not browser page contents, typed browser field values or microphone audio; search-engine query strings are omitted from action-result URLs.
- Recovery is review-only and never blindly replays a previous action.
- File copy/move now verifies full-file SHA-256 hashes. Existing application launch process verification and folder/rename checks remain.

## Milestone 0.13.0 — Expanded Windows operations and documents
- Added approved folder creation, file rename (same folder, no overwrite), and move-to-Recycle-Bin operations inside configured search roots.
- Added optional focused-window text typing and an allowlist of keyboard shortcuts. VICE captures the active window title at approval, waits up to 15 seconds for that exact window to regain focus after the approval dialog closes, and rechecks it immediately before the keyboard action. Text entry is limited to ASCII.
- Optional dependencies: `pyautogui`, `pygetwindow`, `send2trash`, installed with `install_desktop.bat`.
- Added optional `.xlsx` text extraction using `openpyxl`, with 10 MB source limit, 10 sheets, 500 rows per sheet, 50 columns per row and existing output-character cap. Install using `install_document_extras.bat`.
- No arbitrary shell/PowerShell/script execution, unrestricted mouse control, permanent file deletion or arbitrary path access has been added.

## Milestone 0.14.0 — Android local companion controls
- Added local phone model, Android version/API level, battery percentage/charging and network transport status.
- Added launchable Android app discovery through launcher intents and explicit per-app Open buttons.
- Added local Copy phone status action.
- Package visibility is declared only for launcher activities. App inventory and device status are not transmitted to the PC by these features.
- Existing secure PC pairing, file transfers, approved PC app launch and local notification access remain.

## Milestone 0.15.0 — Voice interaction improvements
- Added `SpeechController`: one local TTS worker, bounded queue, configurable rate/volume/voice ID, Stop speech and speech completion callback.
- Starting push-to-talk stops current speech. Wake-word listening is paused while VICE is busy/listening/speaking and rearmed when idle.
- Wake-word listener stops after one detection and reports model/audio stream errors.
- Push-to-talk capture duration is configurable (3–15 seconds) in `config.json`.
- Vosk and pyttsx3 remain optional. Wake-word recognition accuracy, TTS driver behavior and interruption latency are not yet validated on the target PC.

## Verification status for 0.11.0–0.15.0
- New Python tests have been added but have NOT been run, per the user's build-first/test-at-the-end instruction.
- No import, compile, test, Playwright browser launch, optional dependency install, Gradle build, emulator test, physical Android test, microphone test or Windows desktop-control test has been performed for these milestones.
- The additive database schema and Android Kotlin changes need the final test phase. Do not treat VICE 0.15.0 as production-ready.


## Release 0.19.0 additions
- 0.16: Windows desktop typing/shortcut actions run asynchronously; Emergency Stop can cancel the focus-wait phase.
- 0.17: `/diagnostics` reports local setup and capability status. Ollama probing is limited to loopback.
- 0.18: `/backup`, `/backups`, `/inspectbackup` create/list/inspect consistent SQLite + configuration archives. Paired-device records are excluded; no restore action is exposed yet.
- 0.19: `/exportdata` and `/importdata` move memories and pending reminders between VICE installations. Import is validated and additive.
- Installation and comprehensive testing remain deferred by the project workflow. This release is source-complete for the listed additions, not yet verified on the user's Windows PC or Android phone.


## Development snapshot 0.49.0-dev — Phase 1–6 foundation expansion

The current source includes the following additional features: read-only Windows system/storage/battery/process/network reports; optional approved master-volume and display-brightness controls; read-only window inventory and approved minimize/maximize/restore/activate; explicit-confirmation screenshot capture and local OCR; bounded file inventory and exact SHA-256 duplicate scans; authenticated read-only PC telemetry in the Android companion; lexical recall of explicitly saved memories; recurring local reminders; local calendar `.ics` and unsent email `.eml` exports; and rotating local exception logs.

New desktop commands: `/system`, `/storage`, `/battery`, `/network`, `/processes`, `/volume 0-100`, `/brightness 0-100`, `/windows`, `/windowaction action | exact title`, `/screenshot path`, `/ocr image_path`, `/inventory folder`, `/duplicates folder`, `/recall keywords`, `/repeatremind minutes | first_due_iso | text`, `/repeatreminders`, `/cancelrepeat id`, `/calendar title | start_iso | end_iso | output.ics`, and `/emaildraft recipient | subject | body | output.eml`.

Optional `system-requirements.txt` adds psutil, pycaw, screen-brightness-control, Pillow and pytesseract. OCR additionally requires the external Tesseract engine. The Android app exposes user-triggered authenticated read-only PC system/storage reports.

This is a Phase 1–6 foundation build, not completion of all roadmap requirements. Missing items include Wi-Fi/Bluetooth controls, richer visual understanding, Android spoken replies/always-on voice, remote notification forwarding, durable vector memory, proactive suggestions, broad external account integrations, email sending, online calendar sync, background reminder delivery, complete crash recovery and independent security review. Adaptive local model selection and optional local memory reranking are now implemented as limited foundations. The desktop app must remain running for reminders to fire.

Testing remains deliberately deferred per the user's instruction. No Python tests, compile/import checks, Gradle build, Windows runtime validation or Android device validation were performed. Do not install this development snapshot as a verified release.


## 0.49.1-dev — natural-language local reports
- Clear natural-language questions such as “show my PC specs”, “how much storage is free?”, “check my battery status”, and “what is using the most memory?” are routed to local read-only reports.
- The deterministic router runs before the local task-intent model and does not execute system changes.
- Educational/how-to questions and ambiguous messages are not intercepted.
- Focused tests have been added but intentionally not run.

## Accuracy note
- The historical milestone notes above describe features introduced in their respective development snapshots. The current source tree is the authoritative implementation.
- This source has not completed the final regression, Windows runtime, Android build/device, browser security, or independent security-review gates. It is not production-ready.


## 0.50.0-dev — guarded backup restore
- `/restorebackup <path>` restores only a validated VICE SQLite database after explicit UI confirmation.
- Creates a pre-restore backup before replacing current data; uses a staging file and attempts rollback if database initialization fails.
- Does not restore `config.json` or paired-device credentials. Existing pairing should be re-established if needed.
- Restore tests have been added but remain unexecuted under the build-first instruction.


## 0.51.0-dev — opt-in Windows startup
- `/startup status|enable|disable` manages one VICE-owned current-user Run registry value. Startup remains disabled unless the user explicitly enables it through a confirmation dialog.
- It uses the active Python interpreter and the current VICE `main.py`; it does not install a Windows service or run elevated.
- Requires Windows; no registry access occurs during ordinary VICE startup.


## 0.52.0-dev — local security status (historical milestone)
- `/security` reports desktop emergency-stop and wake-word state, paired-device names and revocation state, backup count and runtime-log size.
- It does not print tokens, hashes or device IDs, and it is explicitly not an independent security audit.


## 0.53.0-dev additions
- Android companion can send chat text to the paired PC through authenticated TLS-pinned `/v1/chat`; the endpoint uses local Ollama, persists messages in the PC database and never invokes action planning.
- Android on-device speech transcription is available on supported Android 12+ devices. There is no cloud speech fallback.
- Companion server worker count and request timeouts are bounded; pairing attempts are rate-limited per client; live replay nonces are not evicted.
- Ollama URL validation now parses the host and rejects non-loopback destinations.
- See `docs/SECURITY_AUDIT.md` for the static security/privacy findings and unresolved risks.
- No tests, Gradle build, Windows runtime checks or device tests have been run for this snapshot.


## 0.54.0-dev additions
- Configurable fast/reasoning model routing uses only installed local Ollama models and falls back to the configured default. Default models remain identical unless the user configures otherwise.
- Optional local-model memory relevance reranking is disabled by default and falls back to lexical retrieval if unavailable. It is not an embeddings/vector database.


## 0.55.0-dev — safer companion binding and regression run
- Companion server constructor and CLI default to loopback-only `127.0.0.1`.
- The Windows launcher asks before enabling all-interface binding for Android LAN connectivity.
- Natural-language local reports fixed for the phrase “What is using the most memory?”.
- Browser policy test no longer relies on live DNS.
- Automated Python suite: 84 tests passed; compileall passed.
- Android build not run (Gradle unavailable); no Windows host, firewall, or physical Android test has been performed.
- Important unresolved privacy risk: SQLite and ZIP backups remain unencrypted by VICE. Do not use this build for highly sensitive information.


## 0.56.0-dev update — persistent request replay protection

The companion now persists accepted authenticated request nonces in a new additive SQLite table. The `(device_id, nonce)` primary key makes insertion atomic under concurrent requests. Expired entries are pruned against the existing 180-second timestamp window. The existing in-memory check remains as an additional first layer. This prevents a captured signed request from becoming replayable merely because the companion process restarted.

The schema is added by the existing `database.initialize()` path. No existing user table or record is rewritten. The feature is covered by isolated temporary-database tests and HTTPS companion integration tests. The local development database was not used for migration testing.

**Security boundary:** VICE still uses ordinary SQLite and ZIP backups without encryption at rest. This milestone is not a security certification and does not close the remaining Phase 1 work.


## 0.57.0-dev update — data inventory and deletion

- `/data` reports counts for messages, audit events, paired devices, replay nonces, memories, reminders and task history. It does not display their contents.
- `/delete-data chat|audit|tasks|memories|reminders|paired-devices` asks for confirmation before deleting the selected database category.
- Deleting chat also clears the visible transcript. Deleting paired devices removes their replay nonces, so those phones must pair again.
- These controls do not delete the SQLite file, configuration, backup archives, logs, browser profile, exports or Android-local notification data. Use the separate controls for those stores; complete data erasure is still pending.


## 0.58.0-dev update — protected key storage foundation

Added `vice/key_store.py`. On Windows, it uses the current user's DPAPI profile (`CryptProtectData` / `CryptUnprotectData`) to protect a random 32-byte master key stored under `%LOCALAPPDATA%\\ViceAI\\security\\master-key.dpapi`. The key file is created exclusively, flushed to disk and never contains the raw key. A malformed or undecryptable file fails closed. Non-Windows production use deliberately raises an error instead of silently storing plaintext.

**Important:** this is key-storage infrastructure only. It is not yet wired into SQLite or backup encryption. Do not interpret this version as encrypted-at-rest VICE storage. Recovery, key rotation, ACL hardening, SQLCipher integration and migration tests are still required before encryption can be enabled.


## 0.59.0-dev update — encrypted master-key recovery envelope

Added `vice/key_recovery.py` with opt-in recovery-file export/import. It derives a wrapping key from a passphrase using Scrypt (N=32768, r=8, p=1) and encrypts the 32-byte master key with AES-256-GCM. The envelope is versioned, authenticated, bounded in size and written with exclusive-create semantics. A wrong passphrase, tampering, malformed structure or invalid KDF parameters is rejected.

This is a utility only. It does not automatically export a key, save a passphrase, rotate the active key, or connect the key to SQLite. The user must store the recovery file separately and keep the passphrase safe. Local database and backup files are still plaintext.


## 0.60.0-dev update — encrypted backup workflow

Added `vice/encrypted_backup.py` and four UI commands:
- `/securebackup [path]` prompts twice for a passphrase and creates an encrypted `.vicebackup`.
- `/securebackups` lists encrypted archives.
- `/inspectsecurebackup <path>` shows encrypted metadata without restoring.
- `/restoresafebackup <path>` prompts for the passphrase and requires confirmation before restore.

Archive encryption uses Scrypt (N=32768, r=8, p=1) and AES-256-GCM. Backup snapshots use an in-memory SQLite copy, and paired-device credentials plus replay nonces are excluded. Restore checks archive paths/entries, size limits, config shape and SQLite integrity, creates an encrypted pre-restore backup, then atomically replaces the DB with rollback on initialization failure.

**Boundary:** the current live SQLite database is still plaintext. The restore stage temporarily exists as a plaintext file and is deleted in cleanup; power loss during restore may leave a stage file for manual cleanup. Full database-at-rest encryption and SQLCipher migration remain outstanding.


## 0.61.0-dev update — Windows wireless controls

Added `vice/wireless_controls.py` and UI commands:
- `/wifi status` — reports WLAN interface information.
- `/wifi profiles` — lists saved profile names only.
- `/wifi connect "profile"` — requires confirmation and connects only to a profile already saved in Windows.
- `/wifi disconnect` — requires confirmation.
- `/bluetooth status` — lists current Bluetooth PnP devices.
- `/bluetooth enable <number>` and `/bluetooth disable <number>` — require confirmation, re-enumerate the device and target only the exact current inventory entry. Windows may require elevation.

No Wi-Fi passwords are retrieved. Pairing or connecting Bluetooth accessories is intentionally not implemented by these commands. The Windows command paths use argument arrays and do not invoke `shell=True`. Nine mocked tests pass. The actual `netsh`, PowerShell PnP cmdlets, driver behavior and administrator prompts have not been tested on the target Windows PC.


## 0.62.0-dev update — multi-monitor window layouts

Added `vice/window_layouts.py`:
- `/monitors` lists Windows monitor work areas, including negative coordinates for monitors arranged left/above the primary display.
- `/tile exact title | layout | monitor` supports left/right, four quadrants and centered window placement.
- VICE requires exactly one visible window with the exact title and asks for confirmation before moving/resizing it.
- Windows work areas exclude the taskbar. The implementation restores minimized/maximized windows before applying geometry.

Eight mocked tests pass. Real monitor DPI scaling, mixed resolutions, remote desktop, and application-specific minimum sizes remain to be tested on Windows.


## 0.63.0-dev update — local vision model

Added `vice/local_vision.py`, `OllamaClient.chat_with_image()` and `/vision "image path" | question`. The command requires a configured `vision_model` and asks for confirmation before sending the selected image to the local Ollama endpoint. The configured endpoint is already restricted to loopback by `OllamaClient`; there is no cloud fallback. Pillow preprocessing applies EXIF orientation, caps source size at 20 MB, resizes to at most 2048×2048 and encodes JPEG within a 12 MB request limit.

Set `vision_model` in `config.json` to a locally installed Ollama vision-capable model. It is intentionally empty by default because VICE cannot assume the user's installed model supports images. The assistant's vision response is informational and does not execute actions.


## 0.64.0-dev update — file previews and batch copy

Added `/preview "path"` to show file metadata and bounded extracted text after the existing PolicyBroker file-read approval. Metadata preview refuses symlinks and files above 100 MB.

Added `/batchcopy "source folder" | "destination folder" | "*.pdf"`. It is non-recursive and supports up to 25 files, 50 MB per file and 250 MB total. VICE shows a complete manifest, asks for one explicit batch confirmation, then approves each existing PolicyBroker copy proposal and calls the existing SHA-256-verifying copy executor. It refuses existing destinations and symlink folders. On failure, it stops and reports completed copies; completed copies are not automatically deleted.

Twelve new tests pass. This is a bounded copy workflow, not a general-purpose drag/drop file manager. Preview extraction remains limited to formats supported by VICE's existing document reader.


## 0.65.0-dev update — safe ZIP archive workflows

Added `vice/archive_manager.py` and `/archive create`, `/archive inspect`, `/archive extract`.
- Creation previews a bounded file manifest and requires confirmation.
- Inspection validates ZIP structure and CRCs before showing entries.
- Extraction previews entries, requires confirmation, stages into a temporary sibling directory and publishes into a new destination folder.
- Operations are restricted to configured search roots.
- Traversal/absolute/drive paths, symlink entries, duplicate/case-colliding names, oversized files, excessive total expansion and suspicious compression ratios are rejected.
- Limits: 1,000 entries, 100 MB per file, 500 MB total uncompressed size.

Twelve tests pass. This is ZIP-only; RAR/7z support is not included. Existing destinations are not merged or overwritten.


## 0.66.0-dev update — DNS-pinned web transport and safe downloads

Added `vice/safe_http.py` and moved public page reads to direct pinned HTTP/HTTPS:
- Resolve the hostname, reject the entire result set if any answer is private/reserved/non-global, then connect directly to a validated numeric IP.
- HTTPS keeps hostname SNI and certificate verification.
- No environment proxy is used.
- Every redirect is revalidated and re-resolved; each hop is pinned to the new numeric IP; max five redirects and no HTTPS downgrade.
- Only the default port for the selected scheme is accepted.

Added `/download https://public-url/file | "destination path"` with confirmation, configured-root restriction, 100 MB cap, exclusive no-overwrite file creation and SHA-256 reporting. No server-provided filename is trusted; the user chooses the destination path.

Nine transport tests and five download tests pass. The code has not undergone independent penetration testing.


## 0.67.0-dev update — Windows notifications and app monitoring

Added `vice/app_monitor.py`, `vice/windows_notifications.py` and `vice/notification_settings.py`.
- `/appwatch add chrome.exe` and `/appwatch add notepad.exe` add explicit process-name watch entries.
- `/appwatch list` shows the watchlist and currently running matching processes.
- `/appwatch start` starts background polling (5-second default); `/appwatch stop` stops it; `/appwatch status` reports state.
- Monitoring requires a non-empty watchlist and is OFF by default. The watchlist is stored under `%LOCALAPPDATA%\\ViceAI\\app_watchlist.json`.
- The monitor stores no command lines, executable paths, window titles or process content. It observes only process IDs and exact watched process names.
- `/notifications enable` asks for confirmation and persists opt-in; `/notifications disable` turns toasts off. Notifications are OFF by default because content may appear on the lock screen.
- Reminder and app-monitor toasts require the explicit notification opt-in. Install the optional toast package with `install_notifications.bat`.

Nine app-monitor tests, four toast tests and four setting tests pass. Real Windows process enumeration, toast registration, notification settings and lock-screen behavior remain unverified.


## 0.68.0-dev update — SQLCipher backend foundation

Added optional `sqlcipher3==0.6.5` in `security-requirements.txt`, installed separately with `install_security_extras.bat`. Added `vice/sqlcipher_backend.py`:
- SQLCipher driver import/detection.
- Key-first encrypted connection using a 256-bit raw key rendered as a hex blob literal.
- SQLCipher 4 compatibility and cipher-version verification.
- Guarded plaintext-to-encrypted migration requiring a VICE encrypted backup file.
- Source quick-check, WAL checkpoint, SQLCipher export to a staging file, encrypted integrity check and table row-count comparison before atomic replacement.

Seven tests use a mocked SQLCipher driver. The real `sqlcipher3` package could not be installed in this build environment (package index DNS/network unavailable), so SQLCipher API compatibility, Windows wheel loading and the migration SQL have **not** been exercised with the real driver.

**Critical boundary:** `vice/database.py` still uses standard SQLite and does not yet open the live database through SQLCipher. The live DB is still plaintext. This milestone is only backend/migration groundwork, not database encryption. Do not run the migration utility yet.


## 0.69.0-dev update — Windows private-key ACL hardening

Added `vice/windows_acl.py`. On Windows, it calls `icacls.exe` with argument arrays to disable inherited permissions and grant full control to the current account and `NT AUTHORITY\SYSTEM`. The helper is used for:
- `%LOCALAPPDATA%\\ViceAI\\security` and `master-key.dpapi`.
- `%LOCALAPPDATA%\\ViceAI\\pairing` and `server-key.pem`.

ACL failures fail closed. Existing TLS key pairs are hardened when reused. If only one half of the TLS certificate/key pair exists, VICE now refuses to silently replace it.

Six mocked ACL tests and three real local certificate tests pass. The ACL command has not been run on a Windows host; account-name edge cases, domain policies and whether the current account retains access after ACL changes must be validated on Windows.


## 0.70.0-dev update — SQLCipher-aware live DB routing

The SQLCipher backend is now connected to VICE's database access layer:
- `database_encryption_enabled` is explicit and defaults to `false`.
- `database.connect_database()` uses standard SQLite only while disabled; when enabled it requires the protected DPAPI master key and SQLCipher driver. There is no plaintext fallback.
- When disabled, a file without the standard SQLite header is refused rather than opened as if it were plaintext.
- `/dbsecurity` reports the configured state and driver availability.
- `/encryptdb` checks for SQLCipher before changing anything, creates a passphrase-encrypted pre-migration backup, creates a separate passphrase-protected recovery key file, migrates via SQLCipher export and then enables the config flag.
- `/exportkey` and `/importkey` support separately protected key recovery. Import refuses to overwrite an existing DPAPI key file.
- Encrypted backup creation uses SQLCipher to export a plaintext in-memory snapshot before AES-GCM archive encryption; paired-device records and replay nonces are removed from the snapshot.
- Encrypted restore re-encrypts the staged database before replacing an encrypted live DB.
- Legacy plaintext `/backup` and `/restorebackup` are blocked once encryption is enabled.
- Diagnostics now opens the DB using the configured backend.

**Important validation boundary:** the real `sqlcipher3==0.6.5` wheel could not be installed in this environment. The SQLCipher connection/migration/export code was tested with mocks only. The PyPI release lists CPython 3.13 Windows x86-64 wheels, but the actual driver, `serialize(name="plaintext")`, export SQL, and migration must be verified on the target Windows machine before using `/encryptdb`. <Cite ref="turn423497search1" />

No existing database was migrated or modified in this build environment. The config default remains encryption OFF.


## 0.71.0-dev update — managed storage inventory and privacy deletion

Added `vice/privacy_storage.py` and `/privacy` commands:
- `/privacy inventory` lists VICE-managed configuration, database, protected master-key location, pairing TLS directory, app watchlist, browser profile/settings, backups and logs. It reports metadata only (existence, counts, size and path), never file contents.
- Directory traversal is bounded to 5,000 entries and does not follow symlinks.
- `/privacy delete backups|logs|browser-profile|browser-settings|app-watchlist` asks for confirmation and deletes only known VICE-owned paths/naming patterns.
- Browser profile deletion is routed through the browser worker and is refused while persistence/session state prevents safe deletion.
- `/data` and `/delete-data` continue to handle database row counts and categories.

Generic deletion deliberately does not remove the DPAPI master key or TLS pairing identity; those require dedicated recovery/reset flows. User-selected exports/downloads and Android-local storage are outside this inventory.


## 0.72.0-dev update — dependency pin refresh and supply-chain workflows

Core requirements now pin:
- requests 2.34.2
- pypdf 7.2.0
- python-docx 1.2.0
- cryptography 50.0.2

The new `system-requirements-pinned.txt` pins psutil 7.2.2, pycaw 20260927, screen-brightness-control 0.27.2, Pillow 13.0.0 and pytesseract 0.3.13. `install_system_extras_pinned.bat` installs those optional Windows dependencies. SQLCipher and Winotify remain optional separate installs.

Added `pyproject.toml`, `lock_dependencies.bat` and `audit_dependencies.bat`. The audit workflow uses pip-audit 2.10.1 and emits a JSON vulnerability report plus CycloneDX JSON SBOM.

**Supply-chain validation limitation:** attempts to generate `uv.lock` and run a vulnerability audit could not reach `pypi.org` because DNS resolution failed. No full transitive lockfile, SBOM or audit result is included. Exact direct pins are present, but they do not replace a full transitive lock.


## 0.73.0-dev update — image previews and approved batch move

- `/preview <image>` now shows file metadata and dimensions, and when `vision_model` is configured, offers a short description from the local Ollama vision model.
- Image preview and `/vision` require the image to be within configured search roots and reject symbolic links.
- Added `/batchmove "source folder" | "destination folder" | "*.pdf"`.
- Batch move previews all files, requires explicit confirmation, uses per-file PolicyBroker approval and refuses overwrite.
- If a later move fails, earlier successful moves remain completed; VICE reports partial completion rather than trying to move files back and risking data loss.

The Python suite has 239 passing tests. Phase 2 feature implementation is complete at code level. Windows 10/11 integration, wireless adapter behavior, monitor layouts, display controls, notification center, app monitoring and real file workflows still need acceptance testing on a Windows host.


## 0.74.0-dev addition
- `/audit [1-200]` displays the newest persistent action-audit events. It is bounded to 200 rows and truncates each displayed detail field to 500 characters. Audit details may contain paths; the log is not tamper-proof.

- First-run setup now checks the configured Ollama model and asks before downloading it (`setup_model.bat` / `setup_model.py`). The Windows installer validates Python 3.10–3.14 and checks an existing `.venv` before installing packages.


## 0.75.0-dev — validation pipeline groundwork
- Added `.github/workflows/validation.yml` for Linux Python regression, Windows SQLCipher/DPAPI/ACL tests, dependency lock/audit/SBOM and Android Gradle debug builds.
- Added real SQLCipher integration tests and Windows-only DPAPI/ACL smoke tests.
- Local suite: 250 passed, 0 failed, 6 environment-dependent skips; compileall passed.
- CI workflows have not executed: this workspace is not connected to a GitHub repository.


## 0.76.0-dev — Android protocol correction and release pipeline improvements

- Centralized Android request signing in `ViceRequestSigning.kt`.
- Corrected the shared-file download request to use the exact newline-delimited HMAC canonical message expected by the Python PC companion.
- Added Android JVM tests and a fixed HMAC vector shared with Python tests.
- Added pinned test and desktop dependency files; corrected the Excel optional dependency file.
- Expanded optional dependency declarations for lockfile/SBOM coverage.
- Fixed the CI `uv lock` invocation and included test-only dependencies in Python CI jobs.
- Python regression suite: 259 passed, 6 skipped (4 SQLCipher real-driver tests and 2 Windows DPAPI/ACL smoke tests).
- `compileall` passed. The pure Kotlin signing helper compiled and matched the Python HMAC vector.
- No Android APK was built; no Windows runner or dependency audit has executed. This remains development-only.


## 0.76.0-dev — key rotation, Android protocol correction and package groundwork

- `vice/key_rotation.py` now rotates SQLCipher keys through a staged copy. It verifies an authenticated encrypted backup, rekeys the stage, compares integrity/table counts, writes a DPAPI-protected journal with both keys, atomically swaps the database and protected key file, and removes the journal only after success.
- `database.connect_database()` attempts pending rotation recovery before opening an encrypted database on Windows. Normal `_db()` transactions share a re-entrant maintenance lock.
- `/rotatekey` requires database encryption to be enabled, distinct backup/recovery passphrases, a new recovery-file location and explicit confirmation.
- A real SQLCipher key-rotation integration test is included in Windows CI. It has not run locally because SQLCipher is unavailable. Do not run `/encryptdb` or `/rotatekey` before Windows CI passes.
- Android PC-to-phone download HMAC canonicalization was corrected and centralized; Python and Kotlin now share a fixed HMAC test vector.
- Clean packaging excludes local runtime config, DBs, credentials, certificates, logs, browser state, caches and models. The installer creates a default config only if one is absent.
- Latest local result: 265 Python tests passed, 0 failed, 7 skipped; compileall passed; pure Kotlin signer compiled and passed its test vector.
- GitHub Actions, Android Gradle, Windows security/hardware tests, dependency audit/SBOM and release package smoke have not run. Development only.


## 0.77.0-dev — gated Phase 1 package pipeline

- Added `config.example.json` and first-run config copy that never overwrites an existing `config.json`.
- Added `VICE_INSTALL_ONLY=1` installer mode for clean Windows CI validation without starting the UI or downloading an Ollama model.
- Added `package_release.py`, which excludes user config, DBs, backups, keys, certificates, logs, browser state, caches, local models and build outputs; it creates a SHA-256 manifest and checksum.
- Added a Windows dependency audit/SBOM job that exports the locked dependency graph for the Windows platform.
- Added final Windows package job gated on Linux/Windows regression, SQLCipher/DPAPI/ACL, both dependency audits/SBOMs and Android Gradle build/unit tests. It then smoke-tests the extracted package and uploads the source + APK bundle.
- The local development source package was verified before this final job was added. The final gated CI package has not been generated.
- Latest local validation remains 265 Python tests passed, 0 failed, 7 skipped; compileall and pure Kotlin signer checks passed.


## 0.78.0-dev — authenticated key-rotation backup and release evidence
- Key rotation now rejects any encrypted file that is not an authenticated VICE backup ZIP with the expected database/config/metadata entries, valid CRCs, bounded file sizes and safe paths.
- Added a negative unit test for authenticated non-VICE payloads.
- Windows SQLCipher/DPAPI/ACL CI matrix now includes Python 3.14.
- Final package embeds the universal `uv.lock`, Linux and Windows resolved requirements, pip-audit reports and CycloneDX SBOMs; the package job is gated on both audits.
- Local suite: 272 total tests, 263 passed, 9 environment-dependent skips, 0 failures. Compileall passed. Full CI remains unrun.


## 0.78.1-dev — CI validation and Phase 1 package

The latest GitHub Actions validation run (#46145862223) completed successfully. Linux Python 3.11–3.14 and Windows Python 3.11–3.14 jobs each ran 274 tests with zero failures. Windows jobs exercised the real SQLCipher driver, DPAPI and ACL behavior, including encrypted backup/restore and key rotation on disposable databases.

The Android Gradle debug build and JVM unit tests passed. Linux and Windows pip-audit/SBOM jobs passed; pip-audit reported zero known vulnerabilities across 61 Linux and 64 Windows dependency records. The clean Windows install-only smoke and evidence-bearing source + APK package job passed.

The SQLCipher encrypted-backup path now supports the actual pinned sqlcipher3 driver without writing a plaintext snapshot file: it copies schema/data into a standard SQLite in-memory database and serializes that memory image. Sensitive paired-device and replay-nonce rows are excluded while required table definitions are retained.

The Phase 1 CI test package is ready for a supervised Stage 7 session. **Stage 7 has not been performed**: no installation on the user's Windows PC, no physical Android pairing, no hardware acceptance, and no independent security review. Database encryption remains OFF by default; do not run `/encryptdb` on a personal live database before the supervised disposable-copy test.


## 0.80.0-dev — Phase 1 Applications workspace

The dedicated Applications workspace is implemented on PR #13. The `/apps` command now opens a filterable, scrollable in-app workspace instead of printing the discovery list into the chat transcript. Application launches continue through the existing proposal and PolicyBroker approval path; discovery itself is read-only.

Two UI contract tests cover the dedicated workspace and preservation of the approval path. Both GitHub Actions runs for PR #13 passed all 13 jobs, including Linux and Windows Python validation, Android debug build, dependency/SBOM audits and Windows clean-install/package smoke. Target-Windows visual/runtime acceptance remains pending; this task is not marked fully accepted until that test is performed.


## Integrated Phase 1–8 execution status — 2026-12-02

The current user-defined 10-phase roadmap is now tracked in `docs/VICE_PHASE1_8_MASTER_EXECUTION.md`. The coordinated implementation target is Phases 1–8, plus three separate requirements: Electron desktop conversion, background operation, and Windows installation/packaging. The original architecture/wiring intent in `docs/VICE_MASTER.md` and operation-level history in `docs/VICE_TASKS.md` remain required inputs; the new execution map does not replace them.

A dedicated branch, `feature/phase1-8-integrated-completion`, was created from PR #14 head. PR #14's final CI run (46763522616) completed successfully: all 13 jobs passed, including Linux/Windows Python matrix, SQLCipher/DPAPI/ACL, Android debug build, dependency audits/SBOM and Windows clean-install/package. PR #14 remains an unmerged draft; no changes were made to `main`.

Important integration finding: PR #9 (risk-based permission engine) is a sibling of the PR #10–#14 ancestry and is not yet integrated. It must be reconciled with the active PolicyBroker and all desktop/browser/voice/task actions. PRs #7–#14 remain open/unmerged at this checkpoint. Passing CI on a branch does not mean the branch is merged or hardware-accepted.

Phases 1–8 are not declared complete. Current outstanding scope and acceptance gates are itemized in `docs/VICE_PHASE1_8_MASTER_EXECUTION.md`; detailed operation history remains in `docs/VICE_TASKS.md` and phase-specific documents.


## Integrated Phase 1/5 implementation checkpoint — 2026-12-02

### Phase 5 — risk-based action permissions
- Reconciled PR #9's sibling-branch requirements into `feature/phase1-8-integrated-completion`; PR #9 remains open/unmerged and no PR was merged.
- Added fail-closed permission classification: only a small set of low-impact operations can avoid a second confirmation, and only when the operation and target are grounded in the user's own current request.
- Model output, web/document content and inferred targets cannot grant authorization. File mutations, desktop typing/shortcuts, browser clicks/typing/submissions and unknown actions remain confirmation-gated.
- Every proposal still passes through PolicyBroker approval consumption, fingerprint/expiry checks, audit and Emergency Stop.
- Added discovered application display-name support while keeping launch resolution restricted to the local application inventory; no model-supplied shell command is executed.

### Phase 1 — battery history and privacy
- Added an additive `battery_samples` table in the existing local database (therefore covered by SQLCipher when database encryption is enabled).
- `/battery` records a sample with a five-minute same-power-state throttle; history is bounded to seven days and 500 rows.
- Reports charge/discharge percent per hour after sufficient same-state history and can estimate remaining time from local history if Windows reports no reliable estimate.
- Invalid sensor values and missing database history are reported as unavailable; first/insufficient history is reported as calculating, not fabricated.
- Added data-inventory visibility and confirmed deletion via `/delete-data device-history`.
- Added backup schema compatibility: new backups may include `battery_samples`; older backups without it remain restorable.

### CI evidence
- [Run #660](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46769960244): **13/13 jobs passed**, including 418-test Linux/Windows Python validation, real Windows SQLCipher/DPAPI/ACL tests, Android debug build, dependency audits/SBOM, Windows clean install and package generation.
- `main` remains untouched. No user-device installation or physical Windows/Android acceptance has been performed.


## Phase 8 recurring-reminder management checkpoint — 2026-12-02

- Added pause, resume and edit operations for recurring local reminders, plus paused status in the reminder list.
- Added additive `paused_at` migration for existing databases; older database files are upgraded without rebuilding the reminder table.
- Paused reminders are not claimed as due. Resuming an overdue reminder schedules the next occurrence at resume time plus the repeat interval, preventing a burst of missed notifications.
- Editing requires a confirmation preview; cancellation clears paused state and remains available for paused reminders.
- Added migration, pause/resume, overdue recovery, edit validation and cancel-state regression tests.
- [Run #665](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46771453911) passed 13/13 jobs, including 425-test Linux/Windows validation, Android debug build, dependency/SBOM and Windows clean-install/package smoke.
- Still pending: run-now, persistent multi-step workflow definitions, execution-time approvals and background scheduler operation while VICE is closed.


## BUG-011 — chat creation, deletion and sidebar synchronisation — 2026-12-02

### Confirmed defects
- Empty chats previously shared the same visible `New chat` title.
- The desktop deletion handler ignored the boolean result returned by `database.delete_conversation()`.
- The sidebar refresh did not explicitly clear an obsolete Listbox selection before applying the current chat selection.
- Existing tests covered only one database-level deletion and did not exercise multiple empty chats or repeated deletion.

### Implemented on `feature/phase1-8-integrated-completion`
- `vice/database.py` now supplies a distinct display-only label `New chat #ID` for empty default-title conversations. Persisted titles remain unchanged, so the existing first-user-message auto-title behavior is preserved. No schema change.
- `main.py` now handles deletion exceptions and false results, refreshes stale rows without claiming success, clears prior selection, scrolls the active row into view, and selects the newest remaining chat after deleting the active chat. Deleting an inactive chat preserves the current chat. Deleting the last chat creates a fresh empty conversation.
- `tests/test_conversations.py` now covers four empty chats, unique display labels, automatic title generation, repeated deletion, message cascade and database reinitialization.
- `tests/test_ui_layout_contracts.py` now checks delete-result handling and sidebar selection synchronization.

### Validation status
- Source changes and regression tests are committed on the integrated development branch.
- GitHub Actions validation: **passed** — [run #683](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46846320192), 13/13 jobs successful on commit `fc33aeceb99761715e3959f07cec19571ac13853`.
- Actual Windows GUI reproduction/acceptance: **pending** — the target laptop has not yet been exercised.
- Status: **implementation and CI passed; target-device acceptance pending**. Do not mark BUG-011 fully accepted until the user confirms multiple-chat creation/deletion, immediate sidebar selection and persistence after restart on the target Windows laptop.


## Phase 1 UI regression audit — 2026-12-02

### BUG-012 — clipped long messages during batched history rendering
- Confirmed: `JarvisTranscript.add_message()` skipped Text-widget height measurement while a batch was active, and `end_batch()` previously recalculated only the outer canvas scroll region. Batched history could therefore leave long wrapped messages clipped inside default-height Text widgets.
- Fixed in `vice/jarvis_ui.py`: after Tk lays out wrapped text at the final width, `end_batch()` measures every message Text widget, expands it to its full display-line count, then recalculates the scroll region. The non-batched path uses the same helper.
- Added `tests/test_transcript_layout.py` for long and zero-line sizing plus the batch flush contract.
- Validation on the new code head: **pending GitHub Actions**. Target-Windows visual acceptance remains pending.

### BUG-013 — false chat selection while VICE is busy
- Confirmed: a Tk Listbox changes its visual selection before the selection callback runs; the callback returned immediately while `self.busy`, leaving a different chat highlighted even though the active conversation and transcript had not changed.
- Fixed in `main.py`: the Chats list refreshes its selection from the actual active conversation when a selection event occurs during a response. The recent-chat list now explicitly restores its active row as well.
- Added source-contract regression tests for both busy-state paths in `tests/test_ui_layout_contracts.py`.
- Validation on the new code head: **pending GitHub Actions**. Target-Windows interaction acceptance remains pending.
