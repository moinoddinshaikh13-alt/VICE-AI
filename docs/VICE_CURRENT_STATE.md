# VICE current development state

Last updated: 2026-12-06 (branch HEAD `5811f7dfa6d7dcb3ea145edf3d4c862099de4019`; full CI for this HEAD is pending)
Version: 0.85.0-dev
Development branch: `feature/phase1-8-integrated-completion`

## What this snapshot contains

VICE is a local-first Windows desktop assistant built around a Python/Tkinter desktop UI, local Ollama chat, SQLite conversation history, explicit action approvals and an optional Kotlin/Jetpack Compose Android companion. This is a supervised development/test snapshot, not a stable release and not a claim that every roadmap phase is complete.

The canonical scope and remaining-work checklist is [VICE_MASTER_ROADMAP.md](VICE_MASTER_ROADMAP.md). The detailed Phase 2/3 device procedure is [PHASE2_3_ACCEPTANCE.md](PHASE2_3_ACCEPTANCE.md).

### Desktop, chat and conversation handling

- Local Ollama chat with streamed responses and Quick / Auto / Think routing.
- Bounded recent conversation context that preserves message chronology. Optional `/summary on|off|status|show|clear` enables incremental local-model summaries of older messages while recent messages remain verbatim; summary cache is process-local and regenerated after restart.
- Chat creation, distinct display labels for empty chats, checked deletion, active-chat fallback and sidebar resynchronization.
- Transcript sizing for long wrapped messages and protection against stale chat selection while a response is active.
- Dedicated Applications workspace with discovery, filtering and explicit approval-gated launching. Inventory combines Start Menu shortcuts, registered packaged apps, uninstall-registry entries and validated local Steam libraries; results are cached and warmed in the background. Windows Settings, Recycle Bin and common shell locations have explicit launch targets. App discovery breadth still needs acceptance against the user's actual installed applications.
- Live CPU/GPU/RAM/VRAM/network telemetry with one-second UI refresh; system, storage, battery, process and network reports.
- Voice Core, Chats, Applications, settings and utility workflows remain within the existing desktop application.

### Voice

- Faster-Whisper is the preferred local push-to-talk recognizer (multilingual small model); Vosk remains the speech-input fallback and opt-in wake-word engine. Push-to-talk now captures variable-length audio using adaptive RMS voice activity detection, a 300 ms pre-roll, configurable silence hangover (0.85 s default), initial-speech timeout and 30 s default maximum.
- Faster-Whisper model caching, configurable language/prompt, Windows NVIDIA CUDA DLL discovery, CUDA-to-CPU fallback and separate readiness diagnostics are implemented.
- The Vosk wake-word listener checks partial as well as final hypotheses. The UI reports ACTIVE only after the microphone stream opens; actual detection still depends on the installed Vosk model, microphone and room conditions. Wake-word listening remains opt-in.
- Local queued speech output, Stop Speech, Piper voice catalogue/selection and Windows TTS fallback are preserved; this upgrade does not change TTS or voice selection.
- Python 3.12 is the recommended Windows environment for the tested CUDA/DLL path. Other supported environments may use CPU fallback when compatible dependencies are available.
- Direct application launch resolution now tolerates conservative action-verb and app-name typos, partial multiword transcripts and common natural-language references while rejecting ambiguous matches. Voice commands with a leading “Hey VICE” prefix are normalized before action routing. The existing PolicyBroker path remains in force.
- Spawned application processes now receive a bounded startup-window survival check. A process that exits during the window is reported as not surviving startup; Windows shortcut launches through ShellExecute return an explicit unverified result when no process handle is available. Window and brightness system controls have source-level postcondition checks. Desktop typing/hotkey approvals are bound to the exact foreground title, HWND and PID.
- Earlier user-reported local checks covered Python compilation, voice unit tests, `pip check` and Faster-Whisper GPU inference on the HP Victus RTX 4050. The December 2 `aites5` archive is older than the current branch; its earlier global-Python `cryptography` error was not evidence of a missing package in that archive's `.venv`. The latest branch now maps plain “open settings” to Windows Settings and “open VICE settings” to the internal VICE settings drawer; target-PC verification remains pending.
- Still pending: actual Windows app launch/window postconditions, wake-word detection accuracy, microphone disconnect/recovery, VAD tuning in room noise, voice playback/interruption, multilingual acceptance and live app inventory checks for WhatsApp/EA SPORTS FC 26.

### Actions, privacy and security foundations

- Risk-based permission checks and PolicyBroker approval for state-changing, external, browser and desktop-input actions.
- Direct public-page retrieval pins connections to validated numeric IPs. Playwright browser automation now uses a loopback HTTP/CONNECT proxy that revalidates DNS and connects to numeric public IPs; it blocks request bodies/mutating methods and disables QUIC/non-proxied WebRTC UDP. New proxy tests cover HTTP forwarding, HTTPS CONNECT tunnelling, private-address rejection, ambiguous request framing and Playwright proxy configuration.
- App discovery and launch proposals; bounded file, browser, window and Windows-system operations.
- Emergency Stop, task history and conservative recovery foundations. The Quick Tools menu includes a read-only Permissions & Safety view with pending approval metadata; approval prompts explain operation-specific risk.
- Optional SQLCipher database encryption, DPAPI-backed key storage, encrypted backup/restore and staged key rotation. Database encryption remains OFF by default.
- Privacy inventory/deletion foundations, bounded audit review, dependency lock/audit/SBOM pipeline and package exclusions for runtime data and credentials. Explicit local memories can be edited and recategorized; saved workflow definitions support 1–5 allowlisted steps, manual/one-time/interval schedules, and foreground due-workflow approval. An opt-in Windows worker can queue due approvals while the main window is closed; it uses a single-instance mutex, sends only a generic count notification, and never executes workflow actions. Saved workflow run creation and scheduled-approval consumption now occur in one DB transaction; task execution stops if its durable run record cannot be created. Document summaries validate source anchors extracted from PDF/DOCX/XLSX/text inputs.

These controls have automated coverage, but they are not a substitute for an independent security review or target-device acceptance.

### Android companion

- Kotlin/Compose companion with authenticated pairing foundations, TLS pinning, Android Keystore token protection, HMAC signing and replay protection.
- Authenticated PC chat, app discovery/approved launch, emergency stop/resume, reports and bounded file-transfer foundations.
- Android debug build and JVM unit tests passed after adding Google's Maven Central mirror fallback. The earlier HTTP 429 and stale package-version assertion were corrected and verified by fresh runs #708 and #709.
- Physical phone pairing, transfer, notification and lifecycle acceptance remains pending. Advanced phone-side voice, camera, notification forwarding and cross-device memory/settings sync are not complete.

## Automated verification evidence

The latest previously verified full matrix is run [#883](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47676528537), which passed **13/13 jobs** on `bc16e92219cc4fd8761e73548aaf61a802942d0a`. Current branch HEAD `5811f7dfa6d7dcb3ea145edf3d4c862099de4019` includes atomic workflow-run/approval handling and new regression tests; push/PR runs [#890](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47677610714) and [#891](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47677615955) were queued when this document was refreshed and must complete before the current HEAD is called green. The matrix includes Linux/Windows Python 3.11–3.14, Windows SQLCipher/DPAPI/ACL, Android debug build, Linux/Windows dependency audits and SBOMs, and Windows clean-install/package smoke. The PR run produced the [Phase 1 source + Android debug APK package](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47651166900/artifacts/15988377656). The latest code changes additionally include exact-window-bound desktop-input approvals, risk-specific permission explanations and a status view, workflow result evidence, local-document citation anchors, editable memory records, window/brightness postcondition checks, validated Steam game discovery, and persisted approval-gated scheduled workflow definitions. The CI package gate also exercised the Windows installer in a disposable runner directory. The current development branch is tracked by [PR #15](https://github.com/moinoddinshaikh13-alt/VICE-AI/pull/15), which remains open and unmerged. Automated CI still does not validate the user's GUI layout, microphone/speaker hardware, local Ollama model quality, Android physical-device behavior or the user's live database.

## What is not complete

- Target Windows 11 GUI/runtime acceptance for chat lifecycle, long transcripts, responsive layout, mouse-wheel scrolling, app discovery/launch and system controls. The current branch does not contain a dedicated File Management Settings page; see the user-reported bug register.
- Confirm the explicit destination convention on-device: “open settings” opens Windows Settings; “open VICE settings” opens VICE's internal settings drawer.
- Phase 2/3 acceptance with the user's actual Ollama models, GPU/VRAM, microphone, speakers, Vosk and selected TTS voices.
- Residual browser DNS-rebinding/TOCTOU review, LAN/firewall review, retention/deletion review and independent security assessment.
- Complete self-control across all panels/settings and operation-specific postcondition evidence for every adapter. Background due-queueing while the main window is closed is implemented as an opt-in worker, but it requires target-Windows startup/shutdown, sleep/resume and crash-recovery acceptance; it does not execute actions.
- Semantic/vector memory and complete deletion lifecycle; citation-backed multi-source web research, local knowledge base and RAG. Current source citations validate local document anchors only.
- The opt-in background scheduler worker now survives main-window closure to queue due approvals, but it never executes actions. System tray/minimize-to-tray, worker crash/shutdown lifecycle, sleep/resume acceptance and broader background operation remain incomplete.
- Physical Android acceptance and optional broader companion features.
- Electron conversion. The audited desktop UI remains Tkinter; Electron is not part of this test package.
- Polished Windows installer with upgrade/repair/rollback/uninstall and signed release artifacts.
- Final end-to-end reliability/release acceptance.

Do not interpret unchecked items as implemented. Do not declare a phase complete until its implementation, automated tests and applicable target-device/security acceptance evidence are recorded.

## Test-package safety notes

- Use a fresh test profile or a backup of any existing VICE data before testing.
- Keep database encryption disabled for this acceptance session unless a separate supervised migration test has been explicitly planned.
- Do not use the development build with sensitive accounts or confidential data before the independent security review.
- Do not overwrite or delete an existing VICE database during setup. Follow the installation and recovery guidance in the packaged documentation.
