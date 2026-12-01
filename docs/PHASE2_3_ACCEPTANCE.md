# Phase 2 and Phase 3 target-Windows acceptance

Run scripts/verify_phase2_3.ps1 from the repository after installing dependencies.

## Phase 2 — response modes
- [ ] Quick: ask a greeting, a simple fact and a short arithmetic question; confirm the fast model is selected and extended thinking is disabled.
- [ ] Auto: ask a simple question, then a multi-step analysis; confirm the simple request stays quick and the complex request selects the reasoning path.
- [ ] Think: ask a simple question; confirm the reasoning model is preferred and extended thinking is enabled.
- [ ] Restart VICE and confirm the selected response mode persists.
- [ ] Continue a long conversation; confirm the recent-context budget prevents oversized history payloads without breaking follow-ups.

## Phase 3 — voice
- [ ] Run setup_voice_model.bat and explicitly opt in to Piper if desired.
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
- [ ] Test wake-word opt-in, microphone permission, device disconnect/reconnect and auto-speak.
- [ ] Confirm no voice model is downloaded without an explicit Preview/Use action or setup-script opt-in.

## Acceptance rule

Do not mark Phase 2 or Phase 3 fully complete until the automated script passes and all applicable live-device checks above pass. Record any unavailable voice model or system voice rather than marking it as supported.
