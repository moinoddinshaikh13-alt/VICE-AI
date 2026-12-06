# VICE current development state

Last updated: 2026-12-06
Version: 0.85.0-dev
Development branch: `feature/phase1-8-integrated-completion`

## What this snapshot contains

VICE is a local-first Windows desktop assistant built around a Python/Tkinter desktop UI, local Ollama chat, SQLite conversation history, explicit action approvals and an optional Kotlin/Jetpack Compose Android companion. This is a supervised development/test snapshot, not a stable release and not a claim that every roadmap phase is complete.

The canonical scope and remaining-work checklist is [VICE_MASTER_ROADMAP.md](VICE_MASTER_ROADMAP.md). The detailed Phase 2/3 device procedure is [PHASE2_3_ACCEPTANCE.md](PHASE2_3_ACCEPTANCE.md).

### Desktop, chat and conversation handling

- Local Ollama chat with streamed responses and Quick / Auto / Think routing.
- Bounded recent conversation context that preserves message chronology.
- Chat creation, distinct display labels for empty chats, checked deletion, active-chat fallback and sidebar resynchronization.
- Transcript sizing for long wrapped messages and protection against stale chat selection while a response is active.
- Dedicated Applications workspace with discovery, filtering and explicit approval-gated launching.
- Live CPU/GPU/RAM/VRAM/network telemetry with one-second UI refresh; system, storage, battery, process and network reports.
- Voice Core, Chats, Applications, settings and utility workflows remain within the existing desktop application.

### Voice

- Faster-Whisper is now the preferred local push-to-talk recognizer (multilingual small model); Vosk remains the speech-input fallback and the opt-in wake-word engine.
- Faster-Whisper model caching, configurable language/prompt, Windows NVIDIA CUDA DLL discovery, CUDA-to-CPU fallback and separate readiness diagnostics are implemented.
- The Vosk wake-word listener checks partial as well as final hypotheses. It remains opt-in and depends on the installed Vosk model and microphone.
- Local queued speech output, Stop Speech, Piper voice catalogue/selection and Windows TTS fallback are preserved; this upgrade does not change TTS or voice selection.
- Python 3.12 is the recommended Windows environment for the tested CUDA/DLL path. Other supported environments may use CPU fallback when compatible dependencies are available.
- The exact-name Notepad launch route now resolves a single explicit app name against the local inventory before model classification; normal PolicyBroker approval remains in force.
- Spawned application processes now receive a bounded startup-window survival check. A process that exits during the window is reported as not surviving startup; Windows shortcut launches through ShellExecute return an explicit unverified result when no process handle is available. Five regression tests cover the helper.
- User-reported target-PC checks: Python compilation, voice unit tests and `pip check` passed; VICE launched after the runtime config's UTF-8 BOM was removed. Faster-Whisper GPU inference was exercised on the HP Victus RTX 4050. A live “open settings” command was interpreted as an `open_app: settings` proposal but did not verify a successful launch.
- Still pending: end-to-end Notepad launch verification, clarify “open settings” between VICE Settings and Windows Settings, wake-word accuracy, microphone disconnect/recovery, voice playback/interruption and multilingual acceptance.

### Actions, privacy and security foundations

- Risk-based permission checks and PolicyBroker approval for state-changing, external, browser and desktop-input actions.
- Direct public-page retrieval pins connections to validated numeric IPs. Playwright browser automation now uses a loopback HTTP/CONNECT proxy that revalidates DNS and connects to numeric public IPs; it blocks request bodies/mutating methods and disables QUIC/non-proxied WebRTC UDP. New proxy tests cover HTTP forwarding, HTTPS CONNECT tunnelling, private-address rejection, ambiguous request framing and Playwright proxy configuration.
- App discovery and launch proposals; bounded file, browser, window and Windows-system operations.
- Emergency Stop, task history and conservative recovery foundations.
- Optional SQLCipher database encryption, DPAPI-backed key storage, encrypted backup/restore and staged key rotation. Database encryption remains OFF by default.
- Privacy inventory/deletion foundations, bounded audit review, dependency lock/audit/SBOM pipeline and package exclusions for runtime data and credentials.

These controls have automated coverage, but they are not a substitute for an independent security review or target-device acceptance.

### Android companion

- Kotlin/Compose companion with authenticated pairing foundations, TLS pinning, Android Keystore token protection, HMAC signing and replay protection.
- Authenticated PC chat, app discovery/approved launch, emergency stop/resume, reports and bounded file-transfer foundations.
- Android debug build and JVM unit tests passed after adding Google's Maven Central mirror fallback. The earlier HTTP 429 and stale package-version assertion were corrected and verified by fresh runs #708 and #709.
- Physical phone pairing, transfer, notification and lifecycle acceptance remains pending. Advanced phone-side voice, camera, notification forwarding and cross-device memory/settings sync are not complete.

## Automated verification evidence

The latest fully successful baseline validations are [PR run #709](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46868766358) and [push run #708](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46868755121), both on commit `fce71164ddeb9f2b761dbd518834696924ea9b77`; **both passed all 13/13 jobs**. The PR run generated the [Phase 1 package and checksum](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46868766358/artifacts/15596643736). Its clean-install/package job ran 435 regression tests, exercised the installer in a disposable Windows runner directory, and uploaded the archive plus SHA-256 sidecar.

The Playwright DNS-pinned proxy was added at source commit `b14f259d3db9cb4638f90f74376f91cbfc41c3c0`; both [push run #733](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46871311675) and [PR run #734](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46871324066) completed successfully with **13/13 jobs passed each**. The later Windows UI/app-launch and Faster-Whisper/Vosk integration was committed as `ec9cb933715ff4fad30b49d8a27019e5265dbd6d`; [push run #735](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47590604141) passed **13/13 jobs**. The current development branch and its latest documentation/source state are tracked by [PR #15](https://github.com/moinoddinshaikh13-alt/VICE-AI/pull/15); the latest integrated source commit is `ec9cb933715ff4fad30b49d8a27019e5265dbd6d`. Automated CI still does not validate the user's GUI layout, microphone/speaker hardware, local Ollama model quality, Android physical-device behavior or the user's live database.

## What is not complete

- Target Windows 11 GUI/runtime acceptance for chat lifecycle, long transcripts, responsive layout, app discovery/launch and system controls.
- Resolve the remaining natural-language ambiguity where “open settings” can be interpreted as a Windows app launch instead of VICE's internal Settings panel; VICE should clarify before choosing either destination.
- Phase 2/3 acceptance with the user's actual Ollama models, GPU/VRAM, microphone, speakers, Vosk and selected TTS voices.
- Residual browser DNS-rebinding/TOCTOU review, LAN/firewall review, retention/deletion review and independent security assessment.
- Full self-control/status dashboard, operation-specific postcondition evidence and durable multi-step workflow execution.
- Semantic/vector memory and complete deletion lifecycle; citation-backed research, local knowledge base and RAG.
- Complete background scheduler, system tray and crash/shutdown lifecycle.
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
