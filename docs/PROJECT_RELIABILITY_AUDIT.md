# VICE project reliability audit — PR #15

**Audit date:** 2026-12-10  
**Audit target:** feature/phase1-8-integrated-completion  
**Scope:** audio capture, Windows microphone selection, wake-word detection, local ASR, dictation, chat lifecycle, desktop startup, approval lifecycle, dependency installation, CI and the existing browser/network security path.

## Changes implemented in source

### Audio input and microphone selection

- Voice Settings exposes microphone selection, refresh and persistence.
- Windows default capture is queried directly through IMMDeviceEnumerator.GetDefaultAudioEndpoint. VICE prefers eConsole for voice commands and falls back to eCommunications; eMultimedia is not used.
- The Core Audio endpoint ID is matched to the actual PortAudio/WASAPI capture device through PaWasapi_GetIMMDevice when that extension is exported. VICE compares exact endpoint IDs, not numeric device indexes or display names.
- PortAudio's IMMDevice pointer is borrowed. VICE takes a temporary AddRef, reads IMMDevice.GetId, releases the temporary reference and balances COM initialization.
- Older PortAudio builds use a unique WASAPI friendly-name match only when the endpoint-ID extension is unavailable. Ambiguous matches fail closed; MME/WDM aliases are not substituted for a WASAPI endpoint.
- Wake-word and push-to-talk use the same resolver. Both register Core Audio endpoint notifications and safely reopen streams after default-device changes. Push-to-talk retries transient endpoint-enumeration failures during a handoff.
- Windows-default mode follows the Windows default endpoint. An explicitly selected microphone remains selected. Temporary loss reports RECONNECTING rather than silently switching to another device.
- Legacy friendly-name configuration remains supported.

### Wake word

- Sherpa-ONNX open-vocabulary keyword spotting is the primary local detector for VICE and HEY VICE.
- The local CPU KWS model uses 100 ms audio frames. The installer downloads it to LocalAppData, verifies the pinned SHA-256, rejects unsafe archive entries, generates the keyword file and reuses the cache across VICE updates.
- Vosk remains a compatibility fallback only when Sherpa KWS is absent or cannot initialize. The Vosk small model is not a full-sentence transcription fallback.
- The Vosk model installer/readiness check validates the official small-en-us-0.15 archive layout (am/final.mdl, conf/model.conf, graph/Gr.fst and graph/HCLr.fst); it no longer incorrectly requires graph/words.txt.
- Wake-word listening remains opt-in and OFF by default.

### Speech recognition and model routing

- The local ASR router integrates Qwen3-ASR 0.6B-HF, NVIDIA Parakeet TDT 0.6B v3 int8 ONNX and Faster-Whisper.
- Qwen3-ASR runs in a persistent worker process with a separate Python 3.12 Transformers/PyTorch environment. The model revision is pinned; weights and environment are cached under LocalAppData, not in the repository.
- Silero VAD is installed as a pinned 643,854-byte ONNX model in the persistent LocalAppData cache and runs through Sherpa-ONNX on CPU. Capture uses a short pre-roll, neural speech-state detection and an RMS start guard; adaptive RMS remains the fallback if the model/runtime is unavailable.
- The Qwen worker uses CUDA only when at least 4 GiB of VRAM is free; otherwise it uses CPU. It retries on CPU if CUDA loading or inference fails, including an OOM after Ollama claims memory. This is a conservative starting policy and still requires benchmarking alongside Ollama.
- Parakeet uses the sherpa-onnx OfflineRecognizer on CPU. It is restricted to its supported European-language set and is never sent Hindi/Hinglish.
- Windows Auto mode uses Qwen first and Faster-Whisper as fallback. Parakeet is available for explicit supervised testing but remains gated out of Windows Auto until its NeMo-TDT decoder passes target-device acceptance. Other platforms may use the language-aware Parakeet Auto route.
- Faster-Whisper remains the multilingual fallback for languages unsupported by Qwen/Parakeet and for provider failures. Vosk is explicitly rejected for full-sentence ASR.
- setup_asr_models.bat installs Qwen and Parakeet on demand. It reuses the persistent Qwen environment and model caches on later VICE source updates. The Parakeet archive is size/SHA-256 verified and safely extracted to a staging directory before publication.
- ASR recognition language is stored separately from VICE's spoken-reply language.

### Dictation

- DICTATE uses local capture and ASR without the VICE command prompt or an LLM rewrite, then copies the exact transcript to the clipboard.
- Dictation is not saved into chat history and does not inject keystrokes into another application.
- A global hotkey, focused-app context, custom dictionary, writing styles, cleanup/formatting and automatic text insertion remain future work.

### Other reliability fixes from the wider audit

- Windows app autostart preserves the shared virtual-environment interpreter path instead of resolving it to a possible base-Python path.
- Expired PolicyBroker approvals are pruned from memory and logged.
- Automatic chat titles normalize actual CR/LF characters into one line.
- An ambiguous “open settings” request asks whether the user means VICE settings or Windows Settings; the Windows choice still uses the normal approved app-launch path.
- Ollama streaming surfaces server-side errors returned in HTTP 200 streams and rejects empty completed responses; Quick/Think routing flags have regression coverage.
- Project version metadata is synchronized, with a regression test preventing pyproject.toml and VERSION.txt drift.
- Qwen's isolated requirements are excluded from the shared VICE Python-environment fingerprint so installing/updating the large ASR stack does not rotate the main shared environment.

### Tests added or extended

- Core Audio default-role selection, exact IMMDevice endpoint-ID mapping, borrowed COM pointer ownership, endpoint notifications and ambiguous-device rejection.
- Push-to-talk endpoint-change recovery, retry after transient endpoint lookup failure and stream cleanup.
- Sherpa KWS model configuration, runtime wiring and Vosk wake-word compatibility fallback.
- Silero VAD model SHA-256/size verification, persistent cache reuse, neural capture routing, and adaptive RMS fallback when the model/runtime is missing.
- Offline target-PC acceptance benchmark for identical-audio ASR provider comparison, latency/RTF and optional WER/CER.
- Vosk model archive layout validation.
- Qwen-primary ASR routing, Parakeet language restrictions/platform gate, Faster-Whisper fallback and Vosk full-sentence rejection.
- Qwen worker WAV transport, Parakeet model installer SHA-256 checks and safe tar extraction.
- Shared-environment fingerprint tests for isolated Qwen dependency manifests.
- Verbatim clipboard dictation and size limits, autostart interpreter selection, expired approval pruning, multiline chat-title normalization and settings disambiguation.

## Deliberately not changed

- No database schema changes.
- No changes to the main branch; all implementation remains on PR #15's existing feature branch.
- No model weights, private runtime secrets or user configuration are committed.
- The new model providers and installers are integrated in source, but the large models still require installation on the target laptop. Their accuracy, latency, GPU/RAM use and interaction with Ollama have not been accepted on the HP Victus.
- Parakeet Auto routing remains disabled on Windows until its NeMo-TDT decoder passes a real Windows acceptance test.
- Dictation remains clipboard-only; global typing is not enabled and the existing approval-bound desktop typing path remains separate.


## Follow-up reliability fixes — 2026-12-10 (source HEAD 668287f7)

### Application discovery and launch correctness
- Registry application candidates must resolve to executable .exe targets; non-executable DisplayIcon files and known command hosts/install helpers are rejected.
- Common uninstaller, installer, repair, setup and updater labels are excluded across Start Menu, packaged-app, Steam and registry inventory sources and from explicit app-name matching.
- FC 26 fuzzy matching can no longer select an uninstaller/repair/setup entry; the real game remains the preferred safe match.
- Absolute-path Explorer launches now use ShellExecute and return an unverified result when Windows provides no process handle, instead of being reported as failed because Explorer reuses an existing process.
- Remaining limitation: Start Menu shortcut target paths are not yet independently inspected at execution time; actual window-level postconditions and HP Victus acceptance remain required.

### Archive extraction and CI reliability
- Parakeet tar extraction keeps the manual member/path/symlink/device validation and now passes the explicit `data` filter on Python 3.12+; Python 3.11 uses the compatible validated extraction call. Regression tests cover both branches.
- GitHub Actions checkout/setup-python, artifact, Java, Android SDK and Gradle actions use Node 24-compatible releases; the workflow token is explicitly `contents: read`, and Gradle uses basic caching. Run #1359 emitted no Node 20 action-runtime deprecation warning. The Android SDK Manager CLI still emits a non-blocking deprecation notice.
- Validation now runs once per PR source-branch update rather than duplicating the full matrix on both push and PR events. GitHub evaluates path filters against the aggregate PR diff. `paths-ignore` skips PRs whose entire changed-file set is documentation-only; in an existing mixed code PR, a docs-only commit may still retrigger the matrix. Manual workflow dispatch remains available.



### Conversation summary persistence, privacy and backup compatibility
- A dedicated `conversation_summaries` row is keyed to each conversation with a bounded summary, covered-message count, SHA-256 prefix digest, user-edit flag and update time.
- The context builder hydrates persisted summaries after restart, invalidates a summary when the covered transcript prefix changes, and persists new/incremental summaries through optional database callbacks. Storage failures do not block a chat response.
- Model-generated and user-edited summaries are filtered for common credential patterns. This is heuristic filtering, not a guarantee that every sensitive value is removed.
- `/summary edit <text>` marks a summary as user-edited so incremental turns do not silently overwrite it. `/summary clear` removes only the summary; chat deletion and the chat privacy deletion category remove summaries as well.
- The summary table is included in data inventory and backup schema allowlisting. Existing databases gain the user-edit flag additively; older backup archives remain restorable.
- Regression tests cover restart reuse, digest invalidation, user-edit retention, schema migration, privacy deletion and backup compatibility. Prompt-injection contract tests cover chat, task planning and webpage text.
- Full validation [run #1386](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/48553408710) passed 13/13 jobs on source HEAD 668287f7 with 702 tests per Linux/Windows regression suite and clean Windows package test.


## Acceptance still outstanding

### Automated / clean-install validation

- Latest full PR matrix [#1359](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/48547371827) passed 13/13 jobs on source HEAD `b018feca`.
- Linux Python 3.11–3.14 and Windows Python 3.11–3.14 security jobs passed 687 tests each; Windows 3.14 core compatibility passed.
- Clean Windows installation/package smoke passed 687 tests, installed application/config imports, Sherpa-ONNX/Pycaw runtime imports, Qwen3-ASR/Parakeet readiness and package/checksum generation.
- Android debug build/JVM tests, Linux/Windows dependency audits and SBOM generation passed. Four artifacts were generated.
- Checkout/setup-python, artifact, Java, Android SDK and Gradle actions use Node 24-compatible releases; `contents: read` is enforced, the `paths-ignore` filter skips fully documentation-only PR diffs, and duplicate push/PR matrices are removed; docs-only commits in this mixed PR can still retrigger CI.
- Qwen's separate requirements and PyTorch runtime are included in dependency audit/SBOM steps without installing the multi-gigabyte model in CI.

### Physical Windows acceptance

1. Start with the Intel Smart Sound microphone as the Windows default. Confirm the exact endpoint ID and active WASAPI device.
2. Connect the Bluetooth/USB headset and let Windows change its default input. Without restarting VICE, verify wake-word and push-to-talk capture reopen on the new endpoint.
3. Disconnect/reconnect the headset and verify recovery to the laptop microphone without restarting or silently selecting an unrelated device.
4. Repeat endpoint changes during an active push-to-talk recording; verify partial audio is handled safely and capture restarts on the new default.
5. Measure wake-word false accepts, missed detections and latency for VICE/HEY VICE in quiet and noisy conditions.
6. Validate Silero VAD speech-start/end boundaries on quiet speech, noisy rooms and natural pauses; compare its capture boundaries against the RMS fallback.
7. Install Qwen and Parakeet; compare English, Hindi and Hinglish transcripts against manually checked recordings. Report WER/CER, cold/warm latency, RAM/VRAM and behavior with Ollama loaded/unloaded.
8. Explicitly test Parakeet on Windows with supported English clips. Enable its Auto route only after the NeMo-TDT decoder returns correct non-empty output reliably.
9. Verify Faster-Whisper fallback when either new model is absent, fails to load or returns unusable output.
10. Verify temporary WAV cleanup after success, provider failure and worker timeout.
11. Test TTS playback/interruption, dictation clipboard output and paste behaviour in Notepad, a browser text field and a document editor.
12. Run long-duration listening, sleep/resume and repeated headset-switch cycles.

### Remaining project release gates

- Target-Windows GUI acceptance for chat lifecycle, long transcripts, busy-chat selection and responsive layout.
- Live application-launch postcondition checks and physical UI acceptance of settings clarification.
- Browser DNS-pinning regression review and independent security review.
- Physical Android pairing, transfer, notification and reconnection acceptance.
- Reconcile PR #15's two-commit divergence from main before merge review; the two main-side commits add then remove the same temporary test file, but the branch history still needs reconciliation.
- Final end-to-end reliability, packaging, clean-install/upgrade and release review.

**Status:** source HEAD `668287f7` is fully CI-verified (13/13 jobs, 702 tests in each full regression/clean-package suite). The PR remains draft and unmerged. Physical HP Victus and Android acceptance, shortcut target/window postconditions, independent security review and final release hardening remain open.
