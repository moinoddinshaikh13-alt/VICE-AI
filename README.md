# VICE AI — Windows Assistant + Android Companion Foundation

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

## Current development snapshot — 0.85.0-dev

VICE includes local Ollama chat, Quick/Auto/Think routing, the supplied PySide6 desktop workspace, approval-gated Windows actions, file/browser workflows, voice foundations, GFG scheduled-class workflows, reminders, an optional Android companion and local data/security foundations. The supplied replacement UI is the default interface on `vice-v1-latest-ui-upload`; the legacy interfaces remain available for diagnostics. The GitHub Actions run attached to a ZIP is the source of truth for that package's automated validation. Database encryption remains OFF by default.

This is a supervised development/test snapshot, not a stable production release and not a claim that all roadmap phases are complete. Physical Windows GUI/hardware acceptance, Phase 2/3 model and voice acceptance, physical Android acceptance, residual security review and several roadmap capabilities remain open. See `docs/VICE_CURRENT_STATE.md`, `docs/VICE_MASTER_ROADMAP.md`, `docs/USER_REPORTED_BUG_REGISTER_2026-12-06.md`, `docs/PHASE1_TEST_READINESS.md` and `docs/PHASE2_3_ACCEPTANCE.md`.


This repository is a **safe, runnable foundation**, not a claim that the entire long-term vision is finished.
It includes a Windows desktop chat app for a local Ollama model, SQLite conversation history, a small allowlisted action set with one-action-at-a-time approval, an emergency stop, tests, and an Android Compose companion pairing app.

## Requirements
- Windows 10/11 (Windows 11 recommended)
- Python 3.11–3.14 (the supplied PySide6 desktop launcher does not require Tcl/Tk)
- Ollama installed separately
- A model pulled in Ollama (the configured default is `qwen3:4b`)
- Android Studio, Android SDK Platform 35 and JDK 17 if you want to build the Android companion app

## Windows quick start
1. Extract the ZIP to a normal folder, e.g. `C:\VICE_AI`.
2. Install a supported Python version from 3.11 through 3.14 and enable the Python launcher (`py`). The supplied PySide6 desktop runtime does not require Tcl/Tk.
3. Install Ollama and ensure it is running. Pull the model configured in `config.json` when prompted, or run `setup_model.bat` later.
4. Double-click `install_and_run.bat`. It prepares/reuses the shared Python environment, installs the PySide6 desktop requirements, creates `config.json` from `config.example.json` only if needed, checks the configured Ollama model and starts the supplied VICE workspace.

**Shared dependency environment:** When VICE is stored in a parent folder containing both `VICE-Current` and `Old-Releases`, versioned Python environments are stored inside that parent at `Shared-Dependencies\\python-environments`. Current and older release folders automatically find and reuse this same cache. Each release gets a small `.venv` directory junction pointing to the matching shared environment. When the Python interpreter and runtime dependency manifests are unchanged, later releases reuse the existing environment instead of downloading all core packages again. A dependency change or Python-version change creates a separate environment; previous environments are retained so older VICE folders keep working. For installations outside this folder layout, VICE continues to use `%LOCALAPPDATA%\ViceAI\\python-environments`. Existing real per-folder `.venv` installations are preserved. Optional features such as offline voice or browser support may still require their own setup scripts.

The installer validates the supplied UI and its VICE backend adapters before starting `launch_vice.py`. It does not silently switch away from an explicitly selected `VICE_PYTHON_VERSION`. If dependency installation fails, read `docs/TROUBLESHOOTING.md`.

