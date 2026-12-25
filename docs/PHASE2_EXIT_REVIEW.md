# Phase 2 — Conversation Quality Exit Review

**Branch:** `feature/phase2-conversation-quality`  
**Base / PR target:** `vice-reset` (PR #30; draft)  
**Review status:** **Phase 2 implementation complete; testing and final acceptance pending.**  
**Scope:** Conversation continuity, context isolation, response quality, local model evaluation, voice acceptance and regression evidence.

## 1. Approved model configuration

- Default conversation model: `qwen3.5:4b`.
- Fallback model: `qwen3:4b-instruct-2507-q4_K_M`.
- The fallback must remain available. Do not remove it or change model defaults as part of evaluation.
- The acceptance harness pins the model under test and reads configuration without invoking migration-capable configuration loading. It does not download models or modify runtime settings.

## 2. Repository-side evidence already present

### Conversation context and isolation

- The desktop UI's main voice and chat paths use the active chat's message list and conversation ID. They are two interfaces to the same selected conversation, not separate histories.
- Creating a chat inserts an empty chat and makes it active; selecting a recent chat changes the active ID and reloads its messages.
- Conversation summaries are keyed by conversation ID, and the context tests include isolation checks for two conversations.
- Runtime capability facts describe process, platform and feature readiness. They are not a personal-memory retrieval mechanism.
- Automatic conversation summaries are disabled by default in the reviewed configuration. When disabled, the context builder returns bounded history without loading or generating a summary.
- These source-level findings do not replace end-to-end testing of the installed desktop application and its persistent database.

### Prompt, language and response diagnostics

- The evaluation harness uses VICE's production prompt builder and surface policies rather than maintaining a duplicate prompt.
- It records response text, prompt hash, model digest, timing and token metrics, and includes conservative flags for repeated sentences, possible continuation-prompt echo and unrequested recaps.
- The harness does not rewrite model output. Diagnostic flags are review aids, not quality verdicts.
- Hindi-to-Roman transliteration has focused unit coverage for mixed Hinglish, preserved English/punctuation/spacing, unchanged English, unknown Hindi words, conjuncts and final schwa.
- Transliteration improves script consistency; it cannot repair words incorrectly recognized by ASR or guarantee natural model-generated Hinglish.

### CI evidence at the reviewed baseline

At the earlier baseline commit `aed75bbc3d02cdd4b70d701938778c6d6ac24189`:
- VICE fast validation run #971: passed.
- VICE validation run #2259: passed.

At the final reviewed branch head `8057cce3da1e6ad6a1bd709c1ecf7eac2e6e6c5a`:
- VICE fast validation run #973: passed (2/2 jobs).
- VICE validation run #2261: passed (13/13 jobs), including Windows Python 3.11–3.14 SQLCipher/DPAPI/ACL coverage, Linux Python 3.11–3.14, dependency audit and SBOM, Android `assembleDebug`, and Windows clean-install/package smoke.
- Both final-head runs were triggered by draft PR #30 targeting `vice-reset`.
- These runs establish hosted CI success for the exact reviewed branch head. They do not execute the local Ollama model comparison or target-device voice acceptance.

## 3. Pending testing and final acceptance

The following are explicitly deferred to the target-device/model testing gate. They do not block the implementation-complete milestone, but they do block final tested/production acceptance:

- Run the local acceptance harness against the approved default `qwen3.5:4b` for Chat and Voice, Think OFF and ON, using the agreed scenario set.
- Run the same controlled scenario set against the retained Qwen3 Instruct fallback for comparison, without changing configured defaults.
- Review all responses manually for naturalness, contextual accuracy, directness, concision, language matching and honesty. A critical fabricated-memory/action/capability claim is a failure regardless of average score.
- Review diagnostic flags and latency/token metrics; record model digest, prompt hash, cold versus warm latency and completion status.
- Add or adjust prompt/runtime behaviour only when a reproducible failure is identified; add regression tests for each code correction. Do not make speculative prompt changes without a reproducible failing sample.
- Reconcile the Phase 2 tracker with the local model and target-device evidence after those checks.

## 4. Target-device acceptance (requires the user's Windows PC)

These checks cannot be certified by hosted CI or source inspection:

- Confirm New Chat begins with empty history; switching recent chats never mixes messages; restart restores the correct conversation.
- Confirm the main window and voice input continue the visibly selected conversation, and that an explicit new-chat action resets context without deleting saved chats.
- Test actual Hindi/Hinglish microphone capture, ASR transcript quality and Romanization.
- Test the Bluetooth microphone and headset removal/reconnect behaviour.
- Measure voice response latency with the approved default model loaded; verify ASR/model coexistence and available VRAM.
- Verify TTS output, interruption/cancellation and repeated voice sessions without restarting VICE.
- Confirm the assistant does not claim to remember facts absent from the active conversation or available, explicitly enabled memory sources.

Record test date, device, OS, model digest, audio device, scenario, observed result and logs. Do not include private conversation content or credentials in public CI artifacts.

## 5. Milestone decision and acceptance criteria

**Implementation milestone: COMPLETE.** The repository-side implementation and hosted CI work for this Phase 2 milestone are complete. The final branch head's fast and comprehensive CI are green.

**Testing / final acceptance milestone: PENDING.** The following remain required before claiming that Phase 2 is fully tested or production-accepted:

1. Source-level conversation routing and isolation tests pass.
2. Default and fallback model evaluations are complete and manually reviewed.
3. No unresolved critical honesty or cross-conversation contamination defect remains.
4. Hinglish/English response quality meets the agreed human rubric; any remaining model limitations are explicitly documented.
5. Target-device voice and microphone acceptance passes.
6. Full regression and required CI workflows pass on the final branch head.
7. This review and the project tracker reflect the same final evidence.

## 6. Current decision

**Phase 2 implementation is COMPLETE; testing is PENDING.** Repository-level implementation, regression coverage and final-head hosted CI are complete for this milestone. The local model comparison, manual response review and target-device acceptance have not yet been established. Keep these as explicit pending test gates; do not label them passed.

**Next phase:** proceed to canonical Phase 3 — Quick / Think / Auto — as defined in `docs/VICE_MASTER_ROADMAP.md`. The older voice-first Phase 3 heading in `docs/PHASE2_3_STATUS.md` is now identified as a legacy execution note, not the canonical phase sequence.
