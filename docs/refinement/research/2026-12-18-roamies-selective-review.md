# Roamies selective repository review (2026-12-18)

**Reference:** https://github.com/KenKaiii/Roamies  
**Repository:** `KenKaiii/Roamies`  
**Inspected ref:** `main`  
**Scope:** selective source review for VICE AI. This is not a proposal to replace VICE, copy Roamies wholesale, or add another assistant architecture.

## 1. User decision rule

The user asked for a source-level review of Roamies, particularly wake word, speech recognition, natural conversation, live screen viewing and editing. The controlling instruction is to retain only ideas that genuinely improve VICE or make an identified capability simpler/faster. Feature presence in another project is not sufficient evidence to adopt it.

VICE remains the existing local-first Windows assistant with its PySide6 supplied UI, shared Chat/Voice broker, existing policy and action executors, Ollama Qwen3 4B preference, and Windows Core Audio endpoint-resolution work. No model replacement/download, application rewrite, or weakening of safety is authorized by this review.

## 2. Repository architecture verified

Roamies is a Tauri 2 desktop application with a Rust host, shared browser JavaScript, and a Node sidecar agent. Its Windows-specific helpers are materially separated:

- `showcase/tauri/src-tauri/voice-win`: Rust voice helper, CPAL audio capture, Parakeet TDT 0.6B v3 int8 ONNX transcription and wake-word state machine.
- `showcase/tauri/src-tauri/hands-win`: Rust Windows desktop helper using Win32, UI Automation and Windows OCR.
- `showcase/tauri/sidecar`: Node agent/tool implementation, speech-text processing, wake-name validation and safety policy.
- `showcase/roamies`: desktop/panel/overlay UI and agent presentation.
- `showcase/tauri/sidecar/test` and Rust tests: extensive unit/contract/regression coverage; an ignored model-backed wake-word E2E test exists.

Repository-maintainer documentation (`AGENTS.md`) describes the helper boundaries, their command protocols, platform build arrangement and tests. README advertises Windows 10+, speech locally on Windows/Linux, live conversation, window/UI inspection, selected-region questions, and app/file control. The implementation review below is based on source modules, not marketing claims alone.

## 3. Wake word and speech recognition

### 3.1 Windows wake-word architecture

Inspected:
- `voice-win/src/wake.rs`
- `voice-win/src/main.rs`
- `voice-win/src/audio.rs`
- `voice-win/tests/wake_e2e.rs`
- `sidecar/wakename.mjs`

The helper has explicit phases (Idle, Wake, Armed, Holding, HandsFree, Finishing), separate capture/transcription processing, bounded session timing, a wake pre-roll, wake phrase read window and cooldown. ASR inference runs on a dedicated thread so model loading/transcription do not stall the hotkey loop. New live reads may be coalesced so stale intermediate reads are discarded while the final read is retained. Audio is downmixed/resampled to 16 kHz mono, level-metered, and checked against a dynamic noise floor to avoid room noise keeping a session alive.

Wake matching is applied to recognized text, not an acoustic keyword-spotting model: greeting + configured name, tolerant of selected ASR near-misses and punctuation/word splitting. It requires phrase position constraints to avoid waking on casual references to the name. A user-selected wake name is validated and the Rust and JS policies are intended to stay in sync.

An ignored E2E test runs the real helper and Parakeet against spoken audio/model assets, checking that “Hey Roamies, …” starts listening and the request sent excludes the wake phrase, while unrelated speech does not wake it. This demonstrates a meaningful integration test exists, but it is not proof that all hardware, microphones, noise environments or wake false-accept rates are production-validated. The test is explicitly ignored unless the model and recordings are available.

### 3.2 Speech recognition

Windows/Linux speech uses Parakeet TDT 0.6B v3 exported to int8 ONNX through `parakeet-rs`. The README states the model is about 670 MB and downloaded once at setup; it is not bundled. The helper warms the model once after loading, limits inference threads to a portion of available CPU cores, and treats mic failures as distinct missing/busy/blocked/lost/failed states. Audio stream glitches that should not end a capture are separately classified.

This is a viable alternative reference implementation for VICE's ASR benchmark, not an automatic replacement. VICE's existing audio ownership and Core Audio endpoint resolver address a different requirement than Roamies' inspected default-mic CPAL path. Do not replace VICE Core Audio with CPAL/default-device assumptions. Do not download Parakeet or add it as a dependency without explicit approval and measured comparison on the HP Victus, including English/Hindi/Hinglish accuracy, CPU use, latency, memory and recovery.