## Optional offline voice
- Run `setup_voice_model.bat` after installing VICE. It installs Faster-Whisper and the optional Core Audio/Sherpa-ONNX packages, prepares the local Sherpa keyword model and pinned Silero VAD model, and downloads the small English Vosk model only as a wake-word compatibility fallback. To opt into Qwen3-ASR and Parakeet, run `setup_asr_models.bat`; their models and Qwen's isolated Python 3.12 environment are cached under `%LOCALAPPDATA%\ViceAI` and are not redownloaded for each VICE source update.
- Push-to-talk and DICTATE share the same local ASR router. Auto mode tries Qwen3-ASR first when its optional isolated runtime/model are installed, then uses Parakeet for a known supported language on platforms where its Auto route is enabled, and finally falls back to Faster-Whisper. On Windows, Auto deliberately skips Parakeet until its NeMo-TDT decoder passes target-device acceptance; explicit Parakeet selection remains available for testing. Hindi is routed to Qwen when installed and otherwise to Faster-Whisper; Parakeet is never selected for Hindi. Vosk is not used for full-sentence transcription. Faster-Whisper small remains the always-available multilingual fallback. Capture uses Sherpa-ONNX Silero VAD when its pinned ONNX model is installed, with a 300 ms pre-roll, RMS speech-start guard, configurable silence boundary (0.85 seconds by default), 30-second maximum and initial-speech timeout. Adaptive RMS remains the fallback if the neural model/runtime is unavailable. Faster-Whisper tries CUDA first and falls back to CPU if GPU initialization or inference fails.
- Sherpa-ONNX open-vocabulary keyword spotting is the primary local wake-word engine; Vosk is retained as a compatibility fallback. Windows default-microphone mode queries Core Audio (`eCapture`, console role then communications fallback), then matches the IMMDevice endpoint ID to a WASAPI capture device through PortAudio's `PaWasapi_GetIMMDevice` extension when exported. Older PortAudio builds use a unique WASAPI friendly-name match; ambiguous devices fail closed. Wake-word and push-to-talk use the shared resolver and reopen capture after endpoint-change notifications. Wake-word listening remains OFF by default.
- Voice Settings provides Auto, Qwen3-ASR, Parakeet TDT v3 and Faster-Whisper engine choices plus language selection. Qwen3-ASR uses a separate Python 3.12/Transformers environment to avoid changing VICE's shared runtime; Parakeet uses the installed Sherpa-ONNX runtime and an int8 ONNX model. Engine routing is implemented with regression tests. After model installation, run `python scripts/voice_acceptance.py` to benchmark identical microphone audio across providers; pass `--reference` for WER/CER scoring and `--include-parakeet` for an English-only Parakeet test. The JSON report is saved under `%LOCALAPPDATA%\\ViceAI\\diagnostics`; raw audio is not saved unless `--save-audio` is supplied. CI and HP Victus hardware acceptance must still pass before claiming target-device readiness. DICTATE copies the transcript verbatim to the clipboard; global hotkey dictation, focused-app context, formatting/cleanup and automatic text insertion remain outstanding.
- Local TTS is unchanged: Piper remains available when installed, with Windows TTS fallback. Use **Listen** for push-to-talk, **Speak reply** for queued speech, and **Stop speech** to interrupt playback. See [VOICE_RECOGNITION.md](docs/VOICE_RECOGNITION.md) for configuration and acceptance details.

## What works in this build
- Local chat through Ollama's loopback API (`127.0.0.1` only).
- Conversation persistence in SQLite.
- Configurable model name and system prompt.
- Application discovery combines Start Menu shortcuts, registered Windows packaged apps and installed-program registry entries with valid executable paths; it is cached and warmed in the background. Windows Settings, Recycle Bin and common system locations have explicit launch targets. Fuzzy matching is bounded to known inventory names. PDF/DOCX extraction, optional XLSX extraction, bounded file management, isolated Playwright browser workflows, optional Windows keyboard controls, and the Android local companion are included.

You can make supported requests in ordinary language: “open Notepad”, “find my resume PDF”, “summarize this document”, “create a Reports folder”, “rename this file”, “search Google for Python tutorials”, or “find the contact page on this website”. VICE uses the local Ollama model for multi-step task interpretation; clear single-application launches can be resolved directly against the local inventory. File changes, desktop input, browser interactions, ambiguous actions and unknown operations remain subject to the existing approval policy. The model cannot execute tools directly.

Explicit commands remain available: `/help`, `/apps`, `/open <app>`, `/plan <steps>`, `/find <filename fragment>`, `/read <path>`, `/summarize <path>`, `/copy <source> | <destination>`, `/move <source> | <destination>`, `/readweb <https://url>`.
- The `/open` operation requires a fresh confirmation for that exact application.
- File search is read-only and limited to configured search roots.
- Approved reading of supported text/PDF/DOCX files and optional XLSX workbooks (maximum 10 MB source size) inside configured roots.
- `/summarize <path>` summarizes an approved supported document using local Ollama (up to 30,000 characters sent).
- Approved copy and move operations inside configured roots; destination must exist and overwrite is refused.
- Emergency stop blocks new actions until manually resumed.
- Short-lived (60-second), single-use approvals bound to exact action parameters.
- Conservative `/plan` command for sequential allowlisted application launches; every step requires separate approval.
- Audit events for proposed, approved, rejected, completed and failed actions.
- Unit tests for policy/approval primitives.

## GeeksforGeeks scheduled classes, attendance and lecture notes

Run `setup_gfg.bat` once from the VICE folder. It installs the pinned GFG browser, notification, loopback and PDF dependencies and VICE's isolated Chromium runtime. For lecture notes, separately install/download a supported local ASR model with `setup_asr_models.bat`; model weights are not included in the source package.

In the PySide6 workspace, open **GFG Classes** and:

1. Save the exact course, class title and timezone-aware start time.
2. Enable **Windows WakeToRun** only if your device's sleep/hibernate settings support wake timers.
3. Use **Prepare GFG sign-in**, sign in manually in VICE's separate browser profile, then select **Verify sign-in**. Close the browser to release the profile before unattended attendance.
4. Enable **Automatic attendance** only after confirming that automated attendance is permitted by your course/platform terms. VICE rechecks the exact course, class title, date and time, verifies privacy protections, performs one Join attempt and requires independent joined-state evidence. An uncertain Join is never blindly repeated.
5. Enable **Lecture audio notes** separately only when provider permission is confirmed and the selected local ASR model is ready. This captures the selected Windows output device through loopback, not the microphone; other audio playing on that output may also be captured. Chunks are bounded in memory and a complete recording is not retained.

