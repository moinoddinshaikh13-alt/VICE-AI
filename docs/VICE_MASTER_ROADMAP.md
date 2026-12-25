# Latest execution status — 15 December 2026

**Validated branch:** `vice-v1-latest-ui-upload`  
**Validated commit:** `40909bf717d464a497b3aab7d02a7dbf1b032f78`  
**CI:** [Run #277](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49421605047) passed (341 targeted tests, 1,092 full repository tests, compile/import and package checks).  
**Artifact:** [VICE-AI-v10-UI ZIP](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49421605047/artifacts/16824732371).

Completed in this checkpoint: browser history and privacy controls; bounded/cancellable document analysis with extraction warnings; shared voice preference routing and approved Windows media controls; background workers for vitals, apps, model discovery/switching and diagnostics.

G21–G24 remain partial because progress/cancel/cache-age telemetry is incomplete. Next priorities: unify global cancellation, finish feature parity and thread audit, test browser SSRF/DNS defenses, and perform Windows acceptance on the target laptop. Connectors and Android remain deferred.

Historical roadmap content follows.

---

# Current execution checkpoint — 15 December 2026

**Validated branch:** `vice-v1-latest-ui-upload`  
**Validated commit:** `a17d45c00d4b62c137d1276d5f4c19747a4f93dc`  
**CI:** [Run #251](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49418505163) — successful (340 targeted tests, 1,088 full regression tests, package uploaded).  
**Artifact:** [VICE-AI-v10-UI ZIP](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49418505163/artifacts/16822316322).

Completed in this checkpoint: browser history and opt-in persistence/profile clearing through approval controls; browser worker allowlist and stale proposal cleanup; bounded multi-part document analysis with cancellation; explicit extraction-limit and export coverage warnings; Emergency Stop document-data clearing; shared permission helper restoration.

Next priority: move hardware vitals, app inventory, model discovery and diagnostics off the UI thread; complete remaining UI/backend parity; unify the stop boundary; finish Windows acceptance. Browser SSRF/DNS review remains required. Connectors are deferred by user instruction, and Android APK work is out of scope.

Historical roadmap content follows.

---

# VICE Master Roadmap — Repository Audit Checklist

**Audit date:** 2026-12-10  
**Audited branch:** `feature/phase1-8-integrated-completion`  
**Validated source HEAD:** `668287f711fc5ff5164db8f6e0ae707aa0706a60`, tracked by PR #15.  
**PR:** [#15](https://github.com/moinoddinshaikh13-alt/VICE-AI/pull/15) — open, draft, not merged  
**Latest full CI:** [run #1386](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/48553408710) passed **13/13 jobs** on `668287f7`; 702 tests passed in each full Linux/Windows Python regression suite and in the clean Windows package test. Linux/Windows Python 3.11–3.14, Windows SQLCipher/DPAPI/ACL, Android debug build, Linux/Windows dependency audits and SBOMs, and Windows clean-install/package smoke all passed. Four artifacts were generated.  
**Latest code change:** the branch includes exact foreground-window identity binding for desktop-input approvals, risk-specific approval explanations, Permissions & Safety status, workflow result evidence, source-anchored document citations, editable memory records, selected Windows window/brightness postconditions, safer Steam game discovery, persisted approval-gated workflow definitions, an opt-in Windows background queue worker and IANA/DST-aware scheduling. It also includes the Core Audio endpoint resolver and notification recovery shared by wake-word/PTT, Sherpa-ONNX VICE/HEY VICE keyword spotting with Vosk wake-word-only compatibility, Qwen3-ASR 0.6B in a persistent isolated Python 3.12 worker, Parakeet TDT 0.6B v3 int8 ONNX provider, language-aware Faster-Whisper fallback, CUDA-to-CPU recovery, persistent model installers/caches, and clipboard-only local DICTATE. The ASR acceptance benchmark, Qwen cache-readiness validation, app-inventory maintenance-label filtering, FC 26 uninstaller guard, absolute-path Explorer ShellExecute handling and version-aware tar extraction filter are now regression-tested. GitHub Actions use Node 24-compatible checkout/setup-python/artifact/Java/Android/Gradle versions, a read-only `contents: read` token, basic Gradle caching and a single PR matrix per source update. Physical Windows accuracy/latency and GUI acceptance remain pending. ShellExecute launches without an observable process/window postcondition remain explicitly unverified.  
**Main:** unchanged at `37ee16a5504980701c19fa7d67ed0abb293739c6`. The feature branch remains unmerged and must not be rebased or merged without explicit review.

This document preserves the user's canonical 10-phase roadmap. The detailed checklists below are repository implementation workstreams, not a replacement or renumbering of those phases. The separate Electron, background-operation and Windows installation/packaging requirements remain outside phase numbering. The Phase 1–8 integration document is a historical execution map only.

## Canonical 10-phase roadmap — source of truth

1. **Repairs, bug fixes, security and regression** — [~] source fixes and automated regression are substantially advanced; physical Windows GUI/audio acceptance and independent security review remain.
2. **ChatGPT-level conversational intelligence** — [x] implementation milestone complete on `feature/phase2-conversation-quality`; final-head fast/full CI passed. [TESTING PENDING] Local default/fallback model comparison, manual quality review and target-device conversation/voice acceptance remain explicitly pending.
3. **Quick / Think / Auto** — [NEXT PHASE] Continue with mode-routing, model-selection and Ollama think behavior; retain real-model latency, VRAM and quality acceptance on the HP Victus as required testing gates.
4. **Complete voice-first experience** — [~] local wake word, ASR providers, VAD, TTS and clipboard dictation are integrated; continuous streaming, partial transcripts, barge-in and lifecycle integration remain incomplete, with physical microphone testing outstanding.
5. **VICE self-control and internal interface** — [~] internal commands, chat lifecycle and settings/mode controls exist; complete workspace/panel navigation, permission dashboard and verified self-state reporting remain.
6. **Advanced computer control** — [~] application discovery/launch, browser automation, Windows controls and file operations have foundations; shortcut-target validation, comprehensive postconditions and physical Windows acceptance remain.
7. **Long-term memory and personalization** — [~] explicit local memory CRUD/search exists; semantic/vector memory, review/expiry and complete derived-data deletion/export remain.
8. **Task execution and productivity** — [~] reminders, scheduler worker, workflow persistence and review/recovery foundations exist; durable multi-step execution, idempotency and safe background scheduling remain.
9. **Knowledge and research** — [~] document extraction, bounded browser reading, OCR/local vision and summarization exist; provenance-complete citations, multi-source orchestration and durable local RAG remain.
10. **Android companion and ecosystem** — [~] companion source and CI debug build exist; physical pairing, transfer, notifications and reconnect acceptance remain.

### Three separate requirements — not numbered phases

- **Electron conversion:** [ ] not implemented; the current desktop application remains Tkinter. Keep this as a separate architectural requirement, not a phase rename.
- **Background operation:** [~] autostart and a Windows scheduler worker exist; full always-on/system-tray lifecycle, pause/stop behavior and device acceptance remain.
- **Windows installation and packaging:** [~] shared-environment installation, release packaging, checksum, clean-install smoke and voice-runtime import checks pass CI; signing/release hardening and target-PC acceptance remain.

### Implementation-workstream mapping

The repository audit sections below retain their existing detailed checklists. Their mapping to the canonical roadmap is: Workstream 1 → Phase 1; Workstream 2 → Phases 2–3; Workstream 3 → Phase 4; Workstream 4 → Phases 5–6; Workstream 5 → Phase 7; Workstream 6 → Phase 8; Workstream 7 → Phase 9; Workstream 8 → Phase 6; Workstream 9 → Phase 10; Workstream 10 → cross-phase reliability/release gates.


## Status legend

- [x] **Implemented + automated evidence:** the current branch contains the implementation and relevant automated coverage; the latest applicable CI run passed. This does not imply target-device acceptance.
- [~] **Partial / acceptance pending:** some implementation exists, but it is incomplete, has only contract-level coverage, or still requires target-device validation.
- [ ] **Not complete:** not found in the current branch, not implemented, or still needs substantive work.

**Verification boundary (validated at `668287f7`):** the integrated branch includes the Playwright DNS-pinning proxy, Windows UI/app-launch work, Qwen3-ASR/Parakeet/Faster-Whisper ASR routing, Sherpa-ONNX wake-word detection with Vosk wake-word compatibility, Core Audio default endpoint resolution, exact PortAudio/WASAPI endpoint-ID mapping, wake-word/PTT endpoint-change recovery, Silero VAD with adaptive RMS fallback, expanded app inventory and mouse-wheel routing. The latest full matrix run #1386 passed 13/13 on `668287f7`; it includes the updated application-label filtering, Explorer launch handling, version-aware tar extraction filter, and Node 24-compatible GitHub Actions. Target-PC GUI/audio acceptance, physical Android testing and independent security review remain separate gates.

**Completion rule:** distinguish implementation completion from final testing/acceptance. A phase may be marked `IMPLEMENTATION COMPLETE — TESTING PENDING` when its repository work and hosted CI are complete, but must not be described as fully tested or production-accepted until target-device, model-quality and applicable security acceptance gates pass.

---

## Implementation workstream 1 — Repairs, security and verification

### Historical UI defects BUG-001 to BUG-010

- [~] **BUG-001 — chat freezing/flicker:** batched history rendering and off-UI-thread application discovery exist, and history uses batching. No target-Windows long-history/freeze performance acceptance is recorded.
- [~] **BUG-002 — incorrect sidebar:** minimal workspace navigation, active-chat restoration while busy, and responsive sidebar behavior are implemented with source-contract tests. Actual GUI interaction acceptance remains pending.
- [~] **BUG-003 — half-screen/responsive layout:** responsive sidebar collapse and resize-aware Orb/response split are implemented with contract tests. Real narrow, half-screen and minimum-window behavior remains unverified on the HP Victus.
- [x] **BUG-004 — Vosk small-model layout validation:** installer and readiness checks validate `am/final.mdl`, `conf/model.conf`, `graph/Gr.fst` and `graph/HCLr.fst`; they no longer require the absent `graph/words.txt`. Regression tests cover the official archive layout. Target-device model installation and wake-word acceptance remain pending.
- [~] **BUG-005 — outdated/overlapping Neural Voice Orb:** a state-aware animated Orb and responsive workspace split exist. Target-laptop visual acceptance remains pending.
- [x] **BUG-006 — top-bar/system monitor:** live CPU/GPU/RAM/VRAM/network metrics and a one-second refresh loop exist; UI contract and system-monitor tests cover the refresh/provider behavior. Actual telemetry accuracy on the target laptop remains a device-acceptance item.
- [x] **BUG-007 — Applications workspace:** dedicated filterable, scrollable Applications workspace, refresh/back navigation and approval-gated launching are implemented and covered by UI contract tests. Target-Windows visual/launch acceptance remains pending.
- [x] **BUG-008 — absurd battery estimate:** bounded battery history, rate estimation, truthful calculating/unavailable states and implausible-value rejection are implemented with tests. Real charge/discharge-cycle accuracy remains pending on the laptop.
- [x] **BUG-009 — Orb/response overlap:** animated Orb/response split, response transcript scrolling and close control are implemented and covered by UI contract tests. Actual visual acceptance at target resolutions remains pending.
- [~] **BUG-010 — bottom-bar clutter:** duplicate bottom presets were removed and a regression contract test exists; full usability/accessibility review of all relocated controls remains pending.

### December 6 user-reported application, voice and scrolling defects

See the full [user-reported defect register](USER_REPORTED_BUG_REGISTER_2026-12-06.md). The current source batch:
- [x] Maps plain “open settings” to Windows Settings and “open VICE settings” to the internal settings drawer; adds Recycle Bin and common shell locations.
- [x] Adds conservative fuzzy matching for misspelled action verbs, app names and partially transcribed multiword targets; ambiguous matches are rejected.
- [x] Expands app discovery across Start Menu shortcuts, Windows packaged-app registration, installed-program registry entries and validated local Steam libraries; caches and pre-warms the inventory.
- [x] Replaces fixed seven-second push-to-talk recording with Silero VAD with adaptive RMS fallback, pre-roll, silence hangover and a bounded maximum duration.
- [x] Reports wake-word ACTIVE only after the microphone stream opens.
- [x] Routes mouse-wheel input to Applications, the settings drawer and nested chat transcripts.
- [x] Push run #769 and PR run #768 passed 13/13 jobs each, including Windows installer smoke/package generation.
- [ ] Target-Windows acceptance remains pending for wake-word accuracy, VAD, actual app launches and inventory, launch latency and mouse-wheel behavior.
- [ ] The current branch contains no dedicated File Management Settings page; identify the intended control before implementing a new screen.
- [ ] ShellExecute launches still need window-level postcondition evidence where available.

### Additional regressions and security

- [x] **BUG-011 — chat creation/deletion/sidebar synchronization:** distinct display-only labels, checked deletion results, stale-selection clearing, active-chat fallback, cascade/restart tests and UI contract coverage are implemented. CI passed on the integrated branch.
- [x] **BUG-012 — clipped long messages:** batched transcript layout measures wrapped text widgets and expands them before updating the scroll region; regression tests exist.
- [x] **BUG-013 — wrong chat highlight while busy:** active chat selection is restored in both Chats and recent-chat lists; regression tests exist.
- [x] Risk-based permission policy integrated into the active branch; unknown actions default to confirmation, direct-request provenance is checked, approvals remain single-use/fingerprinted/expiring, and Emergency Stop is retained.
- [x] SQLCipher backend, DPAPI-backed master-key storage, encrypted backup/restore, staged key rotation and recovery journal have implementation and integration/unit coverage; CI exercises real Windows SQLCipher/DPAPI/ACL paths on disposable data.
- [x] Privacy inventory and category-scoped deletion foundations, bounded audit review, dependency lock/audit/SBOM pipeline, clean-install smoke and evidence-bearing package generation exist.
- [~] Application launch verification: spawned-process survival is now checked over a bounded startup window, with five regression tests; ShellExecute shortcut launches remain unverified when no process handle is available. End-to-end Notepad launch and target-Windows acceptance are still pending.
- [~] Target-Windows acceptance: GUI, chat lifecycle, app discovery/filter/launch, voice setup, battery accuracy, system telemetry, wireless controls, displays, backups/recovery and install/upgrade behavior.
- [~] Review and reconcile the historical UI defect ledger against actual target-laptop behavior; do not reopen already fixed defects without new reproduction evidence.
- [x] **Browser DNS-rebinding/TOCTOU mitigation implementation:** the direct public-page reader and Playwright loopback HTTP/CONNECT proxy pin outbound sockets to validated public numeric IPs. Regression tests cover numeric-IP connection, HTTPS tunnelling, private-target rejection, HTTP framing, disallowed methods and proxy wiring. Runs #733/#734 passed 13/13 jobs each. Live Windows Chromium acceptance, residual TOCTOU review and independent security review remain pending.
- [ ] Complete target firewall/LAN exposure review and independent security assessment.
- [ ] Review retention/deletion completeness across databases, backups, logs, browser profile, exports and Android-local data.
- [ ] Final integrated regression/skip review after all code work is complete; the current CI pass is evidence for this HEAD, not a permanent guarantee.

**Phase 1 status: NOT CLOSED.** Most listed source fixes and CI gates are present. Remaining work is primarily target-device acceptance, residual security review and any defects found during that acceptance.

---

## Implementation workstream 2 — Conversational intelligence

- [x] Local Ollama chat and streamed responses.
- [x] Natural-conversation guidance and separation of ordinary chat from action planning.
- [x] Quick / Auto / Think routing foundations, configured fast/reasoning model selection and safe missing-model fallback.
- [x] Bounded, chronology-preserving recent conversation context.
- [x] Automated tests for streaming, conversation guidance, context trimming and model routing.
- [~] Validate answer quality, first-token latency, routing and GPU/VRAM behavior using the user's actual local Ollama models on the HP Victus.
- [~] Expand tests for ambiguity, malformed/partial model output, truthful action reporting and difficult follow-up cases.
- [x] Model-generated long-conversation summaries are persisted per conversation in the local database, bounded and filtered for common credential patterns, tied to a digest of the covered transcript prefix, invalidated when the prefix changes, and reusable after restart.
- [x] `/summary show|edit <text>|clear` supports inspecting, manually revising and deleting a saved summary. User-edited summaries are preserved across turns; chat deletion and the privacy chat-data deletion category remove their summaries. Summary-table migration and legacy backup compatibility are tested.
- [x] Prompt-injection boundaries are explicit in chat, task planning and browser-page planning; regression tests verify quoted/pasted content and webpage text remain untrusted data. Document summarization already explicitly treats embedded instructions as untrusted content.
- [~] Validate answer quality, first-token latency, routing and GPU/VRAM behavior using the actual local Ollama models on the HP Victus; difficult follow-ups and long-history recall still need target-device acceptance.
- [~] Complete adversarial acceptance across documents and live webpages, including end-to-end model behavior rather than prompt-contract tests alone.

**Phase 2 status: PARTIALLY IMPLEMENTED.** Durable, editable and deletion-aware local summaries plus deterministic context-safety tests are implemented and CI-verified. Model-quality acceptance, target-device latency/VRAM testing and broader adversarial acceptance remain.

---

## Implementation workstream 3 — Voice-first experience

- [x] Faster-Whisper push-to-talk adapter with configurable language/prompt, cached model loading and CUDA-to-CPU fallback.
- [x] Sherpa-ONNX open-vocabulary keyword spotting as the primary wake-word engine; Vosk retained as a compatibility fallback.
- [x] Windows default capture endpoint lookup through IMMDeviceEnumerator.GetDefaultAudioEndpoint, preferring eConsole for voice commands and falling back to eCommunications.
- [x] Exact Core Audio IMMDevice endpoint-ID to PortAudio/WASAPI mapping through PaWasapi_GetIMMDevice when exported; guarded unique-name fallback for older PortAudio DLLs; ambiguity fails closed.
- [x] Shared microphone resolver for wake-word and push-to-talk, with Core Audio endpoint-change notifications and stream-reopen recovery.
- [x] Vosk compatibility-model installer/readiness checks aligned with the official small-en-us-0.15 archive (compiled Gr.fst/HCLr.fst, no graph/words.txt requirement).
- [x] Local queued TTS, Stop Speech, Piper-first synthesis and Windows TTS fallback.
- [x] Voice discovery, preview, explicit selection and persisted engine/voice/speed/style preferences.
- [x] English US/UK and Hindi, Malayalam, Marathi and Telugu voice catalogue foundations; spoken voice-setting commands.
- [x] Automated tests added for Core Audio default-role selection, exact endpoint-ID mapping, borrowed COM pointer ownership, endpoint notifications, push-to-talk stream reopening, Vosk model layout and Sherpa wake-word behavior. These latest tests still require fresh CI validation.
- [x] Qwen3-ASR 0.6B isolated Python 3.12 worker, pinned model installer/cache and language-aware ASR routing integrated into push-to-talk and DICTATE.
- [x] NVIDIA Parakeet TDT 0.6B v3 int8 ONNX installer/cache and sherpa-onnx ASR adapter integrated for supported European languages; Hindi is explicitly excluded.
- [x] Voice Settings now exposes Auto, Qwen3-ASR, Parakeet TDT and Faster-Whisper choices. Vosk is rejected for full-sentence transcription and retained only for wake-word compatibility.
- [~] Run the new ASR routing regression suite in CI, then benchmark Qwen, Parakeet and Faster-Whisper for English, Hindi and Hinglish; measure WER/CER, latency, RAM/VRAM and coexistence with Ollama before finalizing defaults.
- [~] VICE Flow currently has a local DICTATE action that copies exact transcript text to the clipboard. Global hotkey dictation, focused-app context, custom vocabulary, formatting/cleanup and automatic text insertion remain outstanding.
- [~] Target-device acceptance remains open for actual endpoint switching, wake-word false accepts/misses, noisy-room behavior, VAD, English/Hindi/Hinglish recognition, speech interruption, TTS and long-duration listening.
- [ ] Complete robust barge-in/continuous turn-taking and ensure listening, thinking, speaking and interrupted states cannot race.
- [ ] Validate multilingual recognition and mixed-language/language-switch behavior on-device.
- [ ] Add pitch control only if a selected engine exposes a reliable supported API; do not simulate unsupported pitch control.

**Phase 3 status: PARTIALLY IMPLEMENTED.** The Qwen/Parakeet/Faster-Whisper routing, separate model installers and engine selector are integrated in source, with deterministic regression tests added. Current CI validation, real model installation, English/Hindi/Hinglish benchmarking, physical HP Victus audio acceptance, barge-in and the remaining VICE Flow capabilities are still open.
---

## Implementation workstream 4 — Self-control and advanced computer use

- [x] Internal command parser and foundations for Voice Core, Chats, workspace navigation, chat rename and response-mode controls.
- [x] PolicyBroker and provenance-aware permission checks integrated; unknown/mutating/browser/desktop-input actions remain confirmation-gated.
- [x] Application discovery and explicit approved app launching.
- [x] Bounded file search/read/preview/summarization, copy/move/rename/folder creation/Recycle Bin, batch operations and safe archive/download foundations.
- [x] Isolated Playwright browser context, bounded inspection and individually approved navigation/click/text-entry/search actions.
- [x] Screenshot/OCR and local vision foundations.
- [x] Task history and review-only recovery foundations; no blind replay.
- [~] Complete reliable voice/chat control of VICE itself: workspace/panel navigation, chat lifecycle, settings, modes, voices, listening/speaking and truthful state reporting.
- [x] Add a read-only Permissions & Safety status view, bounded pending-approval metadata, and risk-specific explanations in approval prompts; status view cannot approve or execute actions.
- [x] Bind desktop typing/hotkey proposals to the exact foreground window title, HWND and PID; reject stale or mismatched window identity before sending input.
- [~] Add operation-specific postcondition evidence for app launch, browser, desktop/window and file actions.
- [~] Complete stale workflow detection and safe recovery proposals using fresh state checks.
- [ ] Resolve browser DNS-rebinding/TOCTOU risk and complete prompt-injection, redirect, download and sensitive-field security review.
- [ ] Validate actual Windows focus/keyboard behavior and every supported app/browser/file workflow on the target PC.

**Phase 4 status: PARTIALLY IMPLEMENTED.** Broad computer-use foundations, permission status/explanations and exact-window-bound desktop-input approvals exist. Complete self-control, operation-specific evidence across all adapters, security review and device acceptance remain.

---

## Implementation workstream 5 — Memory and personalization

- [x] Explicit local memory create/list/search/delete-one/delete-all foundations.
- [x] Lexical recall of explicitly saved memories.
- [x] Optional local-model relevance reranking foundation (not a vector database).
- [x] Privacy inventory and category-scoped deletion foundations.
- [x] Add explicit memory edit/content correction and category update, with `/memories`, `/edit-memory`, `/forget` and `/recall` commands and regression tests.
- [~] Improve broader user-visible memory review, correction and control flows; current controls are command-driven rather than a dedicated visual memory manager.
- [ ] Implement durable local semantic/vector memory only after encryption, deletion, export, backup and retention lifecycle are designed.
- [ ] Add long-term conversation/project summaries and reliable cross-session recall.
- [ ] Add user-editable categories, ranking, expiry and provenance.
- [ ] Test deletion across database, indexes, summaries, backups and exports.
- [ ] Preserve explicit opt-in; no hidden automatic memory capture or silent storage of sensitive data.

**Phase 5 status: PARTIALLY IMPLEMENTED.** Explicit local memory CRUD, edit/category correction, lexical recall and optional local-model reranking exist. A dedicated visual memory manager, semantic/vector index and full lifecycle controls do not.

---

## Implementation workstream 6 — Task execution and productivity

- [x] Constrained local-model task planning with validated allowlisted operations.
- [x] Per-action approval, task history and review-only recovery foundations.
- [x] One-time reminders and recurring reminders.
- [x] Recurring reminder list/cancel/pause/resume/edit/status controls; edits require confirmation and overdue reminders do not burst-replay.
- [x] Natural-language one-time schedule parser with explicit-offset ISO support and confirmation preview.
- [x] Local calendar `.ics` and unsent email `.eml` export.
- [x] Workflow checkpoint storage, recovery classification and conservative retry guidance.
- [~] Reminder parsing now supports explicit IANA zones and rejects ambiguous/nonexistent DST wall times; saved workflow schedules still require explicit-offset ISO timestamps, and recurring schedule semantics remain interval-based.
- [x] Persist user-owned workflow definitions with 1–5 bounded steps and a strict allowlist; unsupported/sensitive operations and unknown fields are rejected.
- [x] Add manual, one-time and interval schedules; saved definitions start disabled and require explicit enablement.
- [x] Add a foreground scheduler that queues due workflows for user approval, then retains per-step PolicyBroker approvals; overdue intervals skip missed occurrences rather than burst-running.
- [x] Add `/workflow create|list|show|run|schedule|enable|pause|delete|scheduler|pause-all|resume-all|due` command controls and workflow history linkage.
- [~] Cross-process manual-vs-scheduled overlap/idempotency, full workflow timezone/DST expressions and sleep/resume/clock-change acceptance remain; scheduled claims are atomic but independent manual runs are not globally serialized.
- [x] Add `/workflow run id` run-now, task-run IDs/history linkage, per-step PolicyBroker approval and atomic saved-definition run/approval state update.
- [x] Add opt-in current-user Windows background queue worker, startup registration, single-instance mutex, pause/master switches, non-sensitive due notifications and restart-persistent approval queue. Worker never executes actions; reopening VICE and approving each step is mandatory.
- [ ] Improve document creation/editing with previews, bounded inputs and no-overwrite defaults.
- [ ] Add email/calendar/application provider integrations only after OAuth scope minimization, encrypted token storage, revocation, audit and explicit send/write approval.
- [ ] Test sleep/resume, restart, timezone/DST/clock changes, network loss, partial writes, cancellation and crash recovery.

**Phase 6 status: PARTIALLY IMPLEMENTED.** Persisted bounded workflow definitions, manual/one-time/interval scheduling, foreground and opt-in background due-queueing, approval-gated run-now, per-step PolicyBroker checks, task-run IDs and atomic scheduled-approval consumption exist. The background worker only queues approvals; it does not execute actions. Cross-process overlap/idempotency, workflow-specific IANA schedule input, full recovery/device lifecycle acceptance and external integrations remain.

---

## Implementation workstream 7 — Research and knowledge

- [x] Read bounded public web pages through validated HTTP(S) retrieval.
- [x] Isolated browser workflows with bounded page inspection and approved browser actions.
- [x] Read/extract supported text, PDF, DOCX and optional XLSX documents.
- [x] Local-model summarization of user-approved document text.
- [x] Screenshot/OCR and optional local image/vision analysis foundations.
- [x] Add stable source anchors for supported local documents (PDF pages, DOCX paragraphs/tables, XLSX sheets/rows and text lines) and remove citation-like labels that do not exist in the extracted source during local document summaries.
- [~] Expand multi-source web research orchestration and source-quality evaluation; document-source anchors are not yet web citations.
- [ ] Add source citations and verifiable references to multi-source web research answers; current citation validation covers supported local-document anchors only.
- [ ] Build a local knowledge base over user-approved documents with indexing, retrieval and refresh controls.
- [ ] Implement RAG with explicit source grounding, document provenance and deletion/update lifecycle.
- [ ] Add research synthesis/comparison workflows that distinguish sourced facts from model inference.

**Phase 7 status: FOUNDATIONS ONLY.** Web retrieval, browser automation, document extraction and local-document source-anchor validation exist. Citation-backed multi-source web research, local indexing and durable RAG are not present.

---

## Implementation workstream 8 — Windows system control

- [x] Read-only system/resource/storage/process/network/battery reporting.
- [x] Live CPU/GPU/RAM/VRAM/network monitor foundations with one-second refresh and unavailable-state handling.
- [x] Battery history, charge/discharge rate and guarded remaining-time fallback.
- [x] Approved volume and brightness controls.
- [x] Window inventory/actions and multi-monitor layout foundations.
- [x] Wi-Fi saved-profile controls and Bluetooth device enable/disable foundations.
- [x] Screenshot/OCR/local vision, file inventory, duplicate scan, batch file operations and safe downloads.
- [x] Windows notifications and application monitoring foundations.
- [x] Relevant automated tests exist for system monitor, battery history, wireless controls, window layouts, notifications, file operations and app monitoring.
- [~] Validate real Wi-Fi/Bluetooth adapters, volume/brightness, GPU/VRAM telemetry, battery cycles, notifications, app monitoring and multi-monitor/mixed-DPI behavior on the HP Victus.
- [~] Verify every system-changing operation's approval and postcondition on actual Windows 11; source-level postcondition checks now cover selected window and brightness operations, but device acceptance is outstanding.
- [ ] Close any hardware-specific defects discovered during acceptance.

**Phase 8 status: IMPLEMENTED FOUNDATIONS; DEVICE ACCEPTANCE PENDING.** Selected window/brightness postconditions have source-level verification and regression coverage; real adapter, mixed-DPI, battery-cycle and hardware behavior still requires target-PC acceptance.

---

## Implementation workstream 9 — Android companion and ecosystem

- [x] Kotlin/Jetpack Compose Android companion source.
- [x] Secure pairing foundations, TLS certificate pinning, Android Keystore token protection, HMAC request signing, replay protection and device revocation.
- [x] Authenticated PC chat, app discovery, approved PC app launch, emergency stop/resume and PC system/storage reports.
- [x] Bounded phone-to-PC upload and PC-to-phone shared-folder download with hashes and no-overwrite behavior.
- [x] Local Android app discovery/status and opt-in local notification history.
- [x] Optional Android on-device speech transcription and explicit offline system-TTS Speak/Stop controls.
- [x] Android debug build and JVM signing tests pass in the existing CI matrix.
- [~] Physical Android pairing, approval, transfer, revocation, notification and lifecycle acceptance remains pending.
- [ ] Add user-controlled notification forwarding/mirroring to the PC if retained in the approved scope.
- [ ] Complete Android voice assistant/foreground-service experience, wake-word and lifecycle behavior within Android platform rules.
- [ ] Add phone camera integration if retained in the approved scope.
- [ ] Implement and test approved cross-device settings/memory/context synchronization.
- [ ] Expand remote operations only through the same authenticated allowlist and approval model.

**Phase 9 status: PARTIALLY IMPLEMENTED.** Companion foundations and CI build exist; physical-device acceptance and broader ecosystem features remain.

---

## Implementation workstream 10 — Reliability and final release

- [x] Automated validation workflow across Linux/Windows Python 3.11–3.14.
- [x] Windows SQLCipher/DPAPI/ACL test jobs.
- [x] Android debug build/JVM test job.
- [x] Dependency lock, vulnerability audit and CycloneDX SBOM jobs.
- [x] Windows clean-install smoke and source/APK package generation with manifest/checksum.
- [x] Backup/restore, encrypted backup, staged key rotation and recovery foundations with automated tests.
- [x] Diagnostics, bounded logs, audit review and emergency-stop foundations.
- [~] Target Windows 10/11 installation, upgrade, repair, rollback, uninstall and reinstall acceptance.
- [~] Target hardware performance, stability, long-session, restart, device-loss, disk-full and network-loss acceptance.
- [ ] Independent security review and remediation of findings.
- [ ] Final end-to-end regression across Windows, Android and browser/security workflows.
- [ ] Finalize release notes, support/upgrade policy and recovery instructions.
- [ ] Produce and sign the stable release artifacts when signing infrastructure is available.
- [ ] Declare VICE 1.0/release-ready only after all required acceptance evidence is recorded.

**Phase 10 status: PARTIALLY IMPLEMENTED.** The CI/package/security engineering foundation is substantial; final reliability, independent review and release acceptance remain.

---

## Three separate requirements — not phases

### A. Electron desktop conversion

- [ ] Electron application scaffold and secure Python/backend bridge.
- [ ] Reuse the approved HTML/CSS/JavaScript/Tailwind frontend.
- [ ] Preserve local Ollama, chat history, workflows and PolicyBroker approval boundaries.
- [ ] Validate Electron process lifecycle, navigation isolation, IPC security and Windows packaging.

**Audit finding:** no Electron scaffold or HTML/CSS/JavaScript frontend files were found in the audited branch; the checked-in desktop UI is Tkinter. The approved web frontend must be located or added before conversion can be marked started.

### B. Background operation

- [x] Opt-in current-user Windows startup registration foundation exists; startup is disabled by default.
- [ ] System tray and minimize-to-tray behavior.
- [ ] Visible running/listening/background status and user controls.
- [ ] Coordinate safe background execution with the Phase 6 scheduler.
- [ ] Crash recovery, shutdown handling, Emergency Stop and clean uninstall.

**Audit finding:** opt-in startup is not equivalent to a tray application or a background task scheduler. Those remain unimplemented.

### C. Windows installer and packaging

- [x] Launcher/Python selection and optional dependency setup scripts.
- [x] Clean install-only smoke mode.
- [x] Source/APK package generation, exclusions for secrets/runtime data, manifest and SHA-256 checksum.
- [x] Existing CI package gate passed in run #699; the latest integrated source/package gate passed in runs #846 and #847 (13/13 jobs each).
- [ ] Polished installer with shortcuts, first-run setup and optional components.
- [ ] Upgrade, repair, rollback, uninstall and reinstall flows preserving user data.
- [ ] Validate lifecycle on target Windows 10/11.
- [ ] Release signing when infrastructure is available.

**Audit finding:** package generation and clean-install smoke exist; a polished end-user installer and full lifecycle validation do not.

---

## Repository and CI audit notes

- Audited branch: `feature/phase1-8-integrated-completion`; audited application-code commit: `30dbadaf44cc44cbd0a42dfb72fbfd77726e4c10`; current branch state is tracked by PR #15. The latest CI evidence for HEAD `09a13886fc326c44d52959fb8603121cf69d252a` is push run #847 and PR run #846, both 13/13 jobs successful.
- PR #15 is open/draft/unmerged; no merge was performed.
- `main` remains at `37ee16a5504980701c19fa7d67ed0abb293739c6`.
- Latest application-code validation runs #768 (PR) and #769 (push) both completed successfully with all 13 jobs successful: Android debug build; Linux/Windows Python 3.11–3.14 matrix; Windows SQLCipher/DPAPI/ACL; dependency audits/SBOMs; Windows clean-install/package.
- Historical baseline references to runs #699 and #709 remain for chronology; current proxy and integrated-source CI evidence is recorded above and in `docs/PHASE1_TEST_READINESS.md`.
- `docs/VICE_CURRENT_STATE.md` is version 0.85.0-dev and was refreshed 2026-12-10; its CI section records the current validated source HEAD and run #1359.
- `docs/SECURITY_AUDIT.md` is explicitly a 0.53.0-dev static snapshot. Some findings are superseded by later code (for example persistent nonce storage and SQLCipher/encrypted-backup work); it must be refreshed, not treated as the current security verdict.
- `docs/VICE_PHASE1_8_MASTER_EXECUTION.md` is an integration execution map with a different Phase 1–8 numbering and only partial coverage of the preferred 10-phase order. Use this file as the master phase checklist and keep the old map as implementation history until it is reconciled.
- Repository audit refreshed 2026-12-10. The latest successful full matrix is run #1359 on source HEAD `b018feca` (13/13 jobs; 687 tests in each full regression/clean-package suite). Target-Windows, physical-Android and independent-security acceptance remain separate.

## Immediate remaining-work order

1. Finish Phase 1 target-Windows acceptance and residual security review; fix only reproduced defects.
2. Run the already-authored Phase 2/3 acceptance procedure on the target laptop after the user starts the supervised test stage.
3. Complete Phase 4/6 operation postconditions, self-control, cross-process workflow idempotency and target-device acceptance.
4. Implement the missing Phase 5 semantic-memory lifecycle and Phase 7 research/RAG/citation capabilities.
5. Complete Phase 8 Windows hardware acceptance and Phase 9 physical Android acceptance.
6. Complete Phase 10 independent review, reliability and final release gates.
7. Handle Electron, tray/background and polished installer as the three separate requirements.

Do not restart completed checklist items. Reopen an item only when new evidence demonstrates a regression or a previously untested acceptance requirement fails.


## Latest validation checkpoint — 15 December 2026

- Validated HEAD `fc8da950f0d92e3ae80dd6701ff6f12101d5ff19`; [CI #280](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49422644636) passed 341 targeted and 1,092 full regression tests, compile/import and package upload.
- Artifact: [VICE-AI-v10-UI ZIP](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49422644636/artifacts/16824733709), 963,067 bytes.
- UI background workers now cover vitals, application inventory, model discovery/switching and diagnostics. G21–G24 remain partial pending cooperative cancellation, progress, telemetry and target-device verification.
- Next: shared global stop/cancellation design, full worker-thread audit, browser SSRF/DNS review, prompt-injection/data-retention review and UI/backend parity. Connectors and Android remain deferred.