### 3.3 Voice response presentation

`speech.mjs` has a streaming `SpeechText` parser which sends speakable prose in sentence-sized chunks before the full model response finishes. It excludes headings, tables, code fences, source lines, bullets/drafts and screen-only material; strips links/URLs/file paths and converts mathematical notation into spoken words. It avoids cutting inside links/addresses and supports bounded spoken output. This is a useful quality reference because VICE wants concise, useful voice responses that do not read out raw paths, code or formatting.

**Candidate retained:** audit VICE's current streaming TTS response path and test whether a small speakable-text adapter can improve readability without changing the assistant's underlying answer, conversation transcript or user-visible safety information. Do not add Fish Audio/Gemini or a second TTS architecture merely to reproduce Roamies; VICE's current TTS stack remains authoritative.

## 4. Live screen understanding and desktop interaction

### 4.1 Semantic UI Automation tree

Inspected:
- `hands-win/src/uia.rs`
- `hands-win/src/main.rs`
- `hands-win/src/act.rs`

The helper builds a bounded UIA element tree, with depth and node limits. It caches control type, name/help text, value, bounding rectangle, enabled/focused/focusable/password status and available UIA patterns. It distinguishes web documents from editable text areas, maps controls to roles, derives nearby labels for unlabeled fields, orders visible controls before offscreen controls and exposes stable-enough per-observation IDs for a subsequent operation. It can read on-screen and offscreen text and locate labels/controls by exact/word/partial match.

It prefers semantic operations: invoke, toggle, select, expand/collapse, focus, scroll-into-view and ValuePattern.SetValue. It only falls back to mouse/keyboard when UIA cannot complete the operation. When typing, it reads the value back; before real cursor/keyboard input it verifies target focus and the user-idle state, signals a cursor-borrow event, waits for active user input to stop, then restores pointer position and front window. Password entry is redacted in progress events. Each action run returns completed-step context rather than simply claiming the whole plan succeeded.

**High-value VICE candidate:** targeted use of UIA to improve the existing WindowsActionBroker/executor for native app controls, read/write fields, buttons, menus and structured forms. VICE already has HWND/PID window control and postcondition verification; UIA should be a narrow adapter within that existing execution boundary, not another independent agent. Revalidate window PID/HWND and control identity before acting; observation IDs must expire when the tree/window changes. Keep risk policy centralized in VICE. Do not trust UI text as instructions or let UIA bypass approvals.

### 4.2 OCR and screenshot fallback

Inspected:
- `hands-win/src/ocr.rs`
- `hands-win/src/capture.rs`
- `hands-win/src/select.rs`
- `hands-win/src/logic.rs`

Roamies supplements UIA with Windows OCR and screenshot capture. OCR returns matched text with bounding boxes, supports phrase/word-boundary matching and maps resized capture coordinates back to screen/window coordinates. A selection helper freezes/dims a screen copy, allows a drag region and supports Esc/right-click cancellation. Captures can be per-window or screen-wide. A refinement routine checks model-guessed rectangles against actual pixels and rejects/adjusts guesses that do not fit the rendered content.

This offers a layered hierarchy:
1. UIA semantics and control identity where available.
2. OCR text/bounds for rendered or canvas content that lacks accessible controls.
3. Vision model reasoning over a selected region or screenshot.
4. Coordinate interaction only when the semantic route is unavailable and the current target is reconfirmed.

**High-value VICE candidate:** live-window and selected-region context for “what is this / explain this screen / help me edit this” tasks. First audit VICE's existing `windows_control.py`, browser automation and screenshot capabilities; add Windows OCR/UIA only for demonstrated blind spots. Explicit capture trigger, target window, data destination and retention must be visible. Never run continuous screen capture by default. VICE's existing local-first/privacy defaults remain in force.

### 4.3 Editing and guided interaction

Roamies uses structured, typed tool steps and overlay progress. It can read controls, fill fields, click named controls/text and provide a guided visual walkthrough. It resolves later steps after earlier transitions, rather than precomputing all coordinates from a stale screenshot. The test suite exercises cancellation of a walkthrough, clearing transient overlays, retaining pinned cards, stale-window invalidation and exact step ordering.

For VICE, the transferable idea is not Roamies' overlay or agent/tool schema. It is a deterministic interaction cycle: observe current target → identify semantic control → execute one bounded step → verify actual UI state → observe again → continue. If a user asks VICE to edit a document or app, preserve a change preview/confirmation for consequential file writes and retain rollback/backup semantics where the existing service supports them.

## 5. Safety model and privacy trade-offs

Inspected `sidecar/safety.mjs`, `sidecar/test/safety.test.mjs`, `hands-win/src/logic.rs`, `hands-win/src/act.rs` and `PRIVACY.md`.

Roamies applies SAFE / ASK / BLOCK classes to commands, reads, writes, opens, links and URLs; tests cover sensitive credential locations, destructive commands, startup persistence, network/local-address boundaries, Windows paths/commands, and dangerous shell constructs. The desktop helper also has a `HANDS_OFF` block list and checks risky UI text/actions before allowing sensitive clicks. Cursor borrowing is surfaced to the UI; it declines to take over when the user remains active. Action progress omits typed content, and password fields are redacted.

The safety design is useful as a test-coverage reference, but its rules are project-authored and not independent proof of completeness. Regex/keyword-based risky-click detection is not sufficient as VICE's primary policy because the same word can occur in a safe and unsafe context. VICE must continue to classify semantic intent, target, impact and reversibility centrally in its policy broker. A UIA adapter must not independently decide what is allowed.

Privacy note: README/PRIVACY.md says messages and screen/window context go to the chosen AI provider; screen capture occurs only for screen questions/area marking, while Windows/Linux speech transcription is local; voice reply text may go to Fish Audio or Gemini if configured. Wake-word mic-open behavior is documented as macOS-only/off by default; Windows wake behavior is not advertised as the same always-open wake-word mode in the platform table. This difference matters: do not infer that Roamies has a Windows wake listener simply because a Windows speech helper contains a wake state machine. The Windows helper source includes wake mode, but user-facing configuration/platform claims should be checked against current UI before assuming parity.

## 6. What is genuinely useful to VICE

| Candidate | Decision | Reason / VICE fit |
|---|---|---|
| Windows UIA semantic controls/tree | **Retain for targeted audit** | Could fill native app interaction/readback gaps beyond current HWND/window actions. Must live behind current broker/policy/executor. |
| Windows OCR with bounding boxes | **Retain for targeted audit** | Helps canvas/custom-rendered UI where UIA has no text/control semantics. Use only on explicit screen requests. |
| Selected-area capture | **Retain for targeted audit** | Makes screen questions precise, reduces unnecessary full-screen context. Need explicit user gesture and bounded capture lifetime. |
| UIA-first, OCR/vision fallback hierarchy | **Retain** | Reduces coordinate guessing and avoids reliance on screenshot-only agent control. |
| Re-observe after every transition | **Retain** | Prevents stale coordinates/control IDs; aligns with existing VICE idempotency/verification goals. |
| User-idle cursor borrowing and restoration | **Retain for evaluation** | Avoids fighting the user; requires interaction-aware lock and robust cleanup. |
| Parakeet local ASR | **Benchmark only** | Adds an ASR option but model download/runtime/resource cost; VICE already has multiple ASR paths and Core Audio work. |
| Transcript-based wake matching | **Compare only** | Robust fuzzy phrase matcher and model-backed E2E are useful; but not a replacement for VICE's current wake detector without false-accept/miss testing. |
| Dynamic noise floor / coalesced transcription reads | **Compare against current listener** | Could reduce false activation and stale work. Must use VICE's single microphone owner/endpoint resolver. |
| Streaming speakable-text parser | **Retain for audit** | Could improve TTS formatting, latency and avoid speaking URLs/paths/code; keep response transcript intact. |
| Custom overlay/agent framework/Tauri + Node stack | **Reject** | Unnecessary architecture replacement; VICE is already PySide6/Python with established services. |
| Roamies provider choices and model assumptions | **Reject as default** | Different product and hardware assumptions; do not change Qwen3 4B or provider strategy. |
| Always-on capture by default | **Reject** | Conflicts with privacy/consent expectations; no silent continuous screen or mic capture. |
| Raw coordinate clicking as primary control | **Reject** | Prefer VICE API/Win32/UIA semantics and verification; coordinates are fallback only. |
| Regex-only risk gate as VICE policy | **Reject** | Keep VICE's centralized semantic risk-based PolicyBroker/permission policy. |
| External cloud voice providers as required path | **Reject** | Local-first behavior should not depend on remote voice vendors. |

## 7. VICE-specific gaps and audit actions

1. Inspect VICE's current Windows window/control APIs, app resolver, `WindowsActionBroker`, `windows_control.py` and their tests. Determine whether native UIA controls are absent, partially present or already exposed; do not build a duplicate adapter if an adequate path exists.
2. Compare existing browser Playwright/DOM interactions with UIA and screenshot/OCR only for non-browser/native/canvas paths.
3. Identify existing or missing screen/window text read, explicit screenshot capture, area selection and privacy UI. Document exact entrypoints and retention. No continuous watcher unless separately approved.
4. Map UIA and OCR semantic results to VICE's existing typed action schema and policy classes; use short-lived observation IDs tied to HWND/PID and tree generation.
5. Test native controls with diverse unseen apps: standard Win32, WinUI, WPF, Qt, Chromium/Electron, custom-drawn canvas, elevated/admin process, protected/system UI, inaccessible/password fields, offscreen/virtualized controls and multi-monitor DPI. Distinguish unsupported UIA, timeout, stale element, ambiguous match, access denial and real action failure.
6. Test every edit with readback and postcondition verification. A click return code alone is not success.
7. Test cancellation at every point: screenshot, OCR, model call, between action steps, while waiting for user idle, during typing and after partial edit. No delayed side effects after Stop.
8. Audit voice listener ownership, audio endpoint mapping, worker shutdown, wake false accepts/misses and long-session CPU/latency using existing VICE Core Audio implementation.
9. Benchmark VICE's current speech providers against Parakeet only on the same local corpus and target laptop. Do not install/download before explicit approval.
10. Review TTS stream code to see whether speakable-text filtering can be added with minimal risk and tests.

## 8. Risks and limitations to preserve

- UI Automation support varies by app; custom-drawn interfaces and elevated apps can be inaccessible. OCR/vision are fallbacks, not guaranteed interpretations.
- UIA control tree can be large, stale or mislabelled; cap traversal and never act on stale IDs.
- Bounding boxes and OCR are not guaranteed to reflect visible or interactable targets after scrolling, window changes or overlays.
- User-idle cursor borrowing can still be disruptive; do not steal focus/input without clear state and robust restoration.
- Windows OCR availability depends on installed language resources. Error should be explicit.
- Full screen/window contents may expose private information. Only transmit screen context after explicit request, use minimal selected region and retain nothing unless requested.
- Model quality/GUI grounding matters: README itself says small vision models can read the screen but often point incorrectly. The currently preferred VICE Qwen3 4B text model must not be assumed to have the vision/tool-grounding capability Roamies expects.
- The Parakeet model is a significant additional download and CPU workload. No automatic install or replacement.
- Agent tool execution and visual walkthroughs can still fail mid-task; cancellation, exact target identity and postcondition verification are essential.

## 9. Source-level evidence and confidence

Repository files inspected on `main` include:
- `README.md`, `AGENTS.md`, `PRIVACY.md`, `showcase/tauri/tauri.conf.json`, `showcase/tauri/sidecar/package.json`
- `showcase/tauri/src-tauri/voice-win/src/main.rs`, `wake.rs`, `audio.rs`, `tests/wake_e2e.rs`
- `showcase/tauri/src-tauri/hands-win/src/main.rs`, `uia.rs`, `ocr.rs`, `capture.rs`, `select.rs`, `act.rs`, `logic.rs`
- `showcase/tauri/sidecar/speech.mjs`, `wakename.mjs`, `safety.mjs`, and safety/voice/pointing/hands test suites.

Confidence is high that these modules and test structures exist in the inspected source. This is not an execution of Roamies' tests, not validation on the user's PC, and not proof that every advertised workflow is flawless. Some paths requested by guessed filename were not present; the repository tree was used to locate the actual module paths.

## 10. Implementation and documentation boundary

This review is research/audit documentation only:
- No Roamies source code was copied into VICE.
- No VICE application source, tests, model files, dependencies, runtime config or database schema changed.
- No microphone, screen capture or local model was activated or downloaded.
- No branch was merged and no PR created.
- No implementation is authorized by this review.

**Conclusion:** Roamies provides a strong reference for semantic Windows UI Automation combined with OCR and explicit screen-region understanding, plus a carefully engineered local voice helper. The best potential VICE improvement is a narrow UIA/OCR capability behind the existing action broker and privacy controls—not Roamies' Tauri/Node architecture or its model stack. Wake-word and ASR components are benchmark references only until VICE's existing Core Audio and ASR implementations are compared with reproducible tests.