The GFG workflow blocks camera, microphone and screen-capture APIs, checks these protections before and after joining, monitors the session every 30–60 seconds, and stops for user attention when verification or bounded recovery fails. It does not answer polls or quizzes. If audio notes are not enabled, VICE can still produce a session report, but it cannot create a lecture transcript.

WakeToRun uses the current Windows user's interactive token at least privilege. It cannot power on a fully shut-down PC; Windows wake timers, firmware, Modern Standby/S3 support, power policy and the signed-in user session affect whether a sleeping/hibernating PC can wake. The screen may remain off after Windows wakes. VICE does not silently change system-wide power settings. Automatic attendance and audio notes remain separate opt-ins.

## Important limitations
- VICE 0.85.0-dev is a supervised development/test snapshot. Its automated CI gate (Linux/Windows Python, real Windows SQLCipher/DPAPI/ACL, Android Gradle, both dependency audits/SBOMs, clean installer smoke and package verification) has passed. Physical target-PC/Android acceptance and independent security review remain pending. Natural-language planning is limited to documented operations; browser workflows require individually approved actions; Windows controls are allowlisted. It is not unrestricted tool calling or remote desktop.
- Optional push-to-talk, queued local TTS and opt-in wake-word voice require separate setup and testing on the target PC.
- The Android companion supports secure pairing, approved PC app launches, file transfers, read-only PC reports, chat to the PC local model, on-device speech transcription on supported Android versions, local notification access and explicit local app launching. Phone status/app inventory is not automatically sent to the PC. See the current-state document for exact limits.
- The supplied PySide6 workspace is the default desktop interface. Earlier desktop interfaces remain in the repository for diagnostics and rollback; feature parity and physical Windows acceptance are still being validated. GFG attendance is a separately consented scheduled workflow, not a general-purpose background action runner.
- Opening applications depends on the local Windows installation.
- No feature is described as tested on your physical devices. Run the test suite and follow `docs/TESTING.md`.

## Run tests
```bat
.venv\Scripts\python -m unittest discover -s tests -v
```

## Configuration
Edit `config.json`. Keep Ollama bound to localhost. Do not expose its port to your LAN.
Search roots should be explicit folders you trust. The default is the current user's Documents folder.

## Data and privacy
Local database: `%LOCALAPPDATA%\ViceAI\vice.db` (or `data\vice.db` if LOCALAPPDATA is unavailable).
No hosted LLM API is configured by default. Chat content is sent to the local Ollama process over loopback; Ollama requests ignore system proxy settings. Optional `/readweb` and browser workflows access public websites when you explicitly request them. Android speech transcription uses the device on-device recognizer only; it has no cloud fallback.
Do not enter passwords, API keys, or other secrets into the chat.

### Read-only public web pages (0.6.0)

Use `/readweb https://example.com` to request a bounded text extraction from a public page. Vice asks for approval first. It does not use browser cookies, run scripts, click links, or submit forms. Private/local network targets are blocked. This feature is not a full browser automation system.

### Secure Android pairing, approved PC actions and phone-to-PC file transfer (base capability from 0.7.0)

1. Run `install_and_run.bat` once to install Python dependencies.
2. On the PC, run `start_companion.bat`. It defaults to localhost-only. Choose **Y** only when you need Android LAN connectivity on a trusted private Wi-Fi network; then allow **Private networks only** in Windows Firewall if prompted.
3. Note the HTTPS address, one-time 8-digit code and TLS SHA-256 fingerprint printed in the PC console.
4. Find the PC's LAN IPv4 address with `ipconfig`; use `https://PC-IP:8765` in the Android app.
5. Enter the exact fingerprint and code, then pair. The Android app stores its token encrypted with Android Keystore. Build instructions are in `docs/ANDROID_BUILD.md`.
6. Test the connection. Load app aliases on the phone; requesting a launch creates a pending proposal. Tap **Approve & execute** only after checking the app name. Use the file picker to send files (up to 25 MB) to `Documents\\ViceTransfers`.
7. To revoke a phone on the PC, run `.venv\\Scripts\\python.exe -m vice.pairing_admin list` and then `... revoke DEVICE_ID`.

Keep the PC and phone on a trusted private network. Do not allow the Python service on Public networks or forward port 8765 from your router. The companion supports allowlisted PC app launching with an approval tap, read-only PC reports, authenticated local-model chat, phone-to-PC uploads and PC-to-phone downloads from the dedicated share folder. It does not support arbitrary shell commands, arbitrary path reads/deletes, or unrestricted PC control.


