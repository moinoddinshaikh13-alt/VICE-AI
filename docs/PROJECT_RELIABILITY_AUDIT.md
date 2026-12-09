# VICE project reliability audit — PR #15

**Audit target:** `feature/phase1-8-integrated-completion`  
**Scope:** voice input, wake-word reliability, local dictation, chat lifecycle, desktop startup, approval lifecycle, and the existing browser/network security path.

## Changes implemented in this pass

### Audio input and microphone selection
- Added a Voice Settings microphone selector with refresh and persistence.
- Prefer Windows Core Audio stable endpoint identity when available; use the ordinary endpoint ID as fallback. Pycaw/Sherpa packages are optional add-ons; the installer retains PortAudio/Vosk fallback behaviour if they cannot be installed.
- Map the selected endpoint to one unique PortAudio/WASAPI capture device. VICE refuses ambiguous duplicate-name mappings rather than silently choosing the wrong microphone.
- Initialize COM in the thread that performs Core Audio enumeration or notification registration.
- Register capture-device notifications for the wake listener. Reopen the stream after default-device changes; keep retrying the same selected endpoint while it is disconnected.
- Show a RECONNECTING state instead of reporting the listener as active while the stream is unavailable.
- Keep legacy friendly-name configuration compatible.

### Wake word
- Added Sherpa-ONNX open-vocabulary keyword spotting as the primary detector, with the local phrases `VICE` and `HEY VICE`.
- Use the small CPU Zipformer KWS model with 100 ms frames.
- Added a setup script that downloads the model to LocalAppData, verifies the pinned release SHA-256, rejects unsafe archive entries, generates the custom keyword file, and reuses the cached model across VICE updates.
- Retained Vosk as a compatibility fallback when the Sherpa model is absent or cannot initialize.
- Wake-word listening remains opt-in and OFF by default.

### Speech recognition and dictation
- Added a Voice Settings recognition-language selector for Auto, English, Hindi and commonly used Indian languages. It stores `asr_language` separately from `voice_language`, so changing transcription language does not unexpectedly change VICE's spoken reply language.
- Normalize language labels to model codes.
- Restrict the bundled English-only Vosk fallback to explicitly selected English. Auto/Hindi/Hinglish speech reports a Faster-Whisper failure instead of silently returning English-only misrecognition.
- Added a DICTATE control. It uses local capture/ASR without the VICE command prompt and copies the transcript verbatim to the clipboard. It does not rewrite text with an LLM, save dictation into chat history, or inject keystrokes into another application.
- Added clipboard size and empty-result guards.

### Other reliability fixes found during the wider audit
- Windows app autostart now preserves the shared virtual-environment interpreter path instead of resolving it to a possible base-Python path.
- Expired PolicyBroker approvals are pruned from memory and logged, preventing stale pending proposals from accumulating.
- Automatic chat titles now normalize actual CR/LF characters into a single line.
- A plain “open settings” request now asks whether the user means VICE's device panel or Windows Settings; the Windows choice still goes through the normal approved app-launch path. Unclear replies do not trigger an action or leave the clarification state stuck.
- Ollama streaming now surfaces server-side errors returned in HTTP 200 streams and rejects empty completed responses; tests also assert Quick/Think flags are forwarded.

### Tests added or extended
- Core Audio endpoint identity, endpoint fallback, notification callback lifecycle and COM initialization.
- Stable-ID-to-WASAPI mapping and fail-closed behaviour for ambiguous devices.
- Sherpa KWS model configuration, runtime wiring and Vosk fallback readiness.
- KWS model installer SHA-256 verification, safe archive extraction and cache reuse.
- English-only Vosk fallback and ASR language normalization.
- Verbatim clipboard dictation and size limits.
- Shared-environment autostart interpreter selection.
- Expired approval pruning.
- Multiline conversation-title normalization.

## Deliberately not changed

- No database schema changes.
- No changes to the main branch; all work is on the existing PR branch.
- No model weights or user runtime secrets are committed.
- Qwen3-ASR-0.6B-HF is documented as a Hindi/multilingual evaluation candidate, not silently installed or made the default. It needs a separate Transformers 5.13+ environment and target-device accuracy/latency/VRAM measurements before routing traffic to it.
- Dictation currently copies to the clipboard. A global hotkey and automatic insertion into other applications are not enabled; the existing approval-bound desktop typing path is kept separate.

## Acceptance still outstanding

### Automated / clean-install validation
- Run the latest PR-head workflow matrix, including a clean Windows installation of `voice-requirements.txt` and imports of Sherpa-ONNX and Pycaw.
- At the time of this audit update, the latest GitHub Actions runs were queued rather than completed. Queued is not a pass or a failure; no passing result is claimed for these new changes.

### Physical Windows acceptance
1. Select the Intel Smart Sound microphone, Bluetooth headset and any USB microphone; confirm the actual endpoint used.
2. Change Windows' default input while VICE is listening.
3. Disconnect/reconnect the selected Bluetooth/USB endpoint and verify automatic recovery without switching to another microphone.
4. Measure wake-word false accepts, missed detections and latency for both phrases in quiet and noisy conditions.
5. Compare English, Hindi and Hinglish transcripts against manually checked samples.
6. Verify dictation clipboard output and paste behaviour in Notepad, a browser text field and a document editor.
7. Measure warm/cold ASR latency and GPU/RAM use while Ollama is loaded.

### Remaining project release gates
- Target-Windows GUI acceptance for chat lifecycle, long transcripts and busy-chat selection.
- Live application-launch postcondition checks and physical UI acceptance of the settings clarification flow (parser-level coverage is added).
- Browser DNS-pinning regression review and independent security review.
- Physical Android acceptance.
- Final end-to-end reliability and release review.

**Status:** code changes are committed to the existing draft PR; automated and physical acceptance are not yet complete.
