# VICE_TASKS

Legend: [x] source implemented; [ ] pending verification or implementation.

> Historical milestone sections preserve their original checklists. For the current authoritative pending release gates, use the latest dated section at the end of this file and `docs/PHASE1_TEST_READINESS.md`.

## Milestone 0 — Foundation
- [x] Create modular Python project.
- [x] Add local Ollama client.
- [x] Add SQLite persistence.
- [x] Add safe explicit command interface.
- [x] Add action allowlist and confirmation.
- [x] Add emergency stop.
- [x] Add initial tests.
- [ ] Run on target Windows PC.
- [ ] Verify local model and hardware performance.

## Milestone 1 — Security hardening
- [x] Expiring, single-use approval records (in-process TTL).
- [x] Bind approval to canonical operation, target and parameters (target-device binding remains pending).
- [ ] Persistent audit review UI.
- [ ] Test tampering, duplicate requests and failure paths.
- [x] Add initial structured action proposal and strict allowlist validation.

## Milestone 2 — Windows agent
- [x] Initial app discovery from Start Menu shortcuts and common executables; basic process early-exit check (full window verification pending).
- [x] Read-only filename search hardening and approved text/PDF/DOCX document reading (10 MB source limit).
- [x] Explicitly approved copy/move with destination conflict protection and basic verification; rename remains pending.
- [x] Approved URL opening in default browser only.
- [x] Approved bounded read-only public page text extraction; interactive isolated browser workflows added in Milestone 10.

## Milestone 3 — Android
- [x] Compose Android pairing UI and secure connection test.
- [x] Android companion supports paired connection, app discovery, approval UI, emergency stop and phone-to-PC file upload.
- [ ] Broader device-local actions and permissions.
- [ ] Offline local capability.
- [ ] Android tests and release build (Gradle/SDK not available in this environment).

## Milestone 4 — Secure connection
- [x] Pairing UX and device identity (one-use pairing code; Android device ID).
- [x] TLS with certificate SHA-256 pin validation on Android.
- [x] Versioned HTTPS API for status, pairing and authenticated ping only.
- [x] HMAC request authentication, timestamp window and per-device nonce replay cache.
- [x] Local PC-side paired-device revocation CLI.
- [x] Per-action approval occurs on initiating Android device before allowlisted app launch.
- [x] Phone-to-PC upload protocol with 25 MB limit, SHA-256 verification and no-overwrite destination.

## Milestone 5 — Memory and voice
- [x] User-approved local memory CRUD.
- [x] Memory delete-one and delete-all confirmation controls.
- [x] Optional Windows push-to-talk speech-to-text source (Vosk; target-device verification pending).
- [x] Optional Windows local text-to-speech source (pyttsx3; target-device verification pending).
- [x] Opt-in wake-word source and visible listening state (device validation pending).
- [ ] Verify microphone permissions, language accuracy and TTS on target PC.

## Milestone 6 — Advanced workflows
- [x] Constrained planner with per-action approvals.
- [x] One-time reminders; [ ] recurring reminders.
- [x] Browser workflow foundation added in Milestone 11; final testing pending.
- [ ] Recovery proposals and verification.
- [ ] Full security acceptance suite.

- [x] Add conservative sequential planner for allowlisted app launches; every step is separately approved.
- [x] Local-model summarization for approved text files (bounded excerpt; no cloud service).

## Milestone 7 — Authenticated companion capabilities (0.8.0)
- [x] Authenticated allowlisted app discovery from the PC.
- [x] Per-action proposal and explicit approval on the initiating Android device.
- [x] Single-use, 60-second, device-bound action proposals.
- [x] Companion emergency stop and resume endpoints.
- [x] Phone-to-PC upload with user confirmation, 25 MB cap, SHA-256 verification, sanitized names and no-overwrite placement.
- [x] PC-to-phone read-only file transfer from dedicated ViceShare folder, with authenticated list/download and hash verification.
- [ ] Android Gradle build and physical-device testing.
- [ ] Independent security review and Windows firewall/LAN validation.

## Milestone 8 — Requested six-area expansion (0.8.0)
- [x] PC-to-phone transfer from a dedicated, manually populated share folder; no arbitrary path access.
- [x] Android notification listener permission flow, local-only capped notification history, view and clear controls.
- [x] Opt-in Vosk wake-word listener for “Vice”; OFF by default; explicit stop and microphone release on app close.
- [x] Explicit local memory CRUD commands and delete-all confirmation.
- [x] Local timezone-aware reminders, one-time delivery, list/cancel and desktop polling.
- [x] Structured constrained app-launch plans with per-step approvals.
- [x] Automated tests for new Python features and PC-to-phone HTTPS transfer.
- [ ] Android Gradle build, emulator test and physical-device validation.
- [ ] Windows target-machine wake-word/microphone, notification and LAN transfer validation.
- [ ] End-to-end test on the user's Windows PC and Android phone.
- [ ] Independent security review before any public network exposure.


## Milestone 9 — Natural-language task orchestration (0.9.0)
- [x] Add local Ollama JSON-mode intent parsing.
- [x] Distinguish chat, unsupported requests and executable task plans.
- [x] Support up to five steps: app launch, filename search, file read/summary, copy/move, folder creation, rename, Recycle Bin, allowlisted keyboard actions, open URL and read public webpage.
- [x] Strictly validate operation names, fields, targets, destinations, URLs and plan size.
- [x] Display the proposed plan before execution.
- [x] Require separate approval for every action; stop the remaining plan after rejection/failure.
- [x] Keep summarization as the final step because it is asynchronous.
- [x] Reuse existing policy broker for path boundaries, public URL validation, no-overwrite and action fingerprints.
- [ ] Add final-phase tests for malformed model output, prompt injection, ambiguous requests, multi-step approval/rejection, emergency stop and all operation types.
- [ ] Verify JSON mode compatibility with the user's installed Ollama version and configured model.
- [ ] Final end-to-end run on the target Windows PC.

## Milestone 10 — Isolated browser workflow foundation (0.10.0)
- [x] Add optional Playwright/Chromium adapter using a dedicated VICE context; do not attach to personal browser profiles.
- [x] Add bounded page inspection and temporary semantic element inventory.
- [x] Add separately approved navigation, safe click, safe text-entry and browser history actions.
- [x] Block credential/sensitive fields, submit buttons, form submissions, non-read-only HTTP methods, downloads, popups and file uploads.
- [x] Add exact-host domain allowlist and public-address validation for browser requests.
- [x] Add explicit opt-in persistent VICE-only browser profile, opt-out and clear controls.
- [x] Connect browser cancellation to desktop Emergency Stop; serialize Playwright work on a dedicated worker.
- [x] Add optional Playwright/Chromium installation script and usage documentation.
- [ ] Run browser tests, security tests, and Windows target-PC validation in the final test phase.
- [ ] Independently review browser network policy, DNS rebinding exposure and page-script behavior before sensitive use.