### Companion safety boundaries
- Remote app launch is restricted to applications discovered by the Windows allowlist; each launch requires a fresh approval on the Android phone that requested it.
- The Android emergency stop blocks companion-API actions only. The desktop app has a separate emergency-stop state.
- Phone-to-PC uploads are limited to 25 MB and saved under `Documents\\ViceTransfers`; the PC does not open or execute uploaded files.
- PC-to-phone downloads are limited to 25 MB and restricted to manually placed regular files in `Documents\\ViceShare`; arbitrary paths, remote file reads/deletes, shell commands and remote desktop are not exposed.

### New in 0.8.0 — six requested expansion areas

**PC → phone files:** Place files you intend to share in `Documents\\ViceShare` on the PC. On Android, refresh the shared-file list and download a selected file. Only regular files in this dedicated folder are listed; maximum 25 MB. Downloads are saved in VICE's private app storage and SHA-256 verified. The PC service does not accept arbitrary paths.

**Android notifications:** Open the app's Notification access settings button and explicitly enable VICE. The optional listener keeps a capped recent history locally on the phone; use the View and Clear controls. Notification contents are not sent to the PC.

**Wake word:** Run `setup_voice_model.bat`, then enable **Enable 'Vice' wake word** in the Windows app. Sherpa-ONNX keyword spotting is the primary local detector, with Vosk as a compatibility fallback. Silero VAD provides neural speech boundaries for push-to-talk and dictation, with adaptive RMS fallback. It uses the configured phrases “VICE” and “HEY VICE”; the actual detection threshold and false-trigger rate still require target-device acceptance. Wake-word mode is OFF by default.

**Explicit memory:** `/remember preference | I prefer concise answers`, `/memories`, `/forget 3`, or `/forget all` (confirmation required). Nothing is automatically saved.

**Reminders:** `/remind 2026-11-28T09:00:00+05:30 | Submit the assignment`, `/reminders`, `/cancelreminder 1`. Times must include a timezone and be in the future. VICE checks reminders every 10 seconds while the desktop app is open; it cannot notify while closed.

**Constrained plans:** `/plan open notepad and then open calculator`. The planner supports only explicit allowlisted app launches in this release, up to five steps, and asks for approval separately for each step.

These features are not a claim of full VICE completion. Android build, physical-device tests, Windows wake-word accuracy, and LAN integration tests remain pending. See `docs/VICE_CURRENT_STATE.md` and `docs/TESTING.md`.


### New in 0.9.0 — natural-language task planning

- Ordinary user requests are first interpreted by the local Ollama model into a small JSON action plan.
- Supported operations include allowlisted app launches, configured-root file search/read/summary/copy/move, folder creation, same-folder rename, Recycle Bin, allowlisted focused-window keyboard actions, opening URLs and bounded public webpage reads.
- Plans are limited to five steps. VICE displays the entire proposed plan first, then asks for a separate approval for each step.
- Paths are revalidated by the existing policy broker against configured search roots. Website reads use the existing public-URL checks. File copies/moves refuse overwrites.
- The task parser cannot run shell commands, scripts, permanently delete files, install software, send messages, access credentials, or bypass approvals.
- Ambiguous requests and unsupported operations are rejected instead of guessed. Summarization is limited to the final step because it completes asynchronously.

This milestone is source implementation only. As requested, broad testing is being deferred until the planned capabilities have been built. The previous 0.8.0 test results do not validate the new 0.9.0 task-planning changes.


### New in 0.10.0 — isolated browser workflow automation

Browser automation is an optional Windows desktop capability. Install it separately with `install_browser.bat` after the normal VICE setup. This installs Playwright and its dedicated Chromium browser; it does not attach to Chrome, Edge, or another personal browser profile.

Commands:

```text
/browser open https://example.com
/browser inspect
/browser click v1
/browser type v3 | search words
/browser back
/browser forward
/browser reload
/browser allow another-example.com
/browser status
/browser close
/browser session on
/browser session off
/browser session clear
```

Workflow:
1. Open a page in VICE's isolated browser. The first approved host becomes the session's initial domain allowlist.
2. Inspect the page. VICE shows bounded page text and visible interactive elements with temporary IDs.
3. Approve each click or text entry separately. Inspect again after each action because IDs are temporary.
4. External top-level domains require a separate `/browser allow hostname` approval.
5. By default, browser state is temporary and discarded when the context closes. `/browser session on` explicitly enables a separate VICE-only profile for cookies and website sessions. `/browser session off` returns to temporary sessions; `/browser session clear` deletes VICE's profile after confirmation.

Safety boundaries:
- No personal browser profile, cookies, extensions, saved passwords, or logged-in sessions are imported.
- Browser network requests are restricted to public HTTP/HTTPS destinations; local/private/reserved addresses are rejected, redirects are capped at five hops, and top-level navigation is restricted to the session's exact hostname allowlist.
- HTTPS-to-HTTP main-frame downgrade, non-read-only HTTP methods, WebSockets, downloads, popups, file upload controls, and form submission are blocked.
- After text is entered, cross-origin network requests are blocked for the rest of that page session.
- Password, credential, payment, personal-contact, account, and other sensitive fields are not eligible for text entry.
- Clickable controls are restricted to ordinary links and a small set of low-risk non-submit buttons. Submit buttons are never eligible.
- Page inspection is bounded to 80 visible controls and 12,000 characters of visible text. A session is limited to 20 navigations.
- Emergency Stop signals cancellation to the browser worker. Navigation and action timeouts are bounded.
- Website content is untrusted. VICE does not let page text issue instructions to the assistant.

