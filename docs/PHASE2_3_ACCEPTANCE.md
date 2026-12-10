# Phase 2 and Phase 3 target-Windows acceptance

Run scripts/verify_phase2_3.ps1 from the repository after installing dependencies.

## Phase 2 — response modes
- [ ] Quick: ask a greeting, a simple fact and a short arithmetic question; confirm the fast model is selected and extended thinking is disabled.
- [ ] Auto: ask a simple question, then a multi-step analysis; confirm the simple request stays quick and the complex request selects the reasoning path.
- [ ] Think: ask a simple question; confirm the reasoning model is preferred and extended thinking is enabled.
- [ ] Restart VICE and confirm the selected response mode persists.
- [ ] Continue a long conversation; confirm the recent-context budget prevents oversized history payloads without breaking follow-ups.


### Phase 2 automated summary/security checks

- [x] Persist a generated summary in the local conversation database and reuse it with a fresh process cache.
- [x] Validate the saved summary against the exact covered transcript-prefix digest; discard and rebuild after earlier messages change.
- [x] Bound summary length and filter common credential patterns before model summarization, after model output and for manual edits.
- [x] Preserve user-edited summaries rather than automatically replacing them during incremental growth.
- [x] Verify `/summary clear` removes the summary but preserves original chat messages; verify deleting a chat and deleting the chat privacy category remove summaries.
- [x] Migrate an existing summary table that predates the user-edit flag; accept the new table in plaintext and encrypted backup validation while keeping older backups restorable.
- [x] Add prompt-boundary regression tests for quoted conversation content, task-planner input and webpage snapshots.
- [ ] On the HP Victus, enable `/summary on`, build a long conversation, restart VICE, and verify `/summary show` and context reuse.
- [ ] Test `/summary edit <text>` across restart and several new turns; confirm the manual summary remains unchanged.
- [ ] Test `/summary clear`, chat deletion and privacy chat-data deletion in the running UI. Confirm original messages remain after summary-only clear.
- [ ] Validate summary accuracy, omission/contradiction handling and follow-up recall with the installed Ollama models. Credential filtering is heuristic, not a guarantee that every sensitive value is removed.
- [ ] Run end-to-end adversarial cases through chat, document summarization and live browser pages; verify embedded instructions never override user intent or app policy.


## Phase 3 — voice
- [ ] Run setup_voice_model.bat; verify Faster-Whisper, Sherpa-ONNX, Pycaw/Core Audio, sounddevice and NumPy are installed. Confirm the Sherpa KWS model is installed and the Vosk small model is accepted without graph/words.txt. Explicitly opt in to Piper if desired.
- [ ] Run setup_asr_models.bat only after reviewing the additional disk/download requirement; verify the Qwen3-ASR Python 3.12 sidecar, pinned model revision and Parakeet archive cache are reused on a second run.
- [ ] Confirm the first Faster-Whisper model download completes and later push-to-talk captures reuse the cached model.
- [ ] In Auto mode, verify Qwen is selected when installed and returns a usable transcript; with Qwen unavailable, verify Windows Auto falls back to Faster-Whisper without trying Parakeet.
- [ ] Test Qwen on manually transcribed English, Hindi and Hinglish clips. Record WER/CER, code-switch preservation, cold/warm latency, peak RAM/VRAM and behavior while Ollama is loaded.
- [ ] Verify Qwen uses GPU only with sufficient free VRAM and falls back to CPU when the available VRAM headroom is below its threshold.
- [ ] Explicitly select Parakeet with English and another supported European language; compare against reference transcripts. It must return accurate non-empty text before Windows Auto can be enabled for Parakeet. Confirm Hindi is rejected by Parakeet and routed to Qwen/Faster-Whisper instead.
- [ ] Verify unsupported language/engine combinations produce a clear message and that Vosk is never used for full-sentence transcription.
- [ ] Verify CUDA inference on the target RTX 4050 and confirm CPU fallback works when CUDA is unavailable.
- [ ] Test short and long push-to-talk utterances, natural pauses and background noise; confirm recording starts on speech, stops after silence and is not cut off at seven seconds.
- [ ] Test push-to-talk transcription with “Hey Vice, open Notepad and create a new file”; verify the resulting action actually opens Notepad rather than treating a displayed plan as success.
- [ ] Test typo/partial-word commands: “opne notpad”, “open recyle bin”, “open whatsap” and “open fc26”; ambiguous matches must ask for clarification rather than guessing.
- [ ] Confirm plain “open settings” opens Windows Settings and “open VICE settings” opens the VICE settings drawer.
- [ ] Open Settings and confirm installed Windows/Piper voices are listed accurately.
- [ ] Preview a voice; confirm preview does not change the active voice.
- [ ] Select a voice, restart VICE, and confirm the selection persists.
- [ ] Test US English and UK English profiles.
- [ ] Test Hindi, Malayalam, Marathi and Telugu profiles and confirm VICE answers in the selected language.
- [ ] Test Natural, Friendly, Professional and Calm delivery presets.
- [ ] Test speaking speed at the low, middle and high ends.
- [ ] Test spoken commands for voice, language, style, speed, Quick/Auto/Think and default reset.
- [ ] Remove/disable Piper temporarily and confirm Windows TTS fallback works.
- [ ] Interrupt Piper speech using Stop Speech and confirm playback stops.
- [ ] Enable the opt-in Sherpa-ONNX wake word; confirm the UI stays STARTING until the microphone stream opens, then test “Vice” / “Hey Vice” with the target microphone and record false positives/missed detections. Confirm Vosk is used only if Sherpa is unavailable.
- [ ] Start VICE with Windows default input set to the laptop microphone; verify the selected endpoint ID and WASAPI device identity in diagnostics.
- [ ] Connect the headset and let Windows switch its default input. Without restarting VICE, verify wake-word capture and push-to-talk reopen on the headset endpoint.
- [ ] Disconnect the headset and verify Windows-default mode returns to the laptop microphone without restarting VICE.
- [ ] Repeat endpoint changes during active push-to-talk; verify the interrupted partial utterance is discarded and capture restarts on the new default device.
- [ ] Select an explicit headset endpoint in Settings; verify Windows default changes do not silently override the user's explicit selection.
- [ ] Test microphone permission, device disconnect/reconnect and auto-speak.
- [ ] Test DICTATE with each available recognizer and verify clipboard text matches the transcript exactly, without LLM rewriting or automatic typing.
- [ ] In Applications, refresh the inventory and verify WhatsApp and EA SPORTS FC 26 appear when installed; test opening Recycle Bin and Windows Settings.
- [ ] Test mouse-wheel scrolling over Applications cards, chat transcript bubbles, the VICE settings drawer and other scrollable lists.
- [ ] Identify the exact File Management Settings button/page reported as unavailable; the current repository has no dedicated page with that name.
- [ ] Confirm no voice model is downloaded without an explicit Preview/Use action or setup-script opt-in.

## Acceptance rule

Do not mark Phase 2 or Phase 3 fully complete until the automated script passes and all applicable live-device checks above pass. Record any unavailable voice model or system voice rather than marking it as supported.
