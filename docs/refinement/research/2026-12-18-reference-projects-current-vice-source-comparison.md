

---

# Reference-project comparison against current VICE source (2026-12-18)

**VICE branch inspected:** `feature/vice-complete-refinement`  
**Purpose:** Verify whether useful ideas from Roamies and OpenUltron are already present in the current VICE implementation, identify real gaps, and prevent duplicate or unnecessary integrations.  
**Scope:** Targeted source comparison of voice, wake-word, TTS, Windows actions, task routing, cancellation, screenshot/OCR and related UI paths. This is not a claim that every file in either repository or all VICE modules were exhaustively audited.

## 1. Reference repositories

- **Roamies:** https://github.com/KenKaiii/Roamies
- **OpenUltron:** https://github.com/codeWithNitish01/OpenUltron

The user’s selection rule remains controlling: adopt only a technique that solves a demonstrated VICE problem or makes an existing capability simpler, faster or more reliable. Do not import either project wholesale. TypeWhisper was a separate comparison and is not one of these two repositories.

## 2. Current VICE implementation verified

The following findings were checked against the current refinement-branch source, not inferred from feature descriptions.

| Area | Current VICE source evidence | Current state |
|---|---|---|
| Wake-word | `vice/wakeword.py`: dedicated Sherpa-ONNX streaming CPU keyword spotter; exact VICE/HEY VICE phrase validation; one microphone capture owner; Core Audio endpoint resolution; WASAPI identity matching; device-change notifications; bounded stream recovery/backoff and health status | Already implemented; keep as the primary wake path |
| Speech capture | `vice/voice.py`: Silero VAD when available, adaptive RMS fallback, dynamic noise-floor estimate, 300 ms pre-roll, bounded capture, cancellation and endpoint-change handling | Several Roamies-style capture concepts already exist in VICE |
| Audio ownership | `vice/microphone_capture.py`, `vice/wakeword.py`, `vice/voice.py`, `vice/supplied_ui/voice_engine.py`: shared capture lock/ownership; wake-word and speech capture do not silently open competing streams | Existing coordination; do not add another microphone manager |
| ASR | `vice/asr.py` and `vice/voice.py`: existing Qwen3-ASR / Parakeet / Faster-Whisper routing; Faster-Whisper now resolves local cache only and refuses implicit downloads | Existing VICE provider architecture; do not copy Roamies' Rust/Parakeet stack |
| TTS cleanup | `vice/speech_text.py`, `vice/action_feedback.py`, `vice/supplied_ui/voice_engine.py`: local speech cleanup, internal executor metadata suppression, approval-aware spoken responses, Piper/Windows speech fallback | Implemented baseline; richer streaming/speakable-text handling remains a candidate |
| Windows actions | `vice/windows_control.py`: Win32 foreground HWND/PID identity checks, cancellation-aware typing and allowlisted hotkeys; `vice/supplied_ui/vice_backend.py` routes approved operations through the existing broker | Existing deterministic/Win32 path; no semantic UI Automation tree found in the inspected execution path |
| Screen/OCR | `vice/task_planner.py` and `vice/supplied_ui/vice_backend.py`: explicit approved screenshot-to-file and OCR of an existing image | Basic capture/OCR exists; live screen context, selected-region capture and semantic UI tree are not established by this source inspection |
| Cancellation | `vice/cancellation.py`, `vice/supplied_ui/vice_backend.py`, `vice/supplied_ui/main_window.py`: shared EmergencyStopCoordinator, visible Emergency Stop and generation stop controls, cancellation events propagated into execution, pending-plan rejection and sequential stop-on-failure | Already implemented at the architecture level; do not add a second stop subsystem |
| Verification | `vice/supplied_ui/vice_backend.py`: structured ActionExecutionResult, verified-result persistence, unverified-result failure, and remaining task steps rejected after a failure | Existing per-action verification; richer semantic re-observation is a possible UIA extension |
| Deterministic routing | `vice/task_planner.py` and `vice/supplied_ui/vice_backend.py`: curated website aliases and explicit single/compound app-launch paths are resolved locally before the general local-LLM task planner | Partial fast path already exists; do not create a competing router |
| Application identity | `vice/application_resolver.py` and `vice/supplied_ui/vice_backend.py`: inventory-based resolution, saved aliases, ambiguity handling and verified last-app references including HWND/PID | Strong existing foundation; general already-open-window reuse still merits a focused executor audit |

## 3. Roamies comparison

Source files inspected in Roamies `main` included:

- `voice-win/src/wake.rs` and `voice-win/src/audio.rs`
- `hands-win/src/uia.rs`, `hands-win/src/ocr.rs`
- `sidecar/speech.mjs`

### 3.1 Wake-word and speech

Roamies uses transcript-based wake-name matching with phrase-position and near-match rules, a Parakeet TDT 0.6B int8 ONNX helper, audio resampling, session phases, and separation of capture from transcription. Its helper also has tests for resampling and a model-backed wake E2E test that is opt-in/ignored unless assets are present.

VICE already has a dedicated acoustic Sherpa KWS detector rather than requiring a full ASR transcript to detect the wake phrase. VICE also already has endpoint-ID resolution, a single capture owner, device-change monitoring, retries and capture pre-roll/noise-floor logic in the speech-capture path.

**Decision:** Do not replace Sherpa KWS with transcript-based detection or replace VICE's Core Audio ownership. Keep Roamies as a benchmark reference only. A focused test may compare false accepts, missed detections, wake latency and resource use across representative noise conditions. In particular, determine whether adding a dynamic noise gate to the always-listening KWS path improves false activations without suppressing quiet wake phrases. No such change is approved by this review.

### 3.2 UI Automation and screen understanding

Roamies' Windows helper exposes a bounded semantic UIA tree, control names/types/states and supported patterns. It prefers semantic Invoke/Toggle/Select/Value operations, then uses OCR/screenshot or coordinate input only where needed. It also supports window/region capture and selected-region interaction.

VICE's inspected Windows action path currently has Win32 window identity and keyboard operations, plus explicit screenshot-to-file and OCR-from-image actions. A comparable bounded semantic UIA tree and selected-region live-screen workflow were not found in the inspected VICE modules.

**Decision: Highest-value candidate for a separate, scoped VICE design.** Evaluate a small Windows UIA adapter behind the existing WindowsActionBroker and PolicyBroker. It must not become a second agent or policy system. Revalidate HWND/PID and control identity before acting, bound tree traversal, reject stale/ambiguous controls, protect password fields, and verify edits by reading the value back. Use OCR/vision only when UIA cannot expose the relevant content. Screen capture must be explicit, user-visible and limited to the requested window/region; never enable continuous capture by default.

### 3.3 Spoken response formatting

Roamies' `SpeechText` parser streams short speakable sentence chunks and excludes or transforms headings, tables, code blocks, source lines, URLs and file paths.

VICE already has `prepare_speech_text` and `build_voice_response`, including Markdown cleanup and suppression of internal action records. The current formatter is materially simpler and does not implement the same comprehensive streaming segmentation/exclusion policy.

**Decision: Good bounded improvement candidate.** Audit the full response-to-TTS path and test whether a small speakable-text formatter can improve speech without changing the chat transcript, hiding safety/approval explanations, or speaking internal metadata. Preserve the current local Piper/Windows TTS stack. Do not add Roamies' cloud voice providers or a second TTS system.

## 4. OpenUltron comparison

Source files inspected in OpenUltron `main` included:

- `src/ultron/server/desktop_control.py`
- `src/ultron/server/pilot_mode.py`

### 4.1 UI Automation

OpenUltron uses Python Windows UI Automation to enumerate named controls and interact with them, with Win32 window discovery/focus and fallbacks. This is a potentially more language-compatible reference than importing Roamies' Rust helper, but it still has UIA availability, stale-control, focus and user-interference limitations.

**Decision:** Same narrow UIA candidate as Roamies. Compare techniques, but implement at most one VICE-owned adapter. Do not add OpenUltron's desktop-control subsystem or unrestricted Pilot agent.

### 4.2 Deterministic fast paths

OpenUltron describes handling simple local commands without a model call. VICE already resolves curated website aliases and explicit single/compound application launches before invoking the general task planner. Other supported action requests can still reach the local LLM planner.

**Decision:** Keep the current VICE routing architecture. Measure which frequent, unambiguous supported actions unnecessarily invoke the model. If a gap is demonstrated, add a bounded deterministic branch inside the existing broker flow, preserving target resolution, the centralized permission policy and postcondition verification. Do not create a second command router. Ambiguous or inferred requests must not be forced through a fast path.

### 4.3 Cancellation and verification

OpenUltron's Escape-twice/mouse-movement interruption is a user-facing affordance, while its Pilot instructions emphasize observing the new screen after a transition and not repeating a completed step.

VICE already has visible stop controls, shared cancellation state, cancellation-aware workers/executors, rejection of remaining task steps and structured action verification.

**Decision:** Do not copy the mouse-movement stop behavior or create a second cancellation manager. Keep the current Emergency Stop architecture. The useful remaining work is a failure-injection audit: cancellation during planning, waiting, input, a transition and retry; ensure no late side effects and no false completion. For future UIA workflows, re-observe after every UI transition and invalidate stale control IDs.

### 4.4 Existing-window reuse

OpenUltron checks for already-open applications/windows. VICE already has an inventory-driven resolver and persists verified application references with HWND/PID. The targeted review did not establish whether every VICE launch executor reliably reuses an already-open instance.

**Decision:** Do not copy OpenUltron's small hardcoded alias map. Audit the existing VICE launch executor and test single-instance, multi-window, packaged/UWP and stale-HWND cases before deciding whether any change is needed.

## 5. Consolidated adoption decisions

| Candidate | Decision | Reason |
|---|---|---|
| Replace VICE wake detector with transcript matching | Reject | VICE already has dedicated Sherpa KWS and Core Audio endpoint ownership; no comparative benchmark proves replacement is better |
| Add Roamies Parakeet Rust helper | Reject | Duplicates VICE's ASR providers and introduces a separate runtime/model path |
| Dynamic noise floor / pre-roll | Mostly already present; benchmark KWS-specific gap | VICE speech capture already has adaptive noise floor and 300 ms pre-roll; wake KWS path should be measured before changing |
| Bounded semantic Windows UIA adapter | Retain as highest-priority candidate | A real gap exists in the inspected VICE desktop-control path; could improve named-control interaction and verification |
| Live window/selected-region context with OCR | Retain for design and privacy review | VICE has screenshot and image OCR actions, but a live selected-region workflow was not established |
| Rich streaming speakable-text parser | Retain as bounded candidate | VICE has basic cleanup, but Roamies has more complete chunking and content filtering |
| Deterministic simple-command routing | Partial; measure remaining gap | VICE already has local app/website fast paths; avoid duplicating its router |
| Escape/mouse cancellation | Reject as implementation | VICE already has visible stop controls and shared cancellation; mouse movement can interrupt normal use |
| Fresh-state observation and no-repeat recovery | Retain as test/design requirement | VICE has per-action verification; future UIA transitions need fresh observations and stale-ID invalidation |
| Hardcoded aliases, new agent loop, scheduler, Tauri/Rust rewrite, cloud voice providers | Reject | Duplicate or conflict with existing VICE architecture and local-first constraints |

## 6. Recommended next work, in order

1. **UI Automation gap analysis:** trace the complete VICE action executor and identify the smallest set of native controls that currently fail or require fragile coordinate input. Define an adapter contract behind the existing broker and policy.
2. **Screen context scope:** map existing screenshot/OCR actions and determine the minimal explicit window/region capture workflow. Define privacy, user-visible capture state, data routing and retention before implementation.
3. **TTS formatter comparison:** create a test corpus containing code, URLs, file paths, headings, tables, lists, math, approval explanations and action metadata. Compare VICE's current formatter with the desired speakable output while preserving the original transcript.
4. **Wake-word benchmark:** retain Sherpa KWS and the existing Core Audio path. Measure false accepts, missed detections, latency and CPU across quiet speech, background noise, headset swaps and long sessions. Test any noise-floor gate only as an isolated experiment.
5. **Fast-path coverage:** measure model calls and latency for supported deterministic requests. Add no new route unless it can preserve the same resolver, risk policy and verification.
6. **Cancellation/recovery failure tests:** verify no queued or delayed side effects after cancellation, and no repeated side effect after an uncertain result.
7. **Window reuse audit:** verify the existing executor's actual behavior before changing launch semantics.

## 7. Implementation boundary and provenance

- No source code from Roamies or OpenUltron has been copied into VICE.
- No Tauri, Rust, Node sidecar, OpenUltron Pilot agent or second desktop-control framework has been integrated.
- The VICE source already contains several analogous concepts; these were implemented in VICE's own architecture and are not evidence of external code integration.
- This comparison did not change application code, tests, dependencies, models, local configuration, database schema or user data.
- No model was downloaded, no screen/microphone capture was started, and no branch was merged.
- The UIA, screen-context and TTS enhancements remain candidates for source-level design and explicit implementation prioritization, not completed features.

**Conclusion:** The most promising genuine gap is semantic Windows UI Automation, followed by a carefully scoped live-screen/selected-region workflow and richer TTS formatting. VICE's wake-word ownership, ASR routing, basic VAD/pre-roll, cancellation and deterministic app routing already contain substantial equivalents; those should be benchmarked or tested, not rebuilt.