This is a constrained browser workflow foundation, not a general-purpose autonomous browser. Login, password entry, form submission, payments, account changes, destructive actions, downloads/uploads, and unrestricted automation are intentionally unsupported. Some websites may not work because cross-origin requests and non-GET/HEAD/OPTIONS requests are blocked. Browser automation is source-implemented but has not yet been tested on the target Windows PC; install Playwright/Chromium and complete the final test phase before relying on it.


## New in 0.11.0–0.15.0 — browser workflows, recovery, Windows, Android and voice

### 0.11.0 — natural-language browser workflows
Ask VICE in ordinary language to perform a supported public website task, for example:
- "Search Google for Python tutorials."
- "Open this website and find its documentation page."
- "Find the contact page on this site."

VICE inspects its isolated browser page, asks the local model for exactly one next action, previews that action, and asks for approval. After an approved action it reinspects the page and plans again. A workflow is limited to eight actions. A domain outside the current session allowlist requires a separate approval. Public search submission is restricted to GET search forms on Google, Bing and DuckDuckGo. Other forms are not submitted.

### 0.12.0 — task history and recovery
- `/tasks` lists recent workflows.
- `/task 12` shows a task's step-by-step history.
- `/recover 12` gives recovery guidance for an incomplete workflow.
- VICE records task descriptions, action summaries, results and failures in its local SQLite database. It does not store browser page text, typed form values, passwords or microphone audio.
- Recovery never blindly replays an old action. Check current file/browser/app state and issue a fresh request for any remaining work.
- File copy and move now compare SHA-256 hashes after the operation.

### 0.13.0 — expanded Windows controls and documents
Run `install_desktop.bat` to install optional Windows desktop controls. Supported commands:
```text
/window
/folder "C:\\Users\\you\\Documents\\Reports"
/rename "C:\\Users\\you\\Documents\\old.txt" | new.txt
/recycle "C:\\Users\\you\\Documents\\old.txt"
/type exact text to type
/hotkey ctrl+f```
VICE checks the focused window title at approval time and again immediately before typing or sending a shortcut. Shortcuts are restricted to an explicit allowlist. File actions are restricted to configured search roots; rename refuses overwrites; `/recycle` moves a regular file to the Windows Recycle Bin, not permanent deletion. Arbitrary shell commands, PowerShell, scripts, unrestricted mouse control and permanent deletion are not provided.

XLSX workbook text extraction is optional. Run `install_document_extras.bat`. Extraction is read-only and bounded to 10 MB per file, up to 10 sheets, 500 rows per sheet and 50 columns per row, with the existing text-output cap.

### 0.14.0 — Android local companion controls
The Android companion now also offers:
- Local phone model, Android version, battery percentage/charging state and connection type.
- A list of launchable apps visible through Android's launcher intent query, with an explicit Open button for each app.
- A local Copy phone status action.

These phone details and installed-app lists stay on the phone; VICE does not automatically send them to the PC. Existing TLS-pinned PC pairing, approved PC app launches, transfers and local-only notification history remain.

### 0.15.0 — voice interaction improvements
- Added a single queued local TTS worker with configurable rate and volume.
- Added Stop speech; starting push-to-talk stops current speech first.
- Wake-word listening stops after one detection, reports audio/model errors, and rearms after the assistant finishes when VICE is idle.
- Push-to-talk capture duration is configurable in `config.json` (3–15 seconds).
- The microphone remains opt-in: wake-word mode is OFF until explicitly enabled.

Voice settings in `config.json`:
```json
{
  "voice_max_capture_seconds": 30,
  "voice_silence_seconds": 0.85,
  "voice_start_timeout_seconds": 8,
  "voice_rate": 175,
  "voice_volume": 1.0,
  "voice_id": ""
}
```
`voice_id` is an optional local pyttsx3 voice identifier; leave it empty to use the Windows default voice. Sherpa-ONNX/Pycaw and the Silero VAD model are prepared by `setup_voice_model.bat`; Vosk is only the compatibility wake-word fallback. Wake-word detection and TTS still require real microphone/speaker testing; this is not claimed to be production-grade always-on speech recognition.


### Development additions through 0.54.0-dev
- `/diagnostics` checks local setup, Ollama, database integrity and optional capabilities.
- `/backup` creates a private ZIP backup; `/backups` lists backups; `/inspectbackup <path>` inspects one; `/restorebackup <path>` restores a validated database after confirmation and an automatic pre-restore backup. Config is not replaced and paired phones must be re-paired.
- `/exportdata <json path>` exports memories and pending reminders.
- `/importdata <json path>` imports validated records additively after confirmation.
- `/type` and `/hotkey` now run off the UI thread; Emergency Stop can interrupt their focus-wait phase.
- Testing and installation are intentionally deferred until the planned build phase is complete.