## Milestone 11 — Natural-language browser workflows (0.11.0)
- [x] Add a local-model browser planner that proposes exactly one next action using the current inspected page.
- [x] Route natural-language browser/search requests into a bounded browser workflow.
- [x] Reinspect after each approved action and require separate approval for every action.
- [x] Add cross-domain temporary allowlist approval and an eight-action workflow limit.
- [x] Add narrowly-scoped GET search submission for Google, Bing and DuckDuckGo only.
- [ ] Validate browser planner prompts, page prompt-injection resistance, network restrictions and real-site behavior in final tests.

## Milestone 12 — Task verification, history and recovery (0.12.0)
- [x] Add additive SQLite workflow/task-step history tables.
- [x] Record task descriptions, proposed/completed/rejected/failed steps and final status.
- [x] Add `/tasks`, `/task ID` and `/recover ID`.
- [x] Make recovery review-only; never automatically replay old actions.
- [x] Strengthen copy/move verification with SHA-256 comparison.
- [ ] Test interrupted workflows, stale running records, DB migration safety and recovery guidance in final tests.

## Milestone 13 — Expanded Windows agent (0.13.0)
- [x] Add approved folder creation within configured roots.
- [x] Add same-folder no-overwrite file rename.
- [x] Add move-to-Recycle-Bin operation; no permanent deletion.
- [x] Add optional focused-window text typing and allowlisted keyboard shortcuts.
- [x] Bind keyboard approvals to the active-window title and recheck before execution.
- [x] Add optional bounded XLSX extraction and dedicated installers for desktop/document extras.
- [ ] Validate Windows focus handling, Recycle Bin behavior, no-overwrite races, keyboard safety and XLSX fixtures on target PC.

## Milestone 14 — Android companion expansion (0.14.0)
- [x] Add local phone model/OS/battery/network status.
- [x] Add launchable-app discovery and explicit local app-launch buttons.
- [x] Add local copy-phone-status-to-clipboard action.
- [x] Keep phone status and installed-app inventory local to the phone.
- [ ] Build with Gradle, validate Android 11+ package visibility, battery/network status and app launching on emulator/physical phone.

## Milestone 15 — Voice interaction improvements (0.15.0)
- [x] Add queued local TTS with configurable voice rate, volume and optional voice ID.
- [x] Add Stop speech and stop current TTS before push-to-talk capture.
- [x] Add wake-word one-shot trigger, error callback and idle-only rearming.
- [x] Add configurable push-to-talk capture duration.
- [ ] Validate pyttsx3 external event-loop compatibility, audio device failures, wake-word false triggers, speech interruption and rearming on target Windows PC.

## Final integration/release blockers
- [ ] Run full Python regression suite and all newly added tests.
- [ ] Run static/import/compile checks and resolve all issues.
- [ ] Install optional Playwright, desktop, XLSX and voice dependencies and verify their installers.
- [ ] Run browser workflow security tests and public-site compatibility checks.
- [ ] Run Windows app/file/browser/keyboard/microphone tests on the target PC.
- [ ] Build Android debug/release APK and test pairing, transfers, notifications, app discovery/launch and local status on emulator/physical phone.
- [ ] Perform independent security review before sensitive or public-network use.
- [ ] Only then declare VICE 1.0.0 complete.


## Milestones 0.16.0–0.19.0 implemented (testing deferred)
- [x] 0.16 cancellable desktop keyboard worker and Emergency Stop cancellation during focus wait
- [x] 0.17 local diagnostics command
- [x] 0.18 consistent local backup creation, listing and inspection
- [x] 0.19 validated additive export/import for memories and pending reminders
- [ ] Final comprehensive automated test pass
- [ ] Windows installation/runtime verification
- [ ] Android Gradle build and physical-device verification
- [ ] Full end-to-end integration and security review
- [ ] Release readiness decision for VICE 1.0.0


## Phase 1–6 expansion snapshot (0.49.0-dev)
- [x] Read-only system, resource, battery, storage, process and adapter reporting foundations
- [x] Approved optional volume and brightness control foundations
- [x] Read-only window listing and approved window minimize/maximize/restore/activate
- [x] Explicit-confirmation screenshot capture and local OCR foundation
- [x] Bounded file inventory and exact duplicate scan
- [x] Authenticated Android read-only PC system/storage telemetry
- [x] Lexical recall for explicitly saved memories
- [x] Recurring local reminders with skip-missed-occurrences behavior
- [x] Local calendar event and unsent email draft exports
- [x] Rotating local exception logs without chat content/credentials
- [ ] Wi-Fi/Bluetooth state changes with approval and platform validation
- [ ] Full desktop visual understanding and OCR/image context integration
- [ ] Android voice-first assistant workflows and user-controlled notification forwarding
- [ ] Automatic model routing, semantic memory, proactive suggestions
- [ ] External email/calendar provider integration with explicit OAuth and user approvals
- [ ] Background scheduler/service, startup opt-in, crash recovery orchestration
- [ ] Full backup restore workflow and independent security review
- [ ] Final comprehensive Python, Windows, Android and integration test phase


## Security and privacy work remaining before stable release
- [ ] Encrypt SQLite data and backup archives at rest with recoverable user-managed key handling.
- [ ] Apply and verify restrictive Windows ACLs for TLS private key, database, logs, backups and exports.
- [ ] Make replay protection restart-safe and strengthen rate limits against distributed abuse.
- [ ] Add certificate/device-token rotation and lost-device recovery.
- [ ] Eliminate browser DNS-rebinding / TOCTOU risk by pinning validated destinations at connection time.
- [ ] Add user-facing data inventory, retention and complete deletion controls.
- [ ] Add dependency hash lock, SBOM, vulnerability scanning and signed release artifacts.
- [ ] Complete Windows/Android integration, fuzzing, malicious-file and independent security tests.


## Phase 1–6 follow-up work (0.54.0-dev)
- [ ] Add Android local/offline TTS with explicit voice selection and safe interruption.
- [ ] Implement Windows Wi-Fi/Bluetooth controls using supported Windows APIs and approval flows; do not shell out to arbitrary commands.
- [ ] Add durable semantic embeddings only after local storage/encryption and deletion lifecycle are designed. Current optional feature is local LLM reranking, not vector search.
- [ ] Add real provider OAuth integrations only with explicit user consent and secure token storage; current email/calendar features only export local drafts/events.
- [ ] Add a background scheduler with user-visible controls and safe Windows notification delivery; current reminders require the desktop app to be running.
- [ ] Add automated certificate rotation UX, persistent replay protection, stronger firewall integration and device recovery.


## 0.55.0-dev verification
- [x] Default companion binding changed to localhost; LAN requires explicit launcher/CLI opt-in.
- [x] Regression test for default binding and explicit LAN opt-in.
- [x] Fixed natural-language system-process question routing.
- [x] Removed live DNS dependency from browser policy unit test.
- [x] Full Python unittest suite passed (84 tests).
- [x] Python compileall passed.
- [ ] Android Gradle build and device validation (Gradle unavailable in this environment).
- [ ] Windows launcher prompt, Firewall profile and ACL verification on Windows.
- [ ] Encrypt SQLite data and backup archives; add safe migration/key recovery.
- [ ] Browser DNS-rebinding/TOCTOU mitigation.
- [ ] Independent security assessment and final end-to-end release gate.


## Development milestone 0.56.0-dev — durable companion replay guard
- [x] Add persistent nonce table using an additive schema change.
- [x] Enforce atomic per-device nonce uniqueness for authenticated companion requests.
- [x] Prune expired nonce records using the existing 180-second replay window.
- [x] Preserve the in-memory replay guard as a second layer.
- [x] Test replay rejection after simulated service restart, device scoping, malformed values and stale timestamps.
- [x] Run pairing and HTTPS companion integration tests.
- [ ] Encrypt local SQLite data and backup archives (not implemented).
- [ ] Harden Windows TLS private-key ACLs and add device recovery/key-management workflow.
- [ ] Complete remaining Phase 1 and Phase 2 requirements and physical-device validation.


## Development milestone 0.57.0-dev — local data inventory and deletion
- [x] Add content-free SQLite row-count inventory.
- [x] Add strict category-scoped deletion API.
- [x] Require explicit confirmation before destructive UI action.
- [x] Clear visible transcript when persisted chat history is deleted.
- [x] Delete replay nonces when paired-device records are deleted.
- [x] Add temporary-database regression tests.
- [ ] Add encrypted-at-rest database and protected key lifecycle.
- [ ] Add encrypted backup format and safe migration/restore.
- [ ] Extend inventory/deletion to logs, browser profile, exports, Android notification data and backups.


## Development milestone 0.58.0-dev — protected key storage foundation
- [x] Add Windows current-user DPAPI protect/unprotect backend.
- [x] Generate a cryptographically random 256-bit master key.
- [x] Store only the DPAPI-protected blob outside the source/application directory.
- [x] Use exclusive file creation and fsync; never overwrite an existing key.
- [x] Fail closed on corruption, invalid key length, or unsupported platform.
- [x] Add isolated tests for creation, reload, corruption, invalid key and no plaintext fallback.
- [ ] Add user recovery/export and key rotation workflow before data encryption.
- [ ] Add SQLCipher integration and encrypted DB migration/rollback.
- [ ] Add encrypted backup format and restore workflow.
- [ ] Verify Windows ACLs and test DPAPI on supported Windows versions.


## Development milestone 0.59.0-dev — encrypted master-key recovery envelope
- [x] Add versioned recovery-file format.
- [x] Derive wrapping key with Scrypt (N=32768, r=8, p=1).
- [x] Encrypt master key with AES-256-GCM authenticated encryption.
- [x] Reject wrong passphrase, tampering, malformed fields and unsupported KDF parameters.
- [x] Refuse to overwrite an existing recovery file.
- [x] Add seven isolated recovery tests.
- [ ] Add user-facing recovery workflow and secure passphrase entry UI.
- [ ] Implement key rotation and recovery validation before database migration.
- [ ] Integrate vetted SQLCipher and migrate existing SQLite data safely.


## Development milestone 0.60.0-dev — encrypted backups
- [x] Create encrypted backup archives using Scrypt + AES-256-GCM.
- [x] Snapshot SQLite in memory and exclude paired-device credentials/replay nonces.
- [x] Add UI commands to create, list, inspect and restore encrypted backups.
- [x] Prompt for and confirm backup passphrase; never save it.
- [x] Validate archive paths, duplicate entries, metadata/config limits and DB integrity.
- [x] Create encrypted pre-restore backup and preserve rollback copy until DB initialization succeeds.
- [x] Fix backup schema allowlist for the additive request_nonces table.
- [x] Add encrypted backup regression tests.
- [ ] Encrypt the live SQLite database with a vetted SQLCipher backend and migration/rollback.
- [ ] Verify Windows DPAPI and filesystem ACLs on supported Windows versions.


## Development milestone 0.61.0-dev — Windows wireless controls
- [x] Add read-only Wi-Fi interface status.
- [x] Add saved Wi-Fi profile name listing without password disclosure.
- [x] Add confirmed connect to an exact existing saved profile.
- [x] Add confirmed Wi-Fi disconnect.
- [x] Add read-only Bluetooth PnP device inventory.
- [x] Add confirmed enable/disable for exact enumerated Bluetooth device.
- [x] Avoid shell=True; validate profile names/device identifiers and bound command output/timeouts.
- [x] Add nine mocked Windows wireless-control tests.
- [ ] Validate Wi-Fi controls on supported Windows 10/11 devices and permission/error paths.
- [ ] Validate Bluetooth controls on hardware with and without Bluetooth radios and with/without admin elevation.
- [ ] Complete Phase 1 database encryption and other security work.


## Development milestone 0.62.0-dev — multi-monitor-aware window layouts
- [x] Enumerate Windows monitor work areas using native Win32 APIs.
- [x] Add monitor inventory command.
- [x] Add left/right, four-quadrant and center window layout presets.
- [x] Require exact unique window title and explicit UI confirmation.
- [x] Add eight mocked tests for geometry, duplicate titles, monitor bounds and window action sequence.
- [ ] Validate mixed-DPI/mixed-resolution monitors and real application windows on Windows 10/11.
- [ ] Implement user-approved screenshot vision model integration.
- [ ] Implement advanced file previews and safe batch operations.


## Development milestone 0.63.0-dev — local vision model integration
- [x] Add bounded local image preprocessing.
- [x] Add Ollama image input API using the loopback-only client.
- [x] Add explicit-confirmation `/vision` UI command.
- [x] Require an explicitly configured vision-capable local model; no cloud fallback.
- [x] Add seven tests for validation, preprocessing, size bounds and payload.
- [ ] Validate with an installed local vision model on the target Windows PC.
- [ ] Add screenshot-to-vision workflow and visual grounding confidence checks.
- [ ] Complete advanced file previews and safe batch operations.


## Development milestone 0.64.0-dev — file previews and batch copy
- [x] Add approved local document preview with metadata.
- [x] Add bounded non-recursive batch copy preview/manifest.
- [x] Enforce 25-file, 50 MB/file and 250 MB total limits.
- [x] Enforce configured roots and existing no-overwrite policy for each item.
- [x] Reuse PolicyBroker proposals and SHA-256-verifying copy executor.
- [x] Reject pending proposals on cancellation/failure.
- [x] Add tests for bounds, symlink rejection, conflicts and partial-failure reporting.
- [ ] Add batch move with separate stronger confirmation.
- [ ] Add archive create/extract workflows with path traversal protection.
- [ ] Add image/PDF previews in UI and conflict resolution.


## Development milestone 0.65.0-dev — safe ZIP archive workflows
- [x] Add bounded ZIP creation with manifest preview and confirmation.
- [x] Add ZIP inspection with CRC validation.
- [x] Add safe ZIP extraction to a new folder using a staging directory.
- [x] Restrict archive source/files/destination to configured search roots.
- [x] Reject traversal, absolute/drive paths, symlinks, duplicates, oversize and high-ratio entries.
- [x] Add 12 archive security and workflow tests.
- [ ] Add safe download workflow with URL validation, size cap, redirects revalidation and no-overwrite.
- [ ] Add Windows notification/application monitoring.
- [ ] Validate archive workflows on Windows.


## Development milestone 0.66.0-dev — DNS-pinned web transport and safe downloads
- [x] Resolve and validate every DNS answer before connecting.
- [x] Pin TCP connections to the validated numeric IP while preserving HTTP Host and TLS SNI.
- [x] Re-resolve/revalidate every redirect and block HTTPS downgrade.
- [x] Disable environment proxy use in the direct transport.
- [x] Add bounded user-approved downloads restricted to configured roots.
- [x] Add exclusive no-overwrite creation and SHA-256 reporting.
- [x] Add 14 transport/download tests.
- [ ] Perform independent DNS-rebinding/SSRF review and Windows network testing.
- [ ] Complete live SQLite encryption/key lifecycle and remaining security requirements.
- [ ] Implement Windows notification/app monitoring and finish Phase 2 integration tests.


## Development milestone 0.67.0-dev — Windows notifications and app monitoring
- [x] Add explicit opt-in/opt-out Windows toast setting (default OFF).
- [x] Add optional Winotify dependency installer.
- [x] Add reminder toast integration gated by opt-in.
- [x] Add process-name watchlist persisted under LOCALAPPDATA.
- [x] Add background process start/exit monitoring, OFF until explicitly started.
- [x] Limit monitoring to explicitly watched process names; do not collect command lines, paths or window titles.
- [x] Add 17 tests for monitoring, toast wrapper and notification setting persistence.
- [ ] Test on Windows 10/11 with toast settings and lock-screen privacy.
- [ ] Test process monitor start/stop, process access-denied and app restarts on Windows.
- [ ] Finish Phase 1 SQLCipher integration and full Phase 2 platform acceptance tests.


## Development milestone 0.68.0-dev — SQLCipher backend foundation
- [x] Pin optional SQLCipher 4 driver dependency and add installer.
- [x] Add key-first encrypted connection helper and cipher-version check.
- [x] Add guarded migration utility requiring a VICE encrypted backup.
- [x] Add integrity, WAL checkpoint, staging export and row-count validation.
- [x] Add seven mocked backend/migration tests.
- [ ] Install and validate the real SQLCipher wheel on supported Windows Python versions.
- [ ] Integrate SQLCipher into `vice/database.py`, diagnostics and backup/restore.
- [ ] Add user-confirmed migration UI, recovery/rotation and rollback acceptance tests.


## Development milestone 0.69.0-dev — Windows private-key ACL hardening
- [x] Add Windows ACL helper using icacls without shell invocation.
- [x] Remove inherited ACLs and grant current user/SYSTEM full control.
- [x] Harden DPAPI master-key directory and key file.
- [x] Harden companion TLS key directory and private key.
- [x] Fail closed on ACL errors and partial TLS key pairs.
- [x] Add six ACL tests and three TLS tests.
- [ ] Validate on Windows 10/11 and confirm current user can still load DPAPI/TLS keys after ACL hardening.
- [ ] Validate recovery after user-profile migration and certificate rotation.
- [ ] Integrate SQLCipher backend into all live database/backup paths.


## Development milestone 0.70.0-dev — SQLCipher-aware live database routing
- [x] Add explicit database encryption config flag, default OFF.
- [x] Route managed database connections through SQLCipher when enabled.
- [x] Fail closed on missing key/driver; never create a replacement key for an encrypted DB.
- [x] Detect encrypted-looking DB files when config says plaintext.
- [x] Add `/dbsecurity`, `/encryptdb`, `/exportkey`, `/importkey`.
- [x] Require encrypted backup and separately protected recovery key before migration.
- [x] Adapt encrypted backup creation/restore for SQLCipher mode; exclude pairing credentials and replay nonces.
- [x] Disable legacy plaintext ZIP backup/restore in encrypted mode.
- [x] Update diagnostics to use configured database connection.
- [x] Add tests for routing, key recovery installation, settings and encrypted backup branch.
- [ ] Install and test the actual sqlcipher3 0.6.5 wheel on Windows CPython 3.10–3.13.
- [ ] Verify real SQLCipher `sqlcipher_export`, `serialize(name=...)`, encrypted backup/restore and migration on a temporary Windows DB.
- [ ] Test full `/encryptdb` and recovery UI before enabling on any real user database.
- [ ] Complete key rotation and independent security review.


## Development milestone 0.71.0-dev — managed storage inventory and privacy deletion
- [x] Inventory known VICE config, DB, key, TLS, browser, watchlist, backup and log locations.
- [x] Report metadata only; never read private file contents.
- [x] Bound directory scan and refuse to follow symlinks.
- [x] Add confirmed deletion for backups, runtime logs, browser profile/settings and watchlist.
- [x] Keep DB row deletion separate and protect key/TLS identity from generic deletion.
- [x] Add eight storage inventory/deletion tests.
- [ ] Inventory user-selected exports/downloads and add optional user-managed cleanup.
- [ ] Add Android-local data inventory/deletion controls.
- [ ] Add dedicated pairing reset and key recovery/rotation workflows.


## Development milestone 0.72.0-dev — dependency pin refresh and supply-chain workflows
- [x] Refresh core exact dependency pins using current PyPI releases.
- [x] Add exact-pinned Windows system dependency file and installer.
- [x] Keep SQLCipher/Winotify optional and separately installed.
- [x] Add pyproject.toml and uv lock-generation script.
- [x] Add pip-audit 2.10.1 audit and CycloneDX SBOM script.
- [x] Add exact-pin/workflow tests.
- [ ] Generate and review full transitive uv.lock on a network-enabled build host.
- [ ] Run pip-audit against the resolved dependencies and remediate findings.
- [ ] Generate and retain SBOM for the actual Windows release environment.


## Development milestone 0.73.0-dev — image previews and approved batch move
- [x] Add local image metadata/dimension preview and optional local vision description.
- [x] Restrict image preview/vision to configured search roots and reject symlinks.
- [x] Add bounded batch move planning and manifest preview.
- [x] Require explicit confirmation and per-file PolicyBroker approval.
- [x] Refuse overwrites and report partial completion without unsafe automatic rollback.
- [x] Add three batch-move tests and two image-path security tests.
- [x] Phase 2 Windows feature code checklist complete.
- [ ] Execute full Windows 10/11 acceptance matrix on the target PC.
- [ ] Validate Wi-Fi/Bluetooth adapters, multiple monitors, brightness/volume, window layouts, OCR/vision model, notifications, process monitoring, file operations and archives on Windows.


## 0.74.0-dev — audit review UI
- [x] Add a bounded database query for newest audit events (1–200 rows).
- [x] Add `/audit [1-200]` desktop review command.
- [x] Bound displayed detail length and normalize line breaks.
- [x] Add tests for newest-first ordering, empty history and invalid limits.
- [x] Add explicit-consent Ollama model setup helper and tests; no silent model downloads.
- [x] Validate Python 3.10–3.14 before using/creating the install virtual environment.
- [x] Add HTTPS companion tests for expired approvals and explicit rejection; verify no action executes.
- [ ] Add tamper-evident audit chaining only after a migration and encrypted-storage design is reviewed.

## Phase 1 test-ready release blockers (current)
- [ ] Validate SQLCipher 4 driver and all live migration/backup/restore APIs on supported Windows Python versions using a disposable database.
- [x] Implement staged SQLCipher master-key rotation with a DPAPI-protected recovery journal and startup recovery; [ ] validate the actual PRAGMA rekey path on Windows with the real driver.
- [ ] Generate a full transitive `uv.lock` on a network-enabled build host.
- [ ] Run `pip-audit`, review and remediate findings, and generate a CycloneDX SBOM for the exact install set.
- [ ] Validate DPAPI and restrictive ACL behavior on Windows 10/11.
- [ ] Run the Phase 1 Windows acceptance matrix (system reports, wireless controls, displays, windows, OCR/vision, file operations and recovery).
- [ ] Run Android Gradle build and companion smoke tests; Phase 1 package includes the companion, so build validation is required before a combined test package.
- [ ] Complete independent security review and threat-model review.
- [ ] Produce a clean test-ready installer/package and verify install/uninstall/upgrade on a disposable Windows profile before user-device installation.


## 0.75.0-dev — repeatable validation pipeline
- [x] Add Linux Python regression workflow across Python 3.10–3.14.
- [x] Add Windows Python workflow with real SQLCipher driver, DPAPI and ACL smoke tests.
- [x] Add SQLCipher integration tests for cipher availability, migration, wrong key and plaintext rejection.
- [x] Add Windows-only DPAPI and ACL smoke tests.
- [x] Add dependency lock/audit/SBOM workflow.
- [x] Add Android Gradle debug build and APK artifact workflow.
- [ ] Connect source to a GitHub repository and run the workflow.
- [ ] Fix any Windows, SQLCipher, dependency or Android CI failures.
- [ ] Review generated lockfile, vulnerability report and SBOM.


## 0.76.0-dev — Android protocol fix and release-preparation quality
- [x] Correct Android shared-file download HMAC canonicalization to match the Python companion.
- [x] Centralize Android HMAC signing for chat, ping and file downloads.
- [x] Add Android JVM unit tests and a cross-language fixed HMAC vector.
- [x] Add Python source-contract tests for Android signer wiring.
- [x] Add pinned automated-test dependencies and repair the Excel optional dependency installer file.
- [x] Pin desktop optional dependencies and update its installer.
- [x] Expand pyproject optional dependency metadata for release lock/SBOM coverage.
- [x] Fix unsupported `uv lock --all-extras` usage in CI and include test dependencies.
- [ ] Execute GitHub Actions on the repository and resolve all failures.
- [ ] Generate/review the full transitive lockfile, vulnerability report and SBOM.
- [ ] Complete real SQLCipher migration/backup/restore validation and key-lifecycle review.
- [ ] Complete Windows DPAPI/ACL and Windows feature acceptance.
- [ ] Build Android APK and pass JVM unit tests on Gradle CI.
- [ ] Complete release hygiene, install/upgrade/uninstall tests and independent security review.


## 0.76.0-dev — crash-recoverable key rotation and release packaging
- [x] Add staged SQLCipher key rotation; the live database is not rekeyed in place.
- [x] Authenticate a pre-rotation encrypted backup before any database replacement.
- [x] Export a new separately passphrase-protected recovery file for the new key.
- [x] Add DPAPI-protected journal containing both protected keys before atomic database replacement.
- [x] Recover interrupted rotations at Windows database startup by testing which key opens the database.
- [x] Serialize normal VICE database transactions while rotation runs.
- [x] Add six unit tests for successful rotation and crash-recovery decision paths.
- [x] Add three real-driver SQLCipher rotation/recovery integration tests to Windows CI.
- [x] Add `/rotatekey` command with separate backup/recovery passphrases and explicit confirmation.
- [x] Fix Android download HMAC newline canonicalization and add cross-language protocol tests.
- [x] Add clean sample config, install-only smoke mode and verified release packager.
- [ ] Run the actual SQLCipher rekey/recovery integration test on Windows.
- [ ] Run the full GitHub workflow, resolve failures and review generated dependency/SBOM reports.
- [ ] Build Android APK and execute Android JVM tests on Gradle CI.
- [ ] Complete Windows installer package smoke test and release artifact generation.


## 0.77.0-dev — gated release package and clean installer
- [x] Add `config.example.json`; do not include per-install `config.json` in release archives.
- [x] Make installer create a default config only when no user config exists.
- [x] Add `VICE_INSTALL_ONLY=1` mode for automated install validation without launching the GUI or pulling an Ollama model.
- [x] Add package generator with runtime-data/secret exclusions, embedded SHA-256 manifest and external checksum.
- [x] Validate the source archive locally; no APK was included because Gradle has not run.
- [x] Add Linux and Windows dependency audit/SBOM jobs.
- [x] Add gated Windows clean-install smoke and final package job requiring every CI validation job.
- [ ] Connect the source to GitHub and run the workflow.
- [ ] Resolve any CI build, install, audit, SQLCipher or Windows security failures.
- [ ] Obtain the CI-built Android APK and combined Phase 1 test package.
- [ ] Review generated lockfile, vulnerability reports and SBOM before declaring release preparation complete.


## 0.78.0-dev — authenticated rotation backup and evidence-bearing package
- [x] Validate the encrypted pre-rotation backup's AES-GCM authentication.
- [x] Validate VICE backup ZIP entries, metadata, CRC, file sizes, SQLite header and path safety before rotating a key.
- [x] Reject authenticated arbitrary payloads that are not structurally valid VICE backups.
- [x] Add negative regression test for invalid authenticated backup.
- [x] Add universal lockfile, Linux/Windows resolved dependency sets, pip-audit reports and CycloneDX SBOMs to final package evidence.
- [x] Extend real SQLCipher Windows CI matrix through Python 3.14.
- [ ] Execute all CI jobs and fix any real SQLCipher, Windows API, dependency or Gradle failures.
- [ ] Review the generated dependency reports and remediate any vulnerabilities before the package job can pass.
- [ ] Generate the final evidence-bearing Windows + Android test package.


## 0.78.1-dev — Phase 1 CI gate

- [x] Python 3.11–3.14 regression matrix on Linux.
- [x] Python 3.11–3.14 Windows matrix, including real SQLCipher/DPAPI/ACL tests.
- [x] Real SQLCipher migration, encrypted backup/restore, wrong-key rejection and key-rotation/recovery tests on disposable databases.
- [x] Pairing credential and request-nonce removal from encrypted backup data.
- [x] Android Gradle debug APK build and JVM unit tests.
- [x] Linux and Windows dependency lock, pip-audit and CycloneDX SBOM.
- [x] Windows clean install-only smoke and first-run configuration.
- [x] Source + APK Phase 1 package, manifest and SHA-256 verification.
- [ ] Stage 7: supervised installation and integration testing on the user's Windows PC.
- [ ] Stage 7: emulator/physical Android pairing and transfer tests.
- [ ] Windows hardware acceptance (microphone, wake word, Bluetooth, monitors, display controls).
- [ ] Independent security review before production/sensitive use.

Latest CI run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46145862223


## 0.79.0-dev — Phase 2 conversational intelligence and Phase 3 voice-first expansion

### Phase 2 — Conversational intelligence
- [x] Retain natural conversation guidance and streamed responses.
- [x] Add three response modes: Quick always uses the fast model, Auto routes by request complexity, and Think always prefers the reasoning model.
- [x] Keep short everyday requests on the configured fast model in Auto mode.
- [x] Route complex requests to an installed reasoning model and enable extended thinking in Auto mode.
- [x] Make explicit Think mode select the reasoning model even for short requests.
- [x] Fall back safely when optional fast/reasoning models are not installed; never download a model automatically.
- [x] Add routing tests for quick requests, ambiguous casual wording, complex tasks, explicit Think and model fallback.
- [ ] Validate model routing, first-token latency and answer quality with the user's actual local Ollama models.
- [x] Add a bounded, chronology-preserving recent conversation context window to avoid sending oversized histories.
- [ ] Add model-generated long-context summaries and user-editable semantic memory lifecycle after storage/deletion review.

### Phase 3 — Voice-first experience
- [x] Add modular voice catalogue and voice selection manager.
- [x] Prefer Piper TTS when the selected local model is installed; retain Windows TTS fallback.
- [x] Add US English, UK English, Hindi, Malayalam, Marathi and Telugu Piper voice profiles.
- [x] Switch response language with an explicitly selected Indian-language voice; return to Auto for English/system voices.
- [x] Add discovery, preview, selection and persistent voice preferences in Settings.
- [x] Add speaking-speed adjustment and persistence.
- [x] Add Natural, Friendly, Professional and Calm delivery presets with saved preferences.
- [x] Add spoken commands for voice selection, supported gender/accent presets, delivery style, speed and default reset.
- [x] Add explicit optional Piper voice-pack installation; no silent model downloads.
- [x] Add unit tests for voice catalogue, model-file completeness, install validation, command parsing and preference persistence.
- [ ] Verify Piper installation/model download and audio playback on target Windows/Python 3.14 laptop.
- [ ] Verify Windows TTS fallback, interruption, device loss/recovery, wake-word and microphone behavior.
- [ ] Add a genuine Indian-English voice profile when a suitable installed system voice or licensed Piper model is available.
- [ ] Implement pitch controls if a selected engine exposes a reliable pitch API.
- [ ] Implement Faster-Whisper streaming STT and Android voice/TTS separately.

See docs/VOICE_SETTINGS.md, docs/PHASE2_3_STATUS.md and docs/PHASE2_3_ACCEPTANCE.md; run scripts/verify_phase2_3.ps1 for local automated verification.


## 0.80.0-dev — Phase 1 Applications workspace

- [x] Replace transcript-only `/apps` discovery output with a dedicated Applications workspace.
- [x] Add filterable, vertically scrollable discovered-application cards and refresh/navigation controls.
- [x] Keep every application launch on the existing proposal and PolicyBroker approval path; discovery never launches an app.
- [x] Add UI contract coverage for workspace navigation, scrolling and approval preservation.
- [x] GitHub Actions validation for PR #13: both push and pull-request runs passed all 13 jobs, including Linux/Windows Python matrix, Windows clean-install/package, Android debug build and dependency/SBOM audits.
- [ ] Perform target-Windows visual/runtime acceptance for Applications discovery, filtering, resizing and approved app launch.

PR: https://github.com/moinoddinshaikh13-alt/VICE-AI/pull/13
CI: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46761867997 and https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46761905405


## 0.81.0-dev — Integrated Phase 1–8 completion workstream

- [x] Create a dedicated integrated completion branch from PR #14 head: `feature/phase1-8-integrated-completion`.
- [x] Establish `docs/VICE_PHASE1_8_MASTER_EXECUTION.md` with the exact current 10-phase roadmap order, full Phase 1–8 execution scope, the three separate requirements (Electron, background operation, Windows installation/packaging), integration ledger and completion gates.
- [x] Confirm PR #14's final GitHub Actions run completed successfully, including all 13 jobs: Python Linux/Windows matrix, SQLCipher/DPAPI/ACL, Android debug build, Linux/Windows dependency audits and SBOM, Windows clean-install and package gate.
- [x] Record that PR #9's risk-based permission engine is a sibling branch and is not included in the PR #12–#14 ancestry; deliberate integration is required.
- [ ] Reconcile every original-plan requirement and every historical task/bug into the current 10-phase roadmap; do not drop or silently narrow requirements.
- [ ] Integrate and regression-test all open PR work (#7–#14), including PR #9 permission controls, without overwriting working features.
- [ ] Complete implementation and integrated validation for Phases 1–8 and all three separate requirements.
- [ ] Complete supervised Windows/Android device acceptance and independent security review before release claims.

Execution branch: `feature/phase1-8-integrated-completion` (based on PR #14 head `ecabdc785ca246c1fdf53f1d9587d40a77f93ff1`).
PR #14 CI: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46763522616
Master execution map: [VICE_PHASE1_8_MASTER_EXECUTION.md](VICE_PHASE1_8_MASTER_EXECUTION.md)


## 0.82.0-dev — Integrated permission policy and battery history

- [x] Reconcile PR #9 risk-based permission requirements into the integrated branch without blind cherry-picking.
- [x] Default unknown actions to confirmation; require direct user-request provenance before skipping a second dialog for low-impact read-only operations.
- [x] Preserve PolicyBroker one-use approval, fingerprint, expiry, audit and Emergency Stop enforcement for all proposals.
- [x] Keep file mutations, desktop input, browser interactions, external submissions and unknown actions confirmation-gated.
- [x] Allow short installed-application display names, resolved only against discovered app inventory; reject paths/commands and never execute model-supplied shell text.
- [x] Add permission-policy, task-planner and UI contract regression tests.
- [x] Add additive local `battery_samples` storage with five-minute sampling throttle, seven-day/500-row retention, charge/discharge rate and bounded remaining-time fallback.
- [x] Expose battery-history inventory and confirmed `/delete-data device-history` deletion.
- [x] Keep new battery history compatible with plaintext/encrypted backup validation and legacy backups.
- [x] Fix Android Gradle retry handling under Bash `errexit`.
- [x] Give each GitHub Actions run a unique concurrency group so active and pending runs are not automatically superseded.
- [x] Latest integrated validation [run #660](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46769960244): 13/13 jobs passed; 418 tests, Windows security matrix, Android debug build, dependency/SBOM and Windows clean-install/package gates.
- [ ] Validate battery-rate accuracy on the target HP Victus under real charging/discharging cycles.
- [ ] Continue the remaining Phase 1–8 work and three separate requirements; this milestone does not declare any phase complete.


## 0.83.0-dev — Recurring reminder lifecycle controls

- [x] Add additive `paused_at` migration for existing recurring reminder databases.
- [x] Add pause/resume operations and ensure paused reminders are excluded from due claims.
- [x] Resume overdue reminders without burst-replaying missed occurrences.
- [x] Add confirmed editing of reminder text, interval and next due time.
- [x] Keep cancellation available for paused reminders and clear paused state on cancellation.
- [x] Show paused/active/cancelled status in recurring reminder list.
- [x] Add database migration, scheduling, edit validation and lifecycle regression tests.
- [x] Validate latest integrated branch in [run #665](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46771453911): 13/13 jobs passed, including 425-test Linux/Windows validation, Android, dependency/SBOM and Windows clean-install/package gates.
- [ ] Add run-now controls, persistent multi-step workflow definitions and background execution; Phase 8 remains incomplete.


## 0.84.0-dev — BUG-011 chat lifecycle and sidebar synchronisation

- [x] Give empty default-title chats distinct stable display labels ("New chat #ID") without changing persisted titles or the existing automatic title-on-first-message behavior.
- [x] Check the boolean result of deleting the selected conversation; handle database exceptions and stale selections without claiming success.
- [x] After deletion, preserve the active chat when deleting an inactive chat; when deleting the active chat, select the newest remaining conversation or create a fresh one if none remain.
- [x] Clear old Listbox selection before selecting the current conversation; scroll the selected row into view.
- [x] Add database regression tests for four empty chats, unique display labels, automatic title generation, repeated deletions, message cascade and database reinitialization.
- [x] Add UI source-contract regression checks for deletion-result handling and sidebar resynchronization.
- [x] Run the complete GitHub Actions matrix: [run #683](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46846320192), 13/13 jobs passed on `fc33aeceb99761715e3959f07cec19571ac13853`.
- [ ] Perform target-Windows GUI acceptance: create four empty chats, delete active/inactive chats in sequence, test stale selection, restart VICE, and verify deleted rows do not return.
- [ ] Do not mark BUG-011 fully accepted until target-Windows GUI acceptance passes.

Implementation commits: `dd0d766` (database display titles), `22a025d` (desktop deletion and selection), `aa2ba67` (conversation regression tests), `59b4995` (UI contract tests).


## 0.85.0-dev — Phase 1 transcript and busy-selection regressions

- [x] Expand batched transcript message widgets to their full wrapped content height before updating the scroll region.
- [x] Reuse the same text-height helper for ordinary non-batched message insertion.
- [x] Restore active chat selection when a Chats Listbox selection event occurs while VICE is busy.
- [x] Restore active recent-chat selection during a busy response.
- [x] Add regression coverage for transcript sizing and both busy-selection paths.
- [ ] Run the complete GitHub Actions matrix on the final code/documentation head.
- [ ] Verify long multi-page transcripts, scroll position, chat switching while streaming and sidebar selection on the target Windows laptop.

## 0.85.1-dev — User-reported voice, application and UI bug batch (2026-12-06)

- [x] Replace fixed seven-second push-to-talk capture with adaptive RMS VAD, 300 ms pre-roll, silence hangover, start timeout and bounded maximum capture.
- [x] Make wake-word status report ACTIVE only after the Vosk microphone stream opens.
- [x] Add typo-tolerant command-verb and application-name matching, including partial multiword transcripts and leading wake-word prefixes.
- [x] Add explicit Windows Settings, Recycle Bin and common system-location launch targets through the local allowlisted application inventory.
- [x] Expand application discovery to Start Menu shortcuts, Windows registered packaged apps and uninstall-registry entries with valid executable paths; cache and pre-warm the inventory.
- [x] Route mouse-wheel scrolling to Applications, the settings drawer and nested chat transcript content.
- [x] Distinguish ShellExecute acceptance from verified application-window appearance in launch reporting.
- [x] Add regression tests for VAD, command normalization, packaged-app parsing, registry icon parsing, voice settings routing and scroll contracts.
- [x] Validate current code commit 617421aeff682d84276d47173c56f947fe9ebefe: push run [#769](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47651172646) and PR run [#768](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47651166900), both 13/13 jobs passed.
- [ ] Verify wake-word accuracy, VAD quality, app launches/inventory and scrolling on the HP Victus.
- [ ] Identify the File Management Settings UI reported by the user; no dedicated page with that name exists in the current source.
- [ ] Improve/verify window-level postconditions for ShellExecute launches.

Canonical defect ledger: [USER_REPORTED_BUG_REGISTER_2026-12-06.md](USER_REPORTED_BUG_REGISTER_2026-12-06.md).

## Phase 1 follow-up — reliability, application safety and verified CI (2026-12-10)

- [x] Correct Faster-Whisper acceptance-benchmark adapter/signature and use the configured recording sample rate.
- [x] Strengthen Qwen model readiness so a partial model cache is not treated as installed; verify required pinned processor/tokenizer/chat-template/weight assets.
- [x] Exclude non-EXE registry icon targets and common command hosts/install helpers from app inventory.
- [x] Exclude obvious installer, uninstaller, repair, setup and updater labels across Start Menu, packaged-app, Steam and registry sources and explicit app matching.
- [x] Prevent FC 26 fuzzy matching from selecting an uninstaller/repair/setup entry.
- [x] Route absolute-path Explorer launchers through ShellExecute and report unverified window state rather than false process failure.
- [x] Use explicit tarfile data extraction filter on Python 3.12+ while preserving the validated Python 3.11-compatible path.
- [x] Remove duplicate push/PR full-matrix triggers; use one source-branch concurrency group and keep manual workflow dispatch.
- [x] Upgrade checkout/setup-python, artifact, Java, Android SDK and Gradle actions to Node 24-compatible major versions; enforce read-only CI token permissions and skip PRs whose aggregate changed-file set is documentation-only (docs-only commits in a mixed code PR may still retrigger the matrix).
- [x] Validate source HEAD `b018feca` with PR run [#1359](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/48547371827): 13/13 jobs passed; 687 tests passed in each Linux/Windows regression suite and the clean Windows package test; Android build, audits/SBOMs and four artifacts passed.
- [ ] Target-HP Victus acceptance: real microphone endpoint switching, wake-word accuracy, VAD boundaries, ASR English/Hindi/Hinglish WER/CER and latency, Ollama VRAM coexistence, TTS interruption and long-duration listening.
- [ ] Target-Windows GUI acceptance: chat deletion/selection, responsive layout, all scroll surfaces, real app discovery/launch, Explorer folder opening and observable window postconditions.
- [ ] Identify the exact File Management Settings page/control; do not invent a new page before the user identifies it.
- [ ] Physical Android pairing, transfer, notifications and reconnection acceptance.
- [ ] Independent security review and release hardening.

**Canonical roadmap:** continue using the user's original ten phases and the three separate requirements (Electron conversion, background operation, Windows installation/packaging) in [VICE_MASTER_ROADMAP.md](VICE_MASTER_ROADMAP.md). The Phase 1–8 integration document is a historical implementation workstream map, not the canonical phase order.

**Branch safety:** PR #15 remains open/draft/unmerged. Main is unchanged. The feature branch is two commits behind main; do not merge or rebase without explicit review.


## Phase 2 follow-up — durable summaries and instruction-boundary hardening (2026-12-10)

- [x] Add a digest-bound `conversation_summaries` table with bounded summary text, coverage count, update timestamp and explicit user-edit flag.
- [x] Add database load/save/delete APIs and an additive migration for existing summary tables.
- [x] Hydrate summaries after restart and persist generated/incremental summaries; reject stale transcript-prefix digests.
- [x] Add `/summary edit <text>`; filter common credential patterns and preserve user edits rather than overwriting them automatically.
- [x] Ensure `/summary clear`, chat deletion and privacy chat-data deletion remove summary records; include summary counts in the data inventory.
- [x] Update backup validation to allow the optional summary table while preserving compatibility with older backup archives.
- [x] Add regression coverage for persistence, restart reuse, prefix invalidation, user-edit retention, schema migration, privacy deletion and backup compatibility.
- [x] Harden conversation, task-planner and browser-planner instruction boundaries for quoted/pasted/webpage content; test malicious embedded instructions.
- [x] Validate source HEAD `668287f7` with PR run [#1386](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/48553408710): 13/13 jobs passed; 702 tests in each Linux/Windows regression suite and the clean Windows package test; Android build, dependency audits/SBOMs and four artifacts passed.
- [ ] Target-HP Victus acceptance: summary accuracy, long-history follow-up recall, persistence after restart and manual-edit behavior using the installed Ollama models.
- [ ] Broader end-to-end prompt-injection acceptance across documents and live browser pages.
- [ ] Target-Windows GUI acceptance, physical Android pairing and independent security/release review remain open.

**Privacy note:** summary text is filtered for common credential patterns, but this is heuristic filtering, not complete data-loss prevention. Summary storage uses the same local database and encryption setting as chat history; database encryption remains OFF by default.

**Branch safety:** PR #15 remains open/draft/unmerged. Main remains untouched. Do not merge or rebase without explicit branch-history review.


## Latest verified checkpoint — 15 December 2026

- Active branch: `vice-v1-latest-ui-upload`
- Validated source commit: `a17d45c00d4b62c137d1276d5f4c19747a4f93dc`
- Main remains unchanged at `37ee16a5504980701c19fa7d67ed0abb293739c6`; branch comparison: 1,879 commits ahead and 2 behind.
- CI: VICE v10 UI validation run [#251](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49418505163) — successful.
- Validation evidence: Python 3.12 compile, supplied workspace import smoke, 340 targeted contracts, 1,088 full repository tests, tested source ZIP packaging and upload all passed.
- Artifact: [VICE-AI-v10-UI ZIP](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49418505163/artifacts/16822316322), 949,955 bytes, SHA-256 `07ae354c76d6e54d55cd4c92c1494ac3fd6d4162f52fc262eb26672332540956`, expires 28 December 2026.

### Implemented in this checkpoint

- Browser Skills now expose approval-gated navigation history (Back, Forward, Reload), opt-in persistent browser sessions and a separate approval-gated clear-profile action. The UI explains that persistence stores cookies/site data locally and that clearing permanently deletes the isolated profile.
- Browser worker operations use an explicit allowlist; stale proposals are pruned; closed-session state retains the persistence preference; history and profile operations are covered by service/UI tests.
- Document analysis now splits large extracted sources into bounded segments, reduces segment summaries hierarchically, preserves/verifies source anchors, streams through the existing Ollama response path and responds to Emergency Stop cancellation.
- Document extraction limits (PDF page count, workbook sheet/row/column/cell bounds and maximum text length) now produce explicit source-coverage warnings. The UI and generated analysis/exports identify when only part of a source was extracted.
- Document worker shutdown cancels active inference; Emergency Stop invalidates approvals and clears loaded source text and analysis state. Visible pending browser/document approvals are cleared immediately.
- The shared permission-confirmation helper used by compatibility launchers was restored, and CI path filters now include the shared permission policy and its tests.

### Remaining acceptance boundaries

- CI does not prove live Playwright navigation, login/session persistence, real site behavior, actual media-player playback, local Ollama performance, or PDF rendering quality on the target Windows laptop.
- Browser SSRF/DNS-pinning acceptance, global stop/cancellation unification, UI-thread performance work (G21–G24), complete UI/backend feature parity, GFG real scheduled execution and sleep/wake acceptance remain open.
- Connector implementation remains deferred by the user's instruction; Android APK work remains out of scope.
- Do not merge, rebase, force-push or modify `main` without explicit approval.


## Latest verified desktop build — 15 December 2026

- Branch: `vice-v1-latest-ui-upload`
- Validated commit: `40909bf717d464a497b3aab7d02a7dbf1b032f78`
- CI: [VICE v10 UI validation #277](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49421605047) — passed.
- Evidence: Python 3.12 compile/import checks, 341 targeted tests, 1,092 full repository tests, source package build and upload.
- Artifact: [VICE-AI-v10-UI ZIP](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49421605047/artifacts/16824732371), 959,003 bytes, SHA-256 `a00316909dfaf1489eed6711b83e09f46348287f89a7d23ece7e7954396c4487`, expires 28 December 2026.
- Main remains unchanged at `37ee16a5504980701c19fa7d67ed0abb293739c6`; branch comparison is 1,912 ahead and 2 behind.

### Latest implementation

- Browser workspace: approval-gated Back/Forward/Reload; opt-in persistent isolated profile; separate approval for permanently clearing stored cookies/site data; session persistence remains visible after browser close.
- Document workspace: bounded multi-segment analysis, hierarchical reduction, cancellation, extraction-coverage warnings and Emergency Stop clearing of loaded source data.
- Voice/media: explicit voice preference requests share Chat/Voice routing; TTS settings reload; allowlisted Windows media keys pass through PolicyBroker.
- UI responsiveness: system vitals, app inventory, model discovery/switching and diagnostics run in background workers; Qt signals carry results to UI slots; stale job signals are ignored; workers are joined before window destruction.
- Remaining limits: app inventory and diagnostics workers do not yet provide stage-level progress/cooperative cancellation/cache-age telemetry; G21–G24 remain partial. Real Windows GUI, media playback, local Ollama/TTS, live browser sessions and GFG scheduled-class acceptance remain unverified.
- Connectors and Android APK remain deferred/out of scope. Do not merge or modify `main` without explicit approval.



## Latest verified branch checkpoint — 15 December 2026

- Branch `vice-v1-latest-ui-upload`, validated HEAD `fc8da950f0d92e3ae80dd6701ff6f12101d5ff19`; main remains unchanged.
- CI [#280](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49422644636): 341 targeted tests, 1,092 full regression tests, Windows Python 3.12 compile/import and package upload passed.
- Artifact [VICE-AI-v10-UI](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49422644636/artifacts/16824733709): 963,067 bytes; SHA-256 `f5ca333fb50a01a0817ba0e997a546837550a369fe2e769dbbaf5d03bffb632a`.
- Background UI work: vitals, app inventory, model discovery/switching and diagnostics now execute off the GUI thread. Keep G21–G24 partial until progress, cancellation, telemetry and target-Windows checks are complete.
- Remaining high-priority release gates: shared global cancellation boundary, complete worker-thread audit, GFG target-device attendance/wake acceptance, browser SSRF/DNS review, prompt-injection/data-retention audit, full UI/backend parity and release archive reconciliation.
- Explicitly deferred: Connectors and Android APK work.

