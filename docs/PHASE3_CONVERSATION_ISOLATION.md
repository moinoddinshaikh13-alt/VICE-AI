# Phase 3 — Work Package A: Conversation Isolation

**Implementation branch:** `vice-reset`  
**Scope:** Phase 3 items 1–7  
**Status:** IMPLEMENTATION COMPLETE — Fast #1165 and Comprehensive #2286 passed; HP Victus target-device acceptance remains pending.

## Problem reproduced from source

The desktop window loaded all saved conversations and unconditionally assigned the first recent conversation to `active_chat_id` during startup. The Standard Mode voice request path then resolved its conversation from that active ID. Therefore, a populated recent conversation could silently become the voice context immediately after restarting VICE, even when the user had not intentionally selected it.

The voice and chat surfaces intentionally share a conversation store and broker. The defect was the startup selection policy, not a separate voice transcript store.

## Implemented correction

- Added `vice/conversation_session.py` with `find_empty_startup_conversation()`.
- At desktop startup, VICE now reuses an empty saved draft if one exists.
- If no empty draft exists, VICE creates a new empty conversation and makes that active.
- Populated saved conversations remain in the recent-chat collection and are not deleted or modified.
- Explicit recent-chat selection continues to set `active_chat_id` and reload the selected conversation.
- New Chat continues to create an empty conversation, make it active and clear the displayed chat history.
- Voice request dispatch captures the selected chat object and passes its ID to the shared broker. The response is saved back to that original conversation, not whichever chat may be selected later. If that original chat has been deleted, the response is not written into another conversation.

## Items 1–7 evidence map

| Item | Requirement | Repository evidence |
|---|---|---|
| 1 | Selected-chat continuity | `_on_recent_clicked()` updates the active ID and reloads the selected chat. |
| 2 | New Chat isolation | `_create_new_chat()` creates an empty message list and activates its new ID. |
| 3 | Voice-session isolation | Startup no longer activates a populated recent chat; it uses an empty draft or creates a fresh one. |
| 4 | Chat-switch isolation | Chat and voice requests pass the selected conversation's ID to the shared broker. |
| 5 | Restart persistence | `load_chats()` still loads saved history; populated conversations remain available for explicit selection. |
| 6 | Context reset | New Chat uses a new empty conversation; startup cannot inherit populated recent history by default. |
| 7 | Regression testing | `tests/test_phase3_conversation_isolation.py` covers startup selection, empty-draft reuse, explicit selection, new-chat creation, voice response ownership and retained history. |

## Important behavior boundary

Selecting a saved chat is an intentional user action and therefore makes that chat the context for both Chat and Standard Mode voice. Creating a new chat resets the conversation context. Switching chats while a response is in flight does not retarget that response: its captured conversation ID remains the destination.

This work does not introduce a second voice-only conversation database or duplicate transcript history.

## Validation still required

- Fast Validation #1165 passed on source SHA `9048655ed96ec387c5d13eb14b645cf94153df6d`.
- Comprehensive Validation #2286 passed all 13 jobs on branch head `f5906d1ea7e645b0c906788e39a27451ce4809d6`.
- On the Windows target device, verify startup with multiple populated chats, explicit selection, New Chat, voice requests, switching chats during inference, restart persistence and deletion of the original chat during an in-flight response.
- Confirm that the saved transcript and visible chat selection remain aligned.

**Items 1–7 are implementation- and CI-complete; device acceptance is still pending.** Hosted CI cannot prove the behavior of the user's running Windows desktop session.


## Final hosted validation — 24 December 2026

Fast Validation #1165 and Comprehensive Validation #2286 (13/13 jobs) passed after the final Phase 3 source change. The only remaining acceptance is the interactive HP Victus checklist above.