### Phase 1–6 development additions (0.49.0-dev to 0.54.0-dev)
- Windows: local system/resource, storage, battery, process and network reports; approved volume/brightness and window actions; screenshots/OCR; bounded inventory and duplicate detection.
- Android: user-triggered authenticated PC system/storage reports, alongside existing secure pairing, app approvals, file transfers and local phone features.
- Intelligence: explicit saved-memory recall and natural-language routing for clear read-only PC status questions.
- Productivity: recurring local reminders, local calendar exports and unsent email drafts.
- Reliability/security: local diagnostics/logging, privacy-aware backups, validated additive user-data import/export, guarded database restore, strict loopback Ollama URL validation, proxy bypass for local Ollama, bounded companion request workers, pairing throttling, replay nonce fail-closed behavior and manual certificate rotation.
- Android voice/chat: authenticated PC-local-model chat and on-device speech transcription with no cloud fallback; the PC persists the transcript and chat reply in its local database.
- Intelligence: adaptive selection between configured locally installed models and optional local-LLM memory reranking (disabled by default).
- Still incomplete: Android spoken replies/always-on voice, Wi-Fi/Bluetooth controls, true embedding/vector memory, proactive suggestions, real provider OAuth integrations, background reminders while VICE is closed, richer startup/recovery and independent security/platform testing. Crash-recoverable SQLCipher key rotation is now implemented in source, but real-driver and Windows validation remain mandatory; database encryption stays OFF by default. Current model routing and local-model memory reranking are optional foundations, not a full semantic memory system. See `docs/PHASE_ROADMAP.md` and `docs/SECURITY_AUDIT_0.55.0.md`.


### Opt-in Windows startup (0.52.0-dev)
- `/startup status` checks whether VICE is registered to start when the current Windows user signs in.
- `/startup enable` and `/startup disable` require confirmation and only change VICE’s own current-user Run registry entry. Startup is off by default.


### Local security status (0.52.0-dev)
- `/security` shows a local summary of emergency-stop state, microphone state, paired-device status, backup count and log size. It does not display credentials and is not a security audit.


## Security and privacy review

Read [docs/SECURITY_AUDIT_0.55.0.md](docs/SECURITY_AUDIT_0.55.0.md) before enabling the phone companion or using sensitive data. It records known protections, unresolved risks and recommended operating rules. The review is static and is not a security certification.


## Android voice privacy (0.53.0-dev)

The companion API defaults to `127.0.0.1` (this PC only). The `start_companion.bat` launcher asks for explicit LAN opt-in before binding to all interfaces for Android connectivity. If you choose LAN, Windows Firewall must be restricted to Private networks and you must not configure router port forwarding.

The Android companion uses Android on-device speech recognition only on supported Android 12+ devices. If the on-device recognizer is unavailable, VICE asks you to type instead; it does not fall back to a cloud recognizer. Review the transcript before sending it to the PC. The transcript is sent over the paired TLS-pinned connection and saved in the PC chat database.


## Companion key rotation

To rotate the PC's self-signed TLS certificate, stop the companion service and run `python -m vice.pairing_server --rotate-certificate` from the VICE project folder. The new SHA-256 fingerprint is printed in the PC console. Verify it directly on the PC before entering it on the phone. Revoke the old phone device first with `python -m vice.pairing_admin revoke <device-id>`, then pair again using the new code and fingerprint. Certificate rotation changes the pin; do not accept a fingerprint sent to you over an untrusted channel.


## Adaptive local models and memory retrieval

Set `fast_model` and `reasoning_model` in `config.json` to models already installed in your local Ollama instance. The example uses `qwen3:4b-instruct-2507-q4_K_M` as the non-thinking Quick model and `qwen3:4b` as the reasoning model. Install or create the configured fast model in Ollama before relying on Quick mode; VICE falls back to the configured default if that optional model is unavailable. VICE checks the local `/api/tags` endpoint and does not download alternate models automatically. Optional local-model memory relevance reranking is disabled by default; set `semantic_memory_enabled` to `true` to enable it. This is LLM-based local reranking, not vector embeddings, and adds inference time.


## Current Phase 1–6 completion boundary

VICE is still a development build. The Android companion now supports authenticated text chat to the local PC model and on-device speech transcription on supported Android versions, but it does not yet provide full Android spoken replies or always-on voice. Wireless radio controls, provider OAuth integrations, a persistent background reminder service and encrypted-at-rest storage remain unfinished. The companion server now defaults to localhost; enabling LAN access requires an explicit choice in the launcher. Do not treat this build as secure for highly sensitive or regulated data.


### Windows Wi-Fi and Bluetooth controls (0.61.0-dev)

- `/wifi status` and `/wifi profiles` inspect Wi-Fi state and saved profile names.
- `/wifi connect "profile"` and `/wifi disconnect` require confirmation.
- `/bluetooth status` lists Windows Bluetooth devices.
- `/bluetooth enable 1` or `/bluetooth disable 1` requires confirmation and may require administrator rights.

