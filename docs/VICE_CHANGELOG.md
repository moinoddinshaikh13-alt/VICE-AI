# Changelog — 15 December 2026 (CI run #280)

## VICE v10 UI — latest repository validation

- Validated HEAD `fc8da950f0d92e3ae80dd6701ff6f12101d5ff19`; [CI #280](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49422644636) passed 341 targeted tests and 1,092 full repository tests, compile/import checks and source package upload.
- Artifact: [VICE-AI-v10-UI ZIP](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49422644636/artifacts/16824733709), 963,067 bytes, SHA-256 `f5ca333fb50a01a0817ba0e997a546837550a369fe2e769dbbaf5d03bffb632a`.
- Current v10 work includes approval-gated browser history and profile privacy controls; bounded/cancellable document analysis with extraction coverage warnings; Chat/Voice preference routing and allowlisted media controls.
- System vitals, app inventory, model discovery/switching and diagnostics run on background QThreads. UI updates return through Qt signals, stale worker results are rejected, model operations are serialized and shutdown joins workers.

### Remaining acceptance

G21–G24 remain partial pending cooperative cancellation/progress/cache-age/latency telemetry and target-device acceptance. Global stop unification, full worker-thread audit, browser SSRF/DNS review, GFG target-device acceptance, real Windows media playback, Ollama/TTS performance and UI/backend parity remain open.


---

# Changelog — 15 December 2026 (CI run #277)

## VICE v10 UI — background responsiveness and workspace reliability

- Validated commit `40909bf717d464a497b3aab7d02a7dbf1b032f78`; [CI #277](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49421605047) passed 341 targeted and 1,092 full repository tests, compile/import checks and packaging.
- System vitals now sample in `SystemVitalsWorker`; app inventory, model discovery/switching and diagnostics use `FunctionWorker` and Qt signal delivery.
- Model discovery and switching are serialized; chat/voice requests are preserved while switching; stale worker signals are ignored; worker cleanup and bounded shutdown are explicit.
- Removed the obsolete synchronous diagnostics implementation and added regression coverage against reintroducing it.
- Browser: approval-gated history, opt-in persistence and explicit profile deletion. Documents: bounded multi-part analysis, cancellation and extraction-coverage warnings.
- Voice/media: shared Chat/Voice preference routing, live TTS reload and allowlisted PolicyBroker-controlled Windows media keys.
- Artifact: [VICE-AI-v10-UI ZIP](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49421605047/artifacts/16824732371), 959,003 bytes, SHA-256 `a00316909dfaf1489eed6711b83e09f46348287f89a7d23ece7e7954396c4487`.

### Remaining acceptance

G21–G24 are partially addressed; app/diagnostics progress and cooperative cancellation, cache-age/latency telemetry, full global stop unification, browser SSRF/DNS review, GFG target-device acceptance, actual Windows media playback, Ollama/TTS performance and full feature parity remain open.

---

# Changelog — latest verified checkpoint (15 December 2026)

## VICE v10 supplied UI — browser/document reliability follow-up

- Validated branch commit: `a17d45c00d4b62c137d1276d5f4c19747a4f93dc`.
- CI run [#251](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49418505163) passed: compile, import smoke, 340 targeted tests, 1,088 full regression tests, package and artifact upload.
- Browser: added Back/Forward/Reload controls, opt-in persistent profile controls, separate approval for clearing stored profile data, accurate closed-session persistence status, worker operation allowlist and proposal expiry pruning.
- Documents: added multi-segment analysis, hierarchical reduction, stream cancellation, extraction-limit notices for bounded PDF/XLSX/text extraction, export coverage warnings, and Emergency Stop clearing of loaded source data.
- Reliability: restored the shared permission-confirmation helper used by compatibility launchers; updated CI path filters; cleared visible stale approvals during Emergency Stop.
- Artifact: [VICE-AI-v10-UI ZIP](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49418505163/artifacts/16822316322) (949,955 bytes; SHA-256 `07ae354c76d6e54d55cd4c92c1494ac3fd6d4162f52fc262eb26672332540956`).

### Still open

Real Windows browser/media/TTS/GFG acceptance, global stop unification, UI-thread performance, full UI/backend parity, browser SSRF/DNS review and release documentation reconciliation. Connectors and Android remain deferred.

---

# VICE_CHANGELOG

## 2026-11-27 — 0.1.0
- Created initial Windows foundation and Android Compose starter.
- Added loopback-only Ollama client and configurable model.
- Added SQLite conversation history and audit events.
- Added allowlisted app-launch command with per-action desktop approval.
- Added read-only filename search.
- Added emergency stop/resume.
- Added initial unit tests and setup documentation.
- No physical-device testing is claimed.

## 2026-11-27 — 0.1.1 (voice extension)
- Added optional offline push-to-talk speech recognition using Vosk.
- Added optional offline speech output using pyttsx3.
- Added separate setup script for voice dependencies and one-time English model download.
- Voice is not always-on; no wake word is implemented.
- Re-ran Python syntax checks and unit tests successfully.


## 2026-11-27 — 0.2.0
- Hardened action approvals with 60-second expiry and action fingerprint binding.
- Added single-use approval invalidation for expiry and mismatched action details.
- Added conservative sequential task planner and `/plan` command.
- Each planned step prompts separately; rejection or failure cancels remaining steps.
- Expanded automated tests from 4 to 8.
- Device-level and integration testing remain pending.


## 2026-11-27 — 0.3.0
- Added approval-gated text document reading for configured roots.
- Added approval-gated file copy and move with no-overwrite behaviour.
- Added path-boundary checks, symbolic-link restrictions and size/format limits.
- Added UI commands `/read`, `/copy` and `/move`.
- Added temporary-directory tests for read, copy, move and path rejection.
- Rename, PDF extraction and broad document parsing remain future work.

- Added `/summarize <path>`: asks approval to read a supported file, then summarizes a bounded excerpt using local Ollama.
- Refreshed current-state documentation to remove stale implementation claims and list current limitations accurately.


## 2026-11-27 — 0.4.0
- Added application discovery from Windows Start Menu shortcuts and common executables.
- Added approved launching of discovered applications and early process-exit verification where supported.
- Expanded document extraction to PDF and DOCX using optional parser dependencies, with bounded size/text.
- Added approved HTTP/HTTPS URL opening in the default browser; no website interaction is implemented.
- Expanded automated tests for discovery, URL validation and text document extraction.

## 0.5.0 — Read-only public webpage extraction
- Added `/readweb <URL>` with one-time explicit approval.
- Added bounded HTML/plain-text extraction without JavaScript, cookies, form submission, clicking, or browser-session access.
- Restricted navigation to public HTTP/HTTPS hosts on standard ports; validates redirect targets and caps redirects, response size, text length, and timeout.
- Added tests for private-address rejection, URL validation, text extraction, and approval gating.
- This is not full browser automation; DNS rebinding and target-Windows network behavior still require security testing.

## 0.6.0 — Secure PC–Android pairing foundation
- Added an opt-in HTTPS companion API with TLS 1.2 minimum and generated self-signed certificate.
- Added short-lived one-use pairing code, attempt cap, device identity and random bearer token issuance.
- Stores only SHA-256 token hashes on PC; authenticated ping uses HMAC-SHA256, timestamp validation and nonce replay protection.
- Added local PC-side device listing and revocation CLI.
- Added Android Compose pairing UI, exact certificate SHA-256 pinning, and Android Keystore AES-GCM token storage.
- The API exposes only status, pair and authenticated ping. No remote actions, files, notifications or phone commands are available.
- Requires Android build validation, Windows firewall/LAN testing and independent security review before production use.

## 0.7.0 — Approved companion actions and phone-to-PC transfer
- Upgraded the authenticated HTTPS companion API to v2.
- Added authenticated Windows app discovery and allowlisted app launch proposals.
- Every app launch is separately approved on the initiating Android device; action proposals are device-bound, single-use and expire after 60 seconds.
- Added companion emergency stop/resume controls. These do not share state with the desktop UI's separate emergency stop.
- Added phone-to-PC file upload to Documents/ViceTransfers, with a 25 MB limit, explicit Android confirmation, filename sanitization, generated destination names, SHA-256 validation and no-overwrite atomic placement.
- Added integration tests for device-bound approvals, replay, emergency stop, transfer integrity and rejected path-like filenames.
- Android Gradle compilation and physical Windows/Android testing remain unverified.


## 0.8.0 — Six-area expansion
- Added authenticated PC-to-phone file sharing from the dedicated Documents/ViceShare folder; list/download is bound to opaque file IDs, files are bounded to 25 MB, and Android verifies SHA-256.
- Added optional Android NotificationListenerService with manual permission enablement, capped local-only notification history, view and clear controls. Notification content is not sent to the PC.
- Added opt-in Vosk wake-word listener for “Vice” in the Windows app; microphone remains off until enabled and is released on stop/app close.
- Added explicit SQLite memory CRUD and desktop commands; no automatic memory extraction.
- Added timezone-aware local reminders, one-time due claims, cancellation and desktop polling while the app is running.
- Added constrained structured planner for up to five explicit app-launch steps, with existing per-step approval retained.
- Added automated tests for new Python features and HTTPS PC-to-phone transfer.
- Android Gradle build, emulator/physical device, target Windows microphone and LAN integration tests remain pending.


## 0.9.0 — Natural-language task orchestration
- Local Ollama JSON-mode intent parser distinguishes ordinary chat, unsupported requests and supported task plans.
- Supports up to five approved steps for application launch, filename search, file reading/summarization, file copy/move, URL opening and public webpage reading.
- Plan preview and separate approval for each step; rejection/failure cancels the remaining sequence.
- Strict local validation; no shell, scripts, delete, install, messaging or credential operations.
- New 0.9.0 changes are awaiting the final comprehensive test phase by user direction.


## 0.10.0 — Isolated browser workflow foundation
- Optional Playwright/Chromium browser session isolated from personal browser profiles.
- Bounded visible-page inspection and temporary semantic element IDs.
- Per-action approval for navigation, safe click, safe text entry and history controls.
- Exact-host allowlist, public-address validation, read-only network methods, blocked form submission/downloads/popups/uploads and sensitive-field restrictions.
- Explicitly opted-in persistent VICE-only profile with disable and clear controls.
- Emergency-stop cancellation and optional installer.
- Testing and Windows target-device validation deferred until the final phase.

\n## 0.11.0–0.15.0 — Capability expansion\n- Natural-language one-action browser workflows with safe public search support.\n- Local workflow history, recovery guidance and SHA-256 file copy/move verification.\n- Approved Windows folder, rename, Recycle Bin, focused-window typing and allowlisted shortcut operations.\n- Optional XLSX extraction.\n- Android local status and installed-app launcher.\n- Stoppable local TTS, wake-word error handling/rearming and configurable capture duration.\n- Testing intentionally deferred to final phase.\n