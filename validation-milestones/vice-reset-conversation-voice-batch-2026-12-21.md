# VICE RESET — Conversation and Voice Regression Validation

**Date:** 21 December 2026  
**Branch:** `vice-reset`  
**Base source branch:** `feature/vice-complete-refinement`  
**Purpose:** Run the repository's fast and comprehensive CI suites against the first VICE RESET conversation/voice implementation batch.

## Changes under validation

1. **Live conversational routing**
   - `vice/live_session.py` classifies substantive multi-word utterances during an explicitly active wake-word session as `CONVERSATION`.
   - The state machine accepts this category.
   - Existing direct requests, contextual follow-ups, sleep phrases and short noise-like utterances retain their distinct behaviour.
   - The shared broker and PolicyBroker remain the only action/authorization path.

2. **Voice vs Chat presentation**
   - The UI attaches `VICE_OUTPUT_SURFACE: VOICE` or `CHAT` to the current runtime facts.
   - `OllamaManager._system_prompt()` applies the corresponding concise spoken or written response policy.
   - Quick/Auto/Think selection remains independent.
   - No second model call, structured JSON response mode or TTS truncation was added.

3. **Natural conversation guidance**
   - The compact active prompt guidance now covers typos, slang, incomplete thoughts, references, one-question clarification, mood-aware acknowledgement, selective follow-ups and English/Hinglish style matching.
   - The original user prompt is preserved in `docs/VICE_CONVERSATION_LAYER_PROMPT_REFERENCE.md`.

## Focused regression coverage

- `tests/test_live_session.py`
  - Substantive statements classify as conversation.
  - Short noise remains background.
  - Conversation turns enter the response state.
- `tests/test_supplied_ui_voice_state.py`
  - Short noise is not dispatched.
  - Natural statements are dispatched through the existing live command path.
- `tests/test_supplied_ui_conversation_routing.py`
  - Natural statements bypass action planning and reach normal conversation.
  - Voice and Chat receive distinct response-surface prompt policies.
  - UI callers supply the correct output-surface marker.
- `tests/test_conversational_behavior.py`
  - Natural language, clarification, follow-up and surface guidance remain present.

## Required automated validation

1. Fast validation workflow: compile application/tests, run the full Python test suite, and run the Sherpa real-model wake-word/acoustic smoke test.
2. Comprehensive validation workflow: Linux and Windows Python matrix, SQLCipher/DPAPI/ACL tests, Android companion build, dependency audits/SBOM, Windows clean-install/package smoke.
3. Inspect all failed, skipped and flaky jobs. Do not report only the overall run status.
4. Verify the tested commit SHA equals the current `vice-reset` HEAD.

## Manual Windows acceptance still required

CI cannot establish real microphone/room/acoustic behaviour. On the HP Victus, test:
- Say “Hey VICE” once, then “I'm exhausted today”; VICE should answer naturally without another wake phrase.
- Continue with “what should I do?” and a topic change; follow-up context should remain correct.
- Say a short noise/false activation; it must not trigger a conversation.
- Speak a clear desktop command; action planning and approval must still behave as before.
- Ask a simple question in Voice and a detailed question in Voice; the former should be concise, the latter should retain requested detail.
- Compare voice phrasing with Chat for factual parity and safety.
- Stop speech and verify cancellation remains responsive.
- Listen for prosody and pronunciation using the existing configured Piper/Windows voice.

## Known limitations not covered by this batch

- No voice-triggered full-duplex barge-in.
- No sentence-level streaming TTS; TTS currently starts after the model response completes.
- No ASR confidence contract or confirmed fix for false multilingual transcriptions.
- No general web-search integration into the normal Chat/Voice broker.
- No general inspect-then-act UI Automation integration for arbitrary apps.
- No local-model quality benchmark has been run.

**Do not mark the conversation/voice workstream accepted until automated validation and physical Windows acceptance both pass.**