VICE does not retrieve saved Wi-Fi passwords. These controls have mocked tests only; validate on your Windows PC before relying on them. Live database encryption is still pending.


### Multi-monitor window layouts (0.62.0-dev)
- `/monitors` lists Windows monitor work areas.
- `/tile exact window title | left|right|top-left|top-right|bottom-left|bottom-right|center | monitor number` arranges one exact visible window after confirmation.
- Duplicate window titles are refused. Mixed-DPI and real Windows monitor testing is still required.


### Local vision model (0.63.0-dev)

Set `vision_model` in `config.json` to an installed Ollama vision-capable model, then restart VICE. Use:
```text
/vision "C:\Users\you\Pictures\diagram.png" | Explain this diagram.
```
VICE asks before sending the image to local Ollama. It resizes/re-encodes images and does not use cloud fallback. The configured model must support image input; the default is blank.


### File previews and batch copy (0.64.0-dev)

- `/preview "path"` reads a supported document after approval and shows metadata plus a bounded content preview.
- `/batchcopy "source folder" | "destination folder" | "*.pdf"` previews up to 25 matching files and asks before copying. Existing files are never overwritten; each copy is hash-verified.
- Batch copy is non-recursive and capped at 50 MB per file / 250 MB total. If a later copy fails, earlier successful copies remain and are reported.


### ZIP archive tools (0.65.0-dev)

- `/archive create "source folder" | "destination.zip" | "*.pdf"` previews the files and asks before creating.
- `/archive inspect "archive.zip"` validates and lists entries.
- `/archive extract "archive.zip" | "new folder"` previews and safely extracts to a new folder.
- ZIP operations are restricted to configured search roots and reject traversal, symlinks, duplicate paths, excessive expansion and existing destinations.


### Safe public downloads and browser transport (0.66.0-dev)

- `/download https://public.example/file | "C:\Users\you\Documents\file.bin"` asks for confirmation and saves only inside configured search roots.
- Public page reads and downloads use direct DNS-pinned HTTP/HTTPS, reject any private/non-global DNS answer, revalidate every redirect, block HTTPS downgrade and bypass environment proxies.
- Downloads are capped at 100 MB and never overwrite an existing file.


### Windows notifications and app monitoring (0.67.0-dev)

- Install optional toast support with `install_notifications.bat`.
- `/notifications enable` asks before enabling Windows toast alerts; they are OFF by default because text may be visible on the lock screen.
- `/appwatch add chrome.exe` adds a process to the watchlist; `/appwatch list` shows watched processes; `/appwatch start` begins monitoring; `/appwatch stop` stops it.
- Only explicitly selected process names are monitored. No command lines, executable paths or window titles are collected.


### SQLCipher security groundwork (0.68.0-dev)

Install the optional driver with `install_security_extras.bat`. The SQLCipher backend is connected to live database routing behind the explicit `database_encryption_enabled` setting. Encryption remains OFF by default. Real SQLCipher driver, Windows migration and recovery validation are still required; do not run `/encryptdb` yet.


### Windows private-key ACL hardening (0.69.0-dev)

VICE now applies explicit Windows ACLs to its DPAPI master-key and companion TLS private-key locations. Inheritance is disabled and the current account plus SYSTEM are granted full control. The source applies ACL restrictions, and Windows-only DPAPI/ACL smoke tests are now included in CI. They have not yet run on a Windows runner. SQLCipher migration and recovery still require real-driver validation.


### Live database encryption (0.70.0-dev)

1. Install the optional SQLCipher driver with `install_security_extras.bat`.
2. Run `/dbsecurity` to check driver availability.
3. Run `/encryptdb` only after a verified backup/recovery workflow has been tested on a disposable copy. VICE prompts for an encrypted backup passphrase and a separate recovery-file passphrase before migration.
4. Use `/exportkey` and `/importkey` for protected recovery. Import never overwrites an existing key.
5. Once encryption is enabled, legacy plaintext `/backup` and `/restorebackup` are disabled; use `/securebackup` and `/restoresafebackup`.
6. `/rotatekey` creates and authenticates a pre-rotation encrypted backup, rekeys a staged database copy, verifies it, then atomically swaps the database and protected key. An encrypted DPAPI-protected journal allows startup to finish or roll back an interrupted swap. A new separately protected recovery file is required.

Windows CI now exercises the pinned real `sqlcipher3==0.6.5` driver on Python 3.11–3.14, including migration, encrypted backup/restore, wrong-key rejection and key rotation/recovery on disposable databases. This validates the runner environment, not the user's own live database or hardware. Keep `database_encryption_enabled` false by default; do not run `/encryptdb` on a personal live database before the separately approved Stage 7 acceptance session.


### VICE privacy inventory and deletion (0.71.0-dev)

