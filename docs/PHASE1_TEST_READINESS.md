# VICE Phase 1 — test-ready release gate

## Authoritative current checkpoint — 20 December 2026

- Repository: `moinoddinshaikh13-alt/VICE-AI`
- Active branch: `feature/vice-complete-refinement`
- Application source/test correction commit: `fbcd9d7f569b2ac831100807618aa82263194e67`
- Latest comprehensive package/source HEAD: `ec08e2c7ab3529656999a116649fd2c780ec4823`
- Desktop package version: `0.85.0.dev0`; source ref: `refs/heads/feature/vice-complete-refinement`; build ID: `github-50624929114.1`.
- Fast validation [Run #130](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50624929132): **1,675 passed, 16 skipped; compileall passed**.
- Comprehensive validation [Run #2159](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50624929114): **13/13 jobs passed**. Linux and Windows Python 3.11–3.14, Windows SQLCipher/DPAPI/ACL and core compatibility, Android build/unit tests, dependency audits/SBOM, and Windows clean-install/package smoke all passed.

### Current test artifacts

- **Windows Phase 1 source/security package:** GitHub artifact ID `17366450186`. Outer artifact SHA-256: `3b1c8d95069af140d6b03f427f5b309a45045c734f63fc592334c76b859bafe5`. Inner `VICE_AI-Phase1-Test.zip` SHA-256: `a47a197b61d0ffe183a13344ba34f3501066afbda617efb1a9e5d786519cd951`. Manifest file_count: `495`. This is a source/test package, not a final installer or release candidate.
- **Android companion debug APK:** GitHub artifact ID `17365124583`; package ID `com.viceai.app`; version `0.79.0-dev (69)`; APK SHA-256: `b879e5ef908256d43ad7f9facb218f332c34138abd0a4abe52194ab569e96c90`. It is a debug-signed test APK, not a production release.

### Latest voice and ASR corrections

- Sherpa wake-word result is inspected after each decode and its stream is reset immediately; a regression test proves transient results are not lost. Production now uses chunk-16 INT8 encoder/joiner and FP32 decoder; upstream English sample audio passed with both chunk-16 FP32 and INT8 variants.
- The eSpeak-generated custom `Hey VICE` acoustic test was skipped because the same synthetic voice failed the known-keyword `LIGHT UP` control. Do not treat this as proof of user-voice detection. HP Victus microphone acceptance remains required.
- Both `VICE` and `HEY VICE` are still in the keyword list; standalone VICE removal was deferred by the user.
- Qwen3-ASR worker transport forces UTF-8 and escaped JSON-lines, reports model-load/inference timing and CPU/GPU choice, bounds startup/inference waits, and stops/cools down failed workers before Faster-Whisper fallback.

### Remaining acceptance boundary

CI does not prove real wake-word recognition with the user's voice, target-device microphone recovery, long-session responsiveness, physical Android pairing/biometrics, independent security certification or live-database migration. Category 10 remains ACTIVE until HP Victus/Poco acceptance and independent security review have evidence. Active Windows database encryption remains OFF; do not migrate the live database. `main` remains untouched.

## Historical implementation notes (archived; do not use their older branch names, SHAs or run numbers as current status)

## Implemented in source

- Windows read-only system intelligence, process/network/storage/battery reports.
- Approved volume and brightness controls; window management and multi-monitor tiling.
- Wi-Fi saved-profile controls and Bluetooth device enable/disable with confirmation.
- Screenshot/OCR foundations, local vision model integration and image previews.
- File inventory, duplicate detection, bounded batch copy/move, safe ZIP workflows and DNS-pinned downloads.
- Secure local companion service: TLS 1.2+, certificate pinning in Android, one-time pairing, HMAC authentication, persistent nonce replay protection, device revocation and per-device action approvals.
- Encrypted backup/recovery tooling and SQLCipher-aware database routing, OFF by default.
- User-facing security status, privacy inventory/deletion, data counts and bounded action-audit review.

## Additional Phase 1 fixes validated on current HEAD

- [x] Exclude non-EXE registry display-icon targets and common system command hosts from application inventory.
- [x] Exclude obvious uninstaller, installer, repair, setup and updater labels from Start Menu, packaged-app, Steam and registry discovery, and from explicit app-name matching.
- [x] Prevent FC 26 matching from choosing an uninstaller/repair entry when the real game is absent or present.
- [x] Launch absolute-path Explorer targets through ShellExecute; do not treat Explorer's short-lived/reused process as a failed launch.
- [x] Use Python 3.12+ tarfile data extraction filter with a Python 3.11-compatible fallback.
- [x] Upgrade checkout/setup-python, artifact, Java, Android SDK and Gradle actions to Node 24-compatible major versions; enforce read-only CI token permissions and remove duplicate push/PR matrices.
- [ ] Validate actual Start Menu shortcut targets and window-level postconditions on the HP Victus; ShellExecute remains unverified when no observable window handle is available.

## Remaining before broader/stable release

1. **Stage 7 — target Windows PC:** supervised installation, fresh-profile test, hardware/GUI acceptance, real local database backup/recovery on a disposable copy, and upgrade/uninstall checks.
2. **Android:** emulator and physical-phone pairing, transfer, approval, notifications and network integration tests.
3. **Windows hardware:** microphone/wake-word accuracy, Bluetooth/wireless adapters, monitor layouts, display controls and notifications on the target PC.
4. **Independent security review:** threat-model review and source-code/security assessment before sensitive or public-network use.

## Security boundaries

- Database encryption remains OFF by default. The CI tests validate the SQLCipher driver and migration/backup/restore code on disposable runner databases; they do not authorize running `/encryptdb` on a personal live database.
- The package is a development/test release, not a stable or production release.
- No Stage 7 installation or physical-device testing has been performed. That stage remains gated on explicit user approval.

## Package contents

The Phase 1 package contains the clean source archive, Android debug APK, dependency lock/resolved requirements, pip-audit reports, CycloneDX SBOMs, release manifest and SHA-256 checksum. See `docs/TEST_RESULTS_0.78.1.md` and `docs/SECURITY_AUDIT_0.78.1.md`.


## Applications workspace increment — PR #13

- Dedicated Applications workspace, filter/search, vertical scrolling, refresh and Voice Core navigation are implemented.
- App launch remains an explicit proposed action through the existing PolicyBroker approval path.
- UI contract tests cover workspace structure and approval preservation.
- Both PR validation runs passed all 13 jobs: [push run](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46761867997) and [pull-request run](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46761905405).
- Target Windows visual/runtime acceptance is still required for resize behavior, live discovery/filtering and approved app launch.


## Integrated Phase 1 battery-history and CI checkpoint — 2026-12-02

- [x] Additive battery history table, bounded retention, five-minute sample throttle, charge/discharge rate and historical remaining-time fallback.
- [x] Truthful calculating/unavailable states and invalid sensor rejection.
- [x] Battery history included in data inventory, category-scoped deletion and backup schema allowlist; legacy backups remain supported.
- [x] Integrated CI [run #660](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46769960244): 13/13 jobs passed, including 418-test Linux/Windows Python matrix, Windows SQLCipher/DPAPI/ACL, Android debug build, dependency audits/SBOM and Windows clean-install/package smoke.
- [ ] Verify battery-rate accuracy over real charge/discharge cycles on the target Windows laptop; this requires physical-device acceptance.


## BUG-011 — chat creation/deletion regression gate — 2026-12-02

- [x] Distinguish empty chats in the visible list using stable conversation IDs without changing the stored title or database schema.
- [x] Verify deletion success/failure and exceptions; refresh stale rows without reporting false success.
- [x] Resynchronize the active conversation and Listbox selection after deleting active or inactive chats.
- [x] Add automated coverage for multiple empty chats, repeated deletion, cascade behavior and database reinitialization.
- [x] Run all Linux/Windows Python matrix, Windows SQLCipher/DPAPI/ACL, Android, dependency/SBOM and clean-install/package jobs: [run #683](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46846320192), 13/13 jobs passed on commit `fc33aeceb99761715e3959f07cec19571ac13853`.
- [ ] Perform the manual Windows GUI acceptance sequence on the HP Victus. CI cannot validate Tkinter visual state or the user's persistent local database.


## Phase 1 UI regression additions — 2026-12-02

- [x] BUG-012 source fix and regression tests added for clipped long messages in batched history rendering.
- [x] BUG-013 source fix and regression tests added for stale Chats/recent-chat selection while VICE is busy.
- [x] Full GitHub Actions matrix on the audited code head: [run #699](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46859113020), 13/13 jobs passed.
- [ ] Manual target-Windows GUI acceptance for long wrapped messages, transcript scrolling and chat selection attempts during active responses.


## Windows integration and voice sync — 2026-12-06

- Synced the exact-name direct application launch routing fix and its task-planner regression tests.
- Synced the response-panel idle behavior and chat Rename/Delete control placement from the latest reviewed Windows main.py.
- Synced Faster-Whisper push-to-talk, CUDA/CPU fallback, Vosk fallback and partial-result wake-word handling.
- Focused tests: 13 voice/wake-word tests and 10 task-planner tests passed in the isolated validation environment. The user reported the Windows Python 3.12 compile, voice tests and pip check passed, and VICE opened successfully.
- GitHub Actions push run [#735](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47590604141) passed 13/13 jobs, including Windows clean-install/package smoke; the source + Android APK test package and checksum were uploaded.
- [ ] Complete live Windows acceptance for Notepad launch/postcondition, chat UI controls, wake-word accuracy, microphone recovery and ambiguous “open settings” clarification.


## User-reported voice, application and UI regression batch — 2026-12-06

- [x] Replace fixed-duration push-to-talk capture with adaptive energy VAD, pre-roll, silence hangover and bounded capture timeout; add unit tests for silence start/end and utterances longer than seven seconds.
- [x] Make wake-word UI state reflect microphone-stream readiness rather than reporting ACTIVE immediately after starting a thread.
- [x] Add typo-tolerant action-verb and local application-name matching, including multiword partial transcripts and leading “Hey VICE” prefixes; ambiguous matches remain rejected.
- [x] Add explicit Windows Settings and Recycle Bin shell targets; preserve the VICE settings drawer under the explicit “open VICE settings” phrase.
- [x] Expand application inventory to Start Menu shortcuts, registered packaged apps and uninstall-registry entries with valid executable icons; cache and pre-warm the inventory.
- [x] Route mouse-wheel input to Applications, the scrollable settings drawer and nested chat transcript widgets.
- [x] Update ShellExecute reporting so Windows-accepted but unverified window launches are not described as confirmed.
- [x] Push run #769 and PR run #768 passed 13/13 jobs each, including the disposable Windows installer smoke and source/APK package generation.
- [ ] Target-PC acceptance for actual wake-word detection, VAD quality, Settings/Recycle Bin/app launches, WhatsApp/FC26 inventory, launch latency and mouse-wheel behavior.
- [ ] Identify the File Management Settings page/control reported by the user; no dedicated page with that name exists in the current branch.
- [ ] Add window-level postcondition evidence for ShellExecute targets where technically available.
