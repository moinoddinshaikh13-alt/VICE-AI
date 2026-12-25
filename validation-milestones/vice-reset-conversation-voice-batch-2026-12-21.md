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


## First validation attempt and correction

Fast validation Run #408 and comprehensive Run #2182 exercised the implementation but exposed four test-contract mismatches:
- Two prompt tests asserted wording that was intentionally revised.
- One runtime-context test asserted the old no-argument helper signature and did not account for explicit Chat/Voice surface selection.
- One backend prompt test expected the old system prompt without the new Chat response-surface policy.

The failures were assertions only; they did not indicate Python syntax/import failures. The production behaviour was not rolled back. The affected tests were updated to assert the new intended contract in commits:
- `904aaa9f90b2769a561b95831cc34ff7979554f6`
- `c23d189e7bbde81e70c96eacd128f8f6b0a21f47`
- `554d451233aca1e11fea7d3a30db03bbd6f9c262`
- `7ce7ccc7f27dbee716d882aa350f0784809546c9`

The corrected test suite is being rerun on the current branch head. Treat the first attempt as failed, not passed.


## Second validation attempt and correction

Fast validation Run #412 ran 1,852 tests and found one remaining brittle assertion in `test_response_uses_shared_context_and_adaptive_model_selection`. It compared the entire generated system prompt and encoded the newline escapes incorrectly. The test now checks the user message, runtime snapshot, Chat surface policy and think flag independently, rather than snapshotting a large policy string.

Correction commit: `556f51cbf181c89406939301a0f7eabe28ce49dd`.

The second attempt therefore remains a failed test run. A new fast and comprehensive validation run is required on the corrected HEAD.


## Live Conversation setting validation attempt

Fast Run #421 exercised 1,858 tests and reported eight errors, all in supplied-UI tests using the lightweight `_FakeWindow`. The newly added UI status refresh method was not bound into that test double, so six existing wake-button tests and two new settings tests failed with `AttributeError`. The real UI class has the method; this was a test-fixture integration gap. The fake window now binds the real `_update_live_mode_setting_status` implementation.

The Sherpa real-model wake-word/acoustic smoke passed. The full regression run must be repeated on the corrected test fixture before this batch can be considered validated.