- `/privacy inventory` lists VICE-managed file stores using metadata only.
- `/privacy delete backups|logs|browser-profile|browser-settings|app-watchlist` asks before deletion.
- `/data` and `/delete-data` manage database records separately.
- The master key and pairing TLS identity are not removable through generic deletion. User-selected exports/downloads and Android-local files are not included.


### Dependency security (0.72.0-dev)

- Core dependencies are exact-pinned in `requirements.txt`.
- Install pinned Windows extras with `install_system_extras_pinned.bat`.
- SQLCipher and Winotify remain optional and use their own requirements files.
- `lock_dependencies.bat` generates a full `uv.lock` when package-index access is available.
- `audit_dependencies.bat` runs pip-audit and generates CycloneDX SBOM plus JSON vulnerability report.
- GitHub Actions generated the universal `uv.lock`, Linux/Windows resolved requirement sets, pip-audit reports and CycloneDX SBOMs. The final reports contained zero known vulnerability findings across 61 Linux and 64 Windows dependency records. This is dependency scanning, not an independent source-code security review.


### Image preview and batch move (0.73.0-dev)

- `/preview "path\to\image.png"` displays metadata/dimensions and can ask the configured local vision model for a short description.
- `/vision "path\to\image.png" | describe this image` uses the local model. Image paths must be inside configured search roots.
- `/batchmove "source folder" | "destination folder" | "*.pdf"` previews the batch and requires confirmation. Successful moves remove the originals; if a later move fails, earlier moves remain completed.


### 0.74.0-dev — bounded action-audit review

The desktop command `/audit [1-200]` now displays recent persistent action-audit entries newest-first. The database query enforces a strict 1–200 row bound, and UI output caps each detail string to 500 characters while flattening line breaks. Audit records remain local and may contain file paths; they are not cryptographically tamper-proof. Three new tests cover ordering, bounds and empty history.


### Local model setup helper

`setup_model.bat` reads the model name from `config.json`, validates the name, checks whether Ollama is responding and whether that exact model is installed, then asks before running `ollama pull`. It does not send prompts to a cloud service and does not change your model configuration.

### 0.75.0-dev — automated platform validation

The `.github/workflows/validation.yml` workflow runs Linux and Windows Python regression tests, SQLCipher/DPAPI/ACL checks, dependency audits/SBOM generation and a clean Windows installer smoke test. Android APK compilation is intentionally deferred and is not a dependency of the Windows package. The local Python suite reports 263 passed, 0 failed and 9 skipped; seven skips require the real SQLCipher driver and two require Windows APIs. The pure Kotlin signing helper compiled separately and passed the shared Python HMAC vector. This source snapshot is still not an install-ready test release.


### 0.76.0-dev — Android protocol correction and release packaging groundwork

- Fixed a critical PC-to-phone shared-file download authentication mismatch. Android now uses actual newline-delimited HMAC canonical messages matching the Python companion.
- Centralized Android HMAC signing for chat, ping and downloads; added JVM unit tests plus a fixed cross-language test vector.
- Added crash-recoverable SQLCipher master-key rotation using a staged encrypted copy and a DPAPI-protected recovery journal. `/rotatekey` is available only when database encryption is enabled. Do not use it until the real SQLCipher/Windows CI tests pass.
- Added a clean release packager that excludes runtime config, databases, keys, certificates, logs, browser state, caches and local model files. It can optionally include a separately built Android debug APK later and generates a SHA-256 manifest/checksum.
- The Windows installer now creates `config.json` from `config.example.json` only when no existing config is present. CI can exercise the installer without launching VICE or downloading an Ollama model.
- Fixed test dependency installation and the CI `uv lock` invocation. Full remote CI and dependency audit remain unrun.


### 0.78.1-dev — Phase 1 CI-verified test package

- Minimum supported Python is 3.11; CI covers Python 3.11–3.14 on Linux and Windows.
- Fixed Windows SQLite file-handle cleanup and backup test-fixture transaction handling.
- Fixed path canonicalization in Windows backup/key-rotation tests and made the installer select an explicit supported Python interpreter.
- Added a real SQLCipher in-memory backup snapshot path for drivers without `serialize()` or `backup()`; schema, rows, indexes, triggers, views, row identifiers and autoincrement state are copied into a standard SQLite memory database. No plaintext database snapshot is written to disk.
- Added real-driver encrypted backup/restore tests, including removal of paired-device and request-nonce rows while retaining required table definitions.
- GitHub Actions passed all 274-test Python jobs on Linux and Windows, the real SQLCipher/DPAPI/ACL matrix, Android debug build/unit tests, both dependency audits/SBOMs, and Windows install-only smoke/package validation.
- The Phase 1 source + APK package is checksum-verified and excludes runtime configuration, databases, keys, logs and browser profiles.
- Latest development-branch application source: `617421aeff682d84276d47173c56f947fe9ebefe`; push run [#769](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47651172646) and PR run [#768](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47651166900) each passed 13/13 jobs. This is automated CI/package evidence, not physical-device acceptance.
- Still pending: physical Windows/Android acceptance and independent security review. Database encryption remains OFF by default.