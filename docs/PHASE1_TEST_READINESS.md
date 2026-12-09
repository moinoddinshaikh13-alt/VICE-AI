# VICE Phase 1 — test-ready release gate

Current integrated development branch: feature/phase1-8-integrated-completion (0.85.0-dev workstream), tracked by PR #15. PR #15 remains open, draft and unmerged; main has not been modified.

## Current PR #15 validation boundary — 2026-12-10

The last verified full matrix was PR run #1151, which passed 13/13 jobs on earlier commit a1ffd445. That result predates the current Core Audio, wake-word, ASR router, model installer, shared-environment and dependency-audit changes. The current PR HEAD must receive a fresh full matrix before it can be called green. Earlier run results remain historical evidence only.

The current source includes:
- Windows Core Audio default capture resolution (eConsole first, eCommunications fallback), exact IMMDevice-to-WASAPI endpoint-ID mapping through PortAudio where available, guarded unique-name fallback, and fail-closed ambiguous-device handling.
- Shared microphone resolution and endpoint-change recovery for both wake-word capture and push-to-talk.
- Sherpa-ONNX keyword spotting as the primary wake-word detector; Vosk is wake-word compatibility only and is not a full-sentence ASR fallback.
- Silero VAD through Sherpa-ONNX for neural speech boundaries, with adaptive RMS fallback and a pinned persistent LocalAppData model cache.
- `scripts/voice_acceptance.py` for same-recording ASR latency/RTF and optional WER/CER comparison on the target PC.
- Qwen3-ASR 0.6B-HF in a persistent isolated Python 3.12 Transformers worker; NVIDIA Parakeet TDT 0.6B v3 int8 ONNX through sherpa-onnx; Faster-Whisper as the multilingual fallback.
- Language-aware ASR routing. Windows Auto uses Qwen then Faster-Whisper; Parakeet remains explicitly selectable for supervised testing until its NeMo-TDT decoder passes target-device acceptance.
- Optional setup_asr_models.bat with pinned Qwen revision, Parakeet SHA-256 validation, safe extraction and persistent LocalAppData model caches.
- Local DICTATE mode that copies the exact transcript to the clipboard; global hotkey dictation and automatic text insertion are not implemented.

The large ASR models are not committed to the repository. They must be installed on the target PC with setup_asr_models.bat. Model quality, end-to-end latency, GPU/RAM use and coexistence with Ollama have not yet been accepted on the HP Victus.

## CI gate — current HEAD pending

- The previous full matrix run #1151 passed 13/13 jobs on a1ffd445.
- Subsequent commits added the Core Audio endpoint resolver, Qwen/Parakeet providers and installers, new regression tests, isolated dependency audits and documentation. The previous green run does not validate these changes.
- A fresh run must pass Linux/Windows Python matrices, Windows SQLCipher/DPAPI/ACL, Android debug build/tests, dependency audits/SBOMs and Windows clean-install/package smoke.
- The current branch is two commits behind main. The main-side commits add then remove the same temporary test file; the final trees appear to have no net source-file difference, but branch history still requires reconciliation before merge review.
- No merge to main has been performed or authorized.


## Implemented in source

- Windows read-only system intelligence, process/network/storage/battery reports.
- Approved volume and brightness controls; window management and multi-monitor tiling.
- Wi-Fi saved-profile controls and Bluetooth device enable/disable with confirmation.
- Screenshot/OCR foundations, local vision model integration and image previews.
- File inventory, duplicate detection, bounded batch copy/move, safe ZIP workflows and DNS-pinned downloads.
- Secure local companion service: TLS 1.2+, certificate pinning in Android, one-time pairing, HMAC authentication, persistent nonce replay protection, device revocation and per-device action approvals.
- Encrypted backup/recovery tooling and SQLCipher-aware database routing, OFF by default.
- User-facing security status, privacy inventory/deletion, data counts and bounded action-audit review.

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
