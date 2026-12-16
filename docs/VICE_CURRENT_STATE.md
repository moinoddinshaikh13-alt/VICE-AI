# Latest verified checkpoint — 16 December 2026

> This checkpoint separates the current branch tip from the latest fully validated source commit. Documentation-only checklist updates may be newer than the tested source; do not describe them as independently CI-tested.

- Repository: `moinoddinshaikh13-alt/VICE-AI`
- Active branch: `vice-v1-latest-ui-upload`
- Branch tip before this current-state documentation refresh: `e17b643369bd4bf792dc8a4886b09c974b82b5f7` (validated source HEAD).
- Latest fully validated source HEAD: `e17b643369bd4bf792dc8a4886b09c974b82b5f7` (CI #912).
- Main: `37ee16a5504980701c19fa7d67ed0abb293739c6` (unchanged; no merge).
- CI [run #912](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49747083183): successful on the exact validated source HEAD above.
- Windows Python 3.12 / PySide6 contract: compile, supplied-workspace import smoke, targeted navigation/backend contracts, full repository regression suite, release ZIP packaging and artifact upload all passed.
- Package artifact: [VICE-AI-v10-UI](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49747083183/artifacts/16974603230), 962,458 bytes; SHA-256 `89a076d5c9a122ff68d554e2e5de66ce50c5dbe0bf0406d66e9737870d89883a`.
- P31: explicit “What is/are … status/usage?” system report questions now bypass the educational-question guard; regression tests and CI #912 passed. Physical Windows/provider acceptance remains.
- P32: bounded prior task-plan state is supplied to the planner as untrusted follow-up context only; regression tests and CI #899 passed. It does not grant approval or authorize replay.
- P17: named-window actions remain confirmation-required; correction and regression tests passed CI #899. Physical Windows approval-flow acceptance remains open.
- P25: supplied-backend reason codes are aligned with the central failure catalogue and passed CI #899. Legacy/rollback UI parity and deliberate operation-specific refusals remain open.
- Study Mode and Study Focus Timer remain in scope; GFG/class-automation functionality is not being reintroduced.
- Remaining work includes the source-level P1–P58 audit and fixes, workspace-routed command parity, historical documentation reconciliation, and real Windows 11 / physical-device acceptance. The checklist was refreshed after CI #899; no claim is made that all partial items are fixed.
- CI does not certify physical Windows GUI behavior, microphones/headsets/speakers, GPU/VRAM, local Ollama/TTS quality, Android hardware, or independent security review.

## Historical checkpoints (superseded)

# Historical checkpoint — 15 December 2026 (superseded)

> This checkpoint supersedes older branch/version descriptions below. Historical notes are retained for traceability, but the active source of truth is the approved v10 UI branch listed here.

- Repository: `moinoddinshaikh13-alt/VICE-AI`
- Active branch: `vice-v1-latest-ui-upload`
- Validated HEAD: `a17d45c00d4b62c137d1276d5f4c19747a4f93dc`
- Main: `37ee16a5504980701c19fa7d67ed0abb293739c6` (unchanged; no merge performed)
- CI run: [#251](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49418505163) — successful; Python 3.12 compile/import checks, 340 targeted contracts, 1,088 full regression tests and source ZIP packaging passed.
- Latest tested artifact: [VICE-AI-v10-UI ZIP](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49418505163/artifacts/16822316322), 949,955 bytes, SHA-256 `07ae354c76d6e54d55cd4c92c1494ac3fd6d4162f52fc262eb26672332540956`, expires 28 December 2026.

The approved PySide6 VICE v10 supplied UI is the normal desktop interface. Browser and Document workspaces are connected to existing services and policy controls. The Browser workspace now supports approved navigation/history, safe inspection and interaction, opt-in persistent profile storage and explicit profile deletion. Document analysis supports bounded multi-segment analysis, source-anchor validation, cancellation and explicit extraction-limit warnings.

The working branch also contains shared Chat/Voice preference routing and allowlisted Windows media controls. Their automated contracts pass, but real playback, local Ollama/TTS behavior, browser sessions and sleep/wake behavior still require target-Windows acceptance.

Open work remains: UI-thread performance (vitals/apps/models/diagnostics), full feature parity, a genuinely shared global cancellation boundary, browser SSRF/DNS review and release/documentation reconciliation. Connectors are explicitly deferred; Android APK work is excluded.
 
# VICE current development state

Last updated: 2026-12-10 (validated source HEAD `668287f7`; PR #15 remains open/draft; latest full CI run #1386 passed 13/13)
Version: 0.85.0-dev
Development branch: `feature/phase1-8-integrated-completion`

## What this snapshot contains

VICE is a local-first Windows desktop assistant built around a Python/Tkinter desktop UI, local Ollama chat, SQLite conversation history, explicit action approvals and an optional Kotlin/Jetpack Compose Android companion. This is a supervised development/test snapshot, not a stable release and not a claim that every roadmap phase is complete.

The canonical scope and remaining-work checklist is [VICE_MASTER_ROADMAP.md](VICE_MASTER_ROADMAP.md). The detailed Phase 2/3 device procedure is [PHASE2_3_ACCEPTANCE.md](PHASE2_3_ACCEPTANCE.md).

### Desktop, chat and conversation handling

- Local Ollama chat with streamed responses and Quick / Auto / Think routing.
- Bounded recent conversation context that preserves message chronology. Optional `/summary on|off|status|show|edit <text>|clear` enables incremental local-model summaries of older messages while recent messages remain verbatim. Summaries persist per chat in the local database, are bounded and filtered for common credential patterns, and are validated against a digest of the covered transcript prefix. Manual edits are preserved; `/summary clear`, chat deletion and privacy chat-data deletion remove saved summaries. Database encryption follows the existing database setting and remains OFF by default.
- Chat creation, distinct display labels for empty chats, checked deletion, active-chat fallback and sidebar resynchronization.
- Transcript sizing for long wrapped messages and protection against stale chat selection while a response is active.
- Dedicated Applications workspace with discovery, filtering and explicit approval-gated launching. Inventory combines Start Menu shortcuts, registered packaged apps, filtered uninstall-registry entries with validated executable targets and validated local Steam libraries; obvious installer/uninstaller/repair/updater labels are excluded, results are cached and warmed in the background. Windows Settings, Recycle Bin and common shell locations have explicit launch targets. App discovery breadth still needs acceptance against the user's actual installed applications.
- Live CPU/GPU/RAM/VRAM/network telemetry with one-second UI refresh; system, storage, battery, process and network reports.
- Application inventory now rejects non-executable registry targets and obvious installer/updater/uninstaller labels. FC 26 matching cannot select an uninstaller entry. Explorer ShellExecute launches handle absolute `explorer.exe` paths and are truthfully reported as unverified when no process handle is available.
- Voice Core, Chats, Applications, settings and utility workflows remain within the existing desktop application.

### Voice

- Qwen3-ASR 0.6B, Parakeet TDT 0.6B v3 and Faster-Whisper are integrated into the local ASR router. Auto mode prefers Qwen when its isolated Python 3.12 runtime/model are installed, attempts Parakeet only for a known supported language on platforms where enabled, and uses Faster-Whisper as the multilingual fallback. Windows Auto currently skips Parakeet pending target-device decode acceptance because an upstream sherpa-onnx issue reports empty NeMo-TDT output on Windows; explicit Parakeet selection remains available for controlled testing. Vosk is wake-word compatibility only and is rejected for full-sentence transcription.
- Sherpa-ONNX open-vocabulary keyword spotting is the primary wake-word engine when its local model is installed; Vosk is retained as a compatibility fallback. Wake-word listening is opt-in. The listener reports ACTIVE only after capture opens and retries after endpoint changes or device loss.
- Windows default-microphone mode now queries the actual Core Audio capture endpoint through `IMMDeviceEnumerator.GetDefaultAudioEndpoint`, preferring `eConsole` for voice commands and falling back to `eCommunications`. The endpoint's stable ID (when exposed) or ordinary IMMDevice endpoint ID is resolved before stream creation.
- PortAudio/WASAPI mapping prefers exact endpoint-ID equality through `PaWasapi_GetIMMDevice`. The returned COM pointer is borrowed from PortAudio; VICE takes and releases a temporary reference while reading `IMMDevice.GetId`. If the PortAudio build does not export that extension, VICE permits only a unique WASAPI friendly-name match and rejects ambiguity. MME/WDM aliases are not accepted as a substitute for a Core Audio endpoint.
- Wake-word and push-to-talk share the same input resolver. Push-to-talk listens for Core Audio endpoint notifications and reopens capture if Windows changes the default device during an utterance. A selected explicit microphone remains selected; Windows-default mode follows the new default endpoint.
- Faster-Whisper model caching, configurable ASR language/prompt, Windows NVIDIA CUDA DLL discovery, CUDA-to-CPU fallback, isolated Qwen worker/model installation, Parakeet ONNX installation, engine selection and ASR readiness diagnostics are implemented in source. Qwen readiness now checks the pinned processor/tokenizer/chat-template/model assets rather than only config/weights. New deterministic ASR routing tests have been added and the latest full CI run #1359 passed 13/13 jobs with 687 tests per regression suite. Physical target-device acceptance is still required before treating the voice integration as fully validated. English/Hindi/Hinglish benchmarking and model-memory arbitration with Ollama remain outstanding. Silero VAD is integrated through Sherpa-ONNX with adaptive RMS fallback; its acoustic performance still needs target-device acceptance.
- Local queued speech output, Stop Speech, Piper voice catalogue/selection and Windows TTS fallback are preserved. No TTS replacement is part of this voice-input change.
- The current DICTATE action copies the recognized transcript verbatim to the clipboard. A complete global hotkey, focused-app context engine, style-aware cleanup and automatic text insertion are not yet complete.
- Python 3.12 remains the recommended Windows environment for the tested CUDA/DLL path. Other supported environments may use CPU fallback when compatible dependencies are available.
- Still pending: physical HP Victus tests for default endpoint switching, headset disconnect/reconnect, wake-word false accepts/misses, English/Hindi/Hinglish recognition, TTS playback/interruption, long-duration listening and latency while Ollama is running. The `VoiceLifecycle` class is currently a scaffold instantiated by the UI but its transitions are not wired through the live voice pipeline; continuous streaming and barge-in remain incomplete.
### Actions, privacy and security foundations

- Risk-based permission checks and PolicyBroker approval for state-changing, external, browser and desktop-input actions.
- Direct public-page retrieval pins connections to validated numeric IPs. Playwright browser automation now uses a loopback HTTP/CONNECT proxy that revalidates DNS and connects to numeric public IPs; it blocks request bodies/mutating methods and disables QUIC/non-proxied WebRTC UDP. New proxy tests cover HTTP forwarding, HTTPS CONNECT tunnelling, private-address rejection, ambiguous request framing and Playwright proxy configuration.
- App discovery and launch proposals; bounded file, browser, window and Windows-system operations.
- Emergency Stop, task history and conservative recovery foundations. The Quick Tools menu includes a read-only Permissions & Safety view with pending approval metadata; approval prompts explain operation-specific risk.
- Optional SQLCipher database encryption, DPAPI-backed key storage, encrypted backup/restore and staged key rotation. Database encryption remains OFF by default.
- Privacy inventory/deletion foundations, bounded audit review, dependency lock/audit/SBOM pipeline and package exclusions for runtime data and credentials. Explicit local memories can be edited and recategorized; saved workflow definitions support 1–5 allowlisted steps, manual/one-time/interval schedules, and foreground due-workflow approval. An opt-in Windows worker can queue due approvals while the main window is closed; it uses a single-instance mutex, sends only a generic count notification, and never executes workflow actions. Saved workflow run creation and scheduled-approval consumption now occur in one DB transaction; task execution stops if its durable run record cannot be created or if proposed-step/result history cannot be persisted. Document summaries validate source anchors extracted from PDF/DOCX/XLSX/text inputs.

These controls have automated coverage, but they are not a substitute for an independent security review or target-device acceptance.

### Android companion

- Kotlin/Compose companion with authenticated pairing foundations, TLS pinning, Android Keystore token protection, HMAC signing and replay protection.
- Authenticated PC chat, app discovery/approved launch, emergency stop/resume, reports and bounded file-transfer foundations.
- Android debug build and JVM unit tests passed after adding Google's Maven Central mirror fallback. The earlier HTTP 429 and stale package-version assertion were corrected and verified by fresh runs #708 and #709.
- Physical phone pairing, transfer, notification and lifecycle acceptance remains pending. Advanced phone-side voice, camera, notification forwarding and cross-device memory/settings sync are not complete.

## Automated verification evidence

- Latest full PR validation: [run #1386](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/48553408710), **13/13 jobs passed** on source HEAD `668287f7`.
- Linux Python 3.11–3.14 and Windows Python 3.11–3.14 security jobs passed **702 tests each**; Windows Python 3.14 core compatibility passed.
- Windows clean-install/package smoke passed **702 tests** and verified installed application/config imports plus Sherpa-ONNX/Pycaw voice runtime imports; Qwen3-ASR and Parakeet readiness checks passed.
- Android debug build/JVM tests, Linux and Windows dependency audits, and SBOM generation passed. Four artifacts were produced: Windows/Linux dependency evidence, Android debug APK, and Phase 1 test package with checksum.
- The workflow uses one PR validation matrix per source-branch update, Node 24-compatible checkout/setup-python/artifact/Java/Android/Gradle actions, a `contents: read` token, basic Gradle caching and a `paths-ignore` filter for PRs whose aggregate diff is documentation-only; documentation commits in this mixed code PR can still retrigger CI. Python 3.12+ tar extraction explicitly uses the `data` filter; Python 3.11 retains a compatible manually validated path.
- CI does not validate the user's physical microphone, headset, speaker, GPU/VRAM behavior, local Ollama model quality or Android phone. PR #15 remains open, draft and unmerged. Main remains untouched; the feature branch is still two commits behind main and must not be merged/rebased without review.

## What is not complete

- Target Windows 11 GUI/runtime acceptance for chat lifecycle, long transcripts, responsive layout, mouse-wheel scrolling, app discovery/launch and system controls. The current branch does not contain a dedicated File Management Settings page; see the user-reported bug register.
- Confirm the explicit destination convention on-device: “open settings” opens Windows Settings; “open VICE settings” opens VICE's internal settings drawer.
- Canonical Phase 2/3 acceptance: conversational follow-ups/long-history behavior and Quick/Think/Auto routing with the user's actual Ollama models, GPU/VRAM and latency. These are separate from Phase 4 physical voice acceptance with microphone, speakers, wake word, ASR and selected TTS voices.
- Residual browser DNS-rebinding/TOCTOU review, LAN/firewall review, retention/deletion review and independent security assessment.
- Complete self-control across all panels/settings and operation-specific postcondition evidence for every adapter. Background due-queueing while the main window is closed is implemented as an opt-in worker, but it requires target-Windows startup/shutdown, sleep/resume and crash-recovery acceptance; it does not execute actions.
- Semantic/vector memory and complete deletion lifecycle; citation-backed multi-source web research, local knowledge base and RAG. Current source citations validate local document anchors only.
- Physical Android acceptance and optional broader companion features.
- Electron conversion remains a separate, not-yet-implemented requirement; the desktop UI remains Tkinter.
- Background operation is partial: an opt-in Windows due-workflow worker and autostart foundations exist, but full system-tray/always-on lifecycle and target-device acceptance remain.
- Windows installation/packaging is automated and CI-clean; polished upgrade/repair/rollback/uninstall behavior and signed release artifacts remain.
- Final end-to-end reliability/release acceptance.

Do not interpret unchecked items as implemented. Do not declare a phase complete until its implementation, automated tests and applicable target-device/security acceptance evidence are recorded.

## Test-package safety notes

- Use a fresh test profile or a backup of any existing VICE data before testing.
- Keep database encryption disabled for this acceptance session unless a separate supervised migration test has been explicitly planned.
- Do not use the development build with sensitive accounts or confidential data before the independent security review.
- Do not overwrite or delete an existing VICE database during setup. Follow the installation and recovery guidance in the packaged documentation.
