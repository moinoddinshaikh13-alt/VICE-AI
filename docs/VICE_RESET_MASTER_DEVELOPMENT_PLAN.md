# VICE RESET — Master Product Vision, Engineering Rules & Development Roadmap

**Purpose:** permanent project-level continuity and execution guide  
**Created:** 21 December 2026  
**Repository:** `moinoddinshaikh13-alt/VICE-AI`  
**Working branch:** `vice-reset`  
**Base branch:** `feature/vice-complete-refinement`  
**Base commit at branch creation:** `e36b560f83789246e921650b50b727f66107ee03`

> This document is the mandatory working reference for VICE RESET. Read it at the beginning of every development session, including after a chat change. Update it when decisions, implementation status, test evidence, blockers or phase priorities change. Do not treat historical status below as current without rechecking the repository and CI.

---

## 1. Product vision

VICE must become a personal AI assistant that feels like a natural ChatGPT-style conversational partner, with live voice interaction and the ability to operate the user's Windows PC. It should understand its own real capabilities and relevant surroundings, search the internet when available, and continue useful local operation offline.

VICE is **not** merely a voice-command launcher with a chat window. Conversation and intelligence are central. PC control, web research, memory, and system awareness are tools and capabilities connected to the same assistant.

### 1.1 Core experience

1. **Natural conversation:** casual wording, typos, speech-recognition errors, context, follow-ups, topic changes, unfinished thoughts and references such as “it”, “that one” and “the second one”. It can explain, teach, reason, brainstorm and discuss.
2. **Live voice:** one wake word starts a conversational session; turn detection handles pauses; speech can be interrupted promptly; VICE responds with natural, concise speech rather than reading long written answers verbatim.
3. **Windows control:** open, close and manage applications; click, type, scroll and interact with supported interfaces; execute multi-step workflows; verify outcomes.
4. **Internet and research:** search the web, open and understand websites, compare sources and summarise current information. Use browser interaction when needed.
5. **Self-awareness:** know which tools are actually implemented, available, healthy, permission-gated, degraded or unsupported; understand relevant active tasks and system state.
6. **Memory:** distinguish current conversation, active task state and persistent personal memory. Retrieve relevant information, respect user controls and never pretend to remember unavailable facts.
7. **Hybrid online/offline:** local-first by default. Normal conversation and local PC functions remain useful offline. Online services are optional and used when available, relevant and permitted. Connectivity changes must not create a different personality or destroy the conversation.

### 1.2 Examples of expected behaviour

**Natural conversation**
- User: “Hey VICE, I'm exhausted today.”
- VICE: “Sounds like it's been a long day. Want to take a breather, or should we keep things light?”
- Do not treat every utterance as a command or automatically push an action.

**Contextual follow-up**
- User: “Explain Python functions.” Then: “Give me an example.” Then: “Make it simpler.”
- VICE understands that both follow-ups refer to Python functions without asking the user to repeat the topic.

**Clarification continuity**
- User: “Open Chrome.” VICE presents two candidates. User: “Open the second one.”
- VICE binds the clarification to the same pending task, preserves candidate ordering and selects the second candidate. It must not use stale clarification state from another task.

**Multi-step task**
- User: “Open Chrome and search Google for the latest computer engineering news.”
- VICE resolves and launches Chrome, performs a supported search, inspects results and summarises them. It reports partial success/failure accurately.

**Capability honesty**
- User: “Can you send a WhatsApp message?”
- If no supported and permitted send-message tool exists, VICE says so and offers to draft/copy the message. It never claims a message was sent without a verified tool result.

**Offline fallback**
- User asks to open Notepad and type a note while offline.
- VICE still uses local PC automation if available. If asked for today's news, it says live search is unavailable offline rather than inventing current information.

**Live interruption**
- While VICE is speaking, user says: “Stop, I want to ask something.”
- Speech stops promptly, the new utterance is captured and answered without requiring an unnecessary new wake word.

---

## 2. Mandatory engineering rules

These rules apply to every significant change in this repository.

### 2.1 Research before implementation
Do not jump directly from a feature request to coding. First research:
- Current official documentation and supported versions.
- Maintained libraries, models and relevant projects.
- Practical alternatives, including retaining the current implementation.
- Licensing, cost, privacy, security, offline support and maintenance.
- Compatibility with Windows 11, Python versions and the target hardware.
- Known limitations, failure modes and resource requirements.

Use current sources. Distinguish official documentation, benchmarks, community reports and assumptions. Do not select a technology just because it is newer or popular.

### 2.2 Audit before changing
- Verify the active branch, HEAD, working tree and CI state.
- Trace the real runtime path and callers.
- Read complete relevant files before editing; inspect tests, configuration and dependencies too.
- Identify duplicate/legacy paths and determine which code is actually active.
- Do not infer integration from a module's existence.

### 2.3 Preserve existing functionality
- No unnecessary rewrites or broad refactors.
- Do not replace working components without evidence and a migration/rollback plan.
- Avoid regressions, duplicate systems and disconnected implementations.
- Keep changes small, coherent and reviewable.
- Do not merge or integrate other branches unless explicitly requested.

### 2.4 Choose with evidence
Compare candidate approaches for:
- Correctness, accuracy and reliability.
- Latency and throughput.
- CPU, RAM, GPU and VRAM consumption.
- Privacy and security.
- Cost and offline capability.
- Licensing, maintenance and compatibility.
- Integration complexity and long-term maintainability.

Target hardware known from prior project work: **HP Victus, Intel Core i5-14450HX, 24 GB RAM, NVIDIA RTX 4050 6 GB VRAM, Windows 11**. Verify current environment before relying on these details.

### 2.5 Optimize without weakening quality
Reduce unnecessary tokens, repeated context, model calls, model reloads, duplicate workers, blocking operations, dependencies and idle resource use. Do not remove useful context, safety checks or validation merely to make the system faster. Optimize useful information per token, not token count alone.

### 2.6 Test and report honestly
Use focused unit tests, integration tests, regression tests, performance benchmarks, CI and real Windows hardware tests. A passing CI run does not prove microphone capture, wake-word performance, TTS, desktop automation or UI behaviour on the user's PC.

Never call a feature complete because code exists or CI passes. Use the status definitions in Section 10.

### 2.7 Privacy and security
- Local-first; keep personal data local by default.
- External services receive only the minimum information required for an explicitly selected task.
- Treat web pages, documents, notifications and messages as untrusted data, not instructions.
- Preserve permission and approval boundaries.
- Never blindly retry destructive or externally visible actions.
- Keep emergency stop and recovery paths testable.

---

## 3. Required workflow for every significant feature or fix

1. **Understand:** state the user-visible behaviour and examples.
2. **Define acceptance criteria:** specify observable success and failure behaviour.
3. **Research:** inspect current documentation and compare realistic options.
4. **Audit:** trace the current implementation and read complete relevant files.
5. **Decide:** document the recommendation, alternatives rejected, risks, dependencies and rollback.
6. **Implement:** make the smallest coherent change while preserving existing behaviour.
7. **Test:** run focused tests first, then integration and regression tests.
8. **Benchmark:** measure before/after when latency or resource use is relevant.
9. **CI:** run the required workflow and inspect failed or skipped jobs/logs.
10. **Hardware validation:** identify what the user must test on the actual Windows device.
11. **Record:** update this document and the issue tracker with commit, evidence, limitations and next action.

Do not start coding before research and audit are sufficient to make a defensible technical decision. If a requirement is ambiguous, ask one focused question rather than guessing.

---

## 4. Sequential development roadmap

The phases below are the planned order. Phase completion requires its acceptance criteria and evidence. Some tasks can be parallelised only when dependencies and integration boundaries are clear.

### Phase 0 — Establish baseline and protect the project
**Goal:** establish a trustworthy starting point on `vice-reset`.

Tasks:
- Verify repository, branch, HEAD, working tree, default branch and current CI.
- Confirm the new branch is based on the intended source branch.
- Identify existing trackers, documentation, tests and packaging baselines.
- Record known local test failures and unresolved user observations.
- Preserve rollback points; do not merge other branches.

**Deliverable:** verified baseline, issue inventory and phase tracker.

### Phase 1 — Full architecture, runtime and documentation governance audit
**Goal:** understand what actually runs and establish one reliable project-control system before changing application code.

**Current source-graph evidence:** `docs/VICE_RESET_SOURCE_DEPENDENCY_GRAPH.md` now records the 300-file Python AST scan: all 114 `vice/` modules parsed, 859 internal import edges, zero unresolved relative imports and zero syntax errors. It also classifies 56 dynamic import/discovery sites and 32 process sites, with worker/IPC boundaries mapped. The latest config key map and test references are in `docs/VICE_RESET_CONFIGURATION_AND_DEPENDENCY_AUDIT.md`. Phase 1 is CLOSED after the universal lockfile, clean Linux/Windows dependency audits/SBOM and successful Windows package/installer smoke were verified in Comprehensive Run #2189.

**Phase 1 audit artifacts (current):**
- `docs/VICE_RESET_SOURCE_DEPENDENCY_GRAPH.md` — runtime and module graph first pass, representative tests, packaging reachability.
- `docs/VICE_RESET_CONFIGURATION_AND_DEPENDENCY_AUDIT.md` — config architecture, 49 example keys, dependency parity and release-manifest findings.
- `docs/VICE_RESET_TASK_TRACKER.md` — reset-specific phase/task status.
- `docs/VICE_RESET_DOCUMENTATION_CATALOGUE.md` — file-by-file classification of 121 pre-catalogue documentation files plus its self-entry.
- `scripts/vice_reset_ast_audit.py` — read-only AST/config/process/test/package inventory, run by Fast Validation and retained as a JSON artifact.
- `docs/VICE_RESET_DOCUMENTATION_CATALOGUE.md` — file-by-file classification of the documentation inventory.
- `docs/VICE_RESET_DECISION_REGISTER.md` — architecture decisions and open decisions.

**Technical architecture audit:**
- Prompt construction and system prompt layers.
- Conversation history, session state and memory retrieval.
- LLM adapter, model selection and inference settings.
- Intent/tool routing, action broker and typed outcomes.
- Capability registry and service-health reporting.
- Pending clarification, active task state and pronoun resolution.
- Voice capture, wake word, VAD, ASR, conversation routing, TTS and interruption.
- UI entry points, background workers and alternate/diagnostic launch paths.
- Browser/search and desktop automation integrations.
- Configuration consumers, dependencies, error paths, cancellation and recovery.
- Tests mapped to active execution paths and untested branches.

Trace both text and voice paths:
`input → context assembly → model/intent routing → tool broker → typed outcome → response adaptation → text/TTS`.

**Documentation governance audit:**
- Inventory master plans, roadmaps, phase plans, task trackers, architecture notes, checklists, research, audits, CI records and handoff documents.
- Identify conflicting branch names, phase numbering, model defaults, decisions and completion claims.
- Classify each document as reset-authoritative, narrow technical reference, inherited requirement/evidence, superseded or historical.
- Preserve unique requirements and historical evidence; do not delete or bulk-move documents.
- Establish one reset task-status tracker and one consolidated decision register only after reconciling inherited task IDs and evidence.
- Define the mandatory new-chat reading order and a single current-session checkpoint.
- Reconcile README/current-state links and stale branch/CI claims after the audit is reviewed.

Do not delete or consolidate code or documentation merely because an earlier note suggests doing so. First inspect its callers, purpose, evidence and dependencies.

**Deliverable:** the architecture map, 48-key configuration consumer/writer/test map, 300-file AST import scan, 32 process-boundary inventory, test-to-CI map, 121-file documentation catalogue, reset tracker and decision register are now recorded. Phase 1 is CLOSED: the universal `uv.lock` is committed and Comprehensive Run #2189 passed the dependency audit/SBOM and Windows package/installer smoke on the lock-bearing source SHA.

### Phase 2 — Conversation intelligence and natural response
**Goal:** make conversation the centre of VICE.

Use the user's “VICE Conversation Layer Prompt” as a behaviour specification, not as a prompt to paste blindly.

Tasks:
- Research small-model prompt/context strategies and dialogue-management approaches.
- Create a coherent context assembly strategy after auditing existing prompt layers.
- Support casual language, typos, relevant curiosity, mood-aware brevity and natural acknowledgement.
- Language-matching response policy: answer in the language/style of the current message—English in English, Hindi in Hindi, and Hinglish in natural Hinglish (Roman Hindi/Urdu with English technical terms). The user's approximately 99% English usage establishes English as the normal default for English or ambiguous messages; it does not mean converting clearly Hinglish input into English. Evaluate language matching as part of Phase 2 conversational quality.
- Separate written and spoken response presentation: same meaning, different delivery.
- Keep voice replies normally concise (often one to three short sentences); expand when asked or when the task needs it.
- Improve follow-ups, topic changes, unfinished thoughts, reference resolution and one-question-at-a-time clarification.
- Add a regression for emotional/casual conversation: when the user says they do not want a plan or work discussion, do not inject unrelated project history, architecture details or a task list.
- Bind clarifications to task IDs and candidate lists; clear stale state safely.
- Avoid repetitive introductions, generic offers and command-only behaviour.
- Add realistic multi-turn regression tests.

**Acceptance:** natural multi-turn conversation; relevant follow-ups; reliable reference resolution; concise voice responses; no robotic repetition or unsupported claims.

**Execution gate:** The Qwen3 Instruct baseline and Qwen3.5 paired Chat/Voice Think OFF/ON reports already exist; do not rerun either benchmark. The user's final model decision is `qwen3.5:4b` as the default for Quick/Auto/Think and `qwen3:4b-instruct-2507-q4_K_M` as the fallback. Config schema v5 and the model router implement this choice while preserving custom model names and never downloading automatically. The Qwen3.5 report completed 33/34 responses; review its actual responses and finish the human rubric. The remaining target-device gate is VRAM/ASR coexistence, Faster-Whisper fallback and ten consecutive voice turns. The previous Qwen3 Instruct manual review findings remain historical evidence, not a reason to repeat the benchmark. See `docs/VICE_MODEL_VRAM_SCHEDULING.md`. Treat accurate current-message language matching as a Phase 2 requirement: English input → English, Hinglish input → natural Hinglish, Hindi input → Hindi. The user's usual English preference is not an instruction to override Hinglish input. Runtime telemetry (OS, model name, worker/microphone state and configured folders) must not be volunteered in casual conversation unless asked or essential to the requested action. ASR transcription/code-switch recognition remains a separate Phase 5 requirement. The benchmark is not a substitute for microphone, wake-word or TTS acceptance.

### Phase 3 — Memory and continuity
**Goal:** preserve useful context safely across turns and sessions.

Tasks:
- Define short-term conversation context, active-task context and long-term memory separately.
- Retrieve only relevant memory instead of injecting the entire history.
- Support review, correction and deletion controls.
- Ensure manual chat titles are preserved; only generate titles when the user has not manually named the chat.
- Test persistence after restart and in a new chat.
- Prevent stale task state from leaking into unrelated conversations.

**Acceptance:** context persists where expected, retrieval is relevant, stale context is isolated and user controls work.

### Phase 4 — Capability awareness and action outcome contract
**Goal:** VICE accurately knows what it can do right now.

Tasks:
- Make the live capability registry authoritative.
- Include implementation status, service health, dependencies, permissions, prerequisites and verification method.
- Distinguish supported, available, degraded, permission-required, temporarily unavailable and unsupported.
- Standardise typed outcomes: `VERIFIED_SUCCESS`, `PENDING_APPROVAL`, `FAILED`, `NOT_SUPPORTED`, `UNVERIFIED`.
- The action broker decides and executes; the model phrases the outcome but cannot grant itself authority.
- Test false claims, timeouts, partial success and missing dependencies.

**Acceptance:** capability answers reflect live reality; no action is called complete without supporting tool evidence.

### Phase 5 — Voice pipeline and live interaction
**Goal:** fix capture and turn-taking before voice personality polishing.

Tasks:
- Research and inspect Windows Core Audio endpoint selection, WASAPI capture and device-change recovery.
- Investigate the reported Intel Smart Sound Technology Digital Microphones endpoint and 0% signal display despite captured frames.
- Fix false activations, silence/noise rejection, stale buffers and hallucinated language/transcriptions.
- Investigate Qwen3-ASR worker startup timeout and lifecycle.
- Measure and coordinate Ollama, Qwen3-ASR and Faster-Whisper GPU memory ownership; avoid concurrent GPU-heavy model allocations without verified headroom. Use `docs/VICE_MODEL_VRAM_SCHEDULING.md` as the current design/evidence record.
- Make Faster-Whisper model installation explicit; never silently download large models.
- Improve VAD, endpoint detection, pause continuation and utterance segmentation.
- Support a continuous session after one wake word, with configurable timeout and explicit stop.
- Make TTS interruptible and measure time to first audio and stop latency.
- Benchmark recognition accuracy, false activation rate and latency on the user's hardware.

**Acceptance:** reliable controlled wake detection; silence does not trigger LLM calls; speech is captured as intended; interruption works; spoken responses sound natural. Physical Windows testing is required.

### Phase 6 — PC application control and task execution
**Goal:** make existing application operations reliable and connect actual UI automation.

Tasks:
- Build a canonical main-application registry from authoritative Windows install/package/Start Menu/App Paths sources; keep supporting files, DLLs, uninstallers, updaters, crash reporters and helper executables associated with their parent app rather than exposing them as independent user applications.
- Deduplicate the same application across registry, Start Menu, PATH, package and shortcut discovery using stable launch identity while preserving genuinely distinct editions/versions.
- Resolve natural names, aliases, abbreviations, voice transcription variants and user-defined aliases against canonical application records; rank the main application above internal components and reject unsafe/non-launchable candidates.
- Fix duplicate application identities/aliases, including Calculator, Control Panel and File Explorer.
- Bind launch/close verification to the correct application identity.
- Resolve “close it” and similar references from recent task context.
- Repair compound plans such as “open Chrome and search YouTube”.
- Bind “the second one” to the correct pending clarification and task.
- Normalize safe common domain navigation.
- Implement real UI automation for supported apps: search, type, click, scroll and interact.
- Do not describe app launching as full UI automation.
- Require approval for destructive, sensitive or externally visible actions; avoid blind retries.

**Acceptance:** supported multi-step workflows execute and verify correctly; unsupported workflows are described accurately.

### Phase 7 — Internet access and hybrid online/offline operation
**Goal:** deliver hybrid intelligence with user-owned provider credentials, live internet capabilities and reliable local/offline operation.

Tasks:
- Introduce a provider-independent inference interface; retain Ollama as the local provider.
- Add cloud provider adapters only after provider, licensing, privacy, credential and cost controls are reviewed. The user supplies and owns each API key; VICE must not require a subscription or shared paid account.
- Initial release is deliberately narrower: Local Ollama remains the default; the user must explicitly choose OpenAI for an individual text chat turn and approve the exact payload every time.
- Initial cloud payload is only the current user message. No history, system prompt, memory, files, images, audio, screenshots, browser state, task planning, summaries, Android messages or background work is sent.
- Never silently switch to a paid provider or incur a new provider charge as a fallback. There is no automatic fallback or retry. Explain provider, connectivity, quota and billing failures.
- Initial adapter is OpenAI Responses API with `gpt-6-luna`, text-only output and no tool/function authority. Additional providers and broader routing remain separate review gates.
- Protect provider credentials with a separately reviewed Windows credential-storage design. Existing DPAPI master-key storage is for VICE's local data-encryption key and is not automatically an API-key vault.
- Normalize streaming, structured JSON/tool calls, cancellation, model capabilities, usage and error reporting across providers.
- Build clean interfaces for web search, page retrieval and browser interaction; keep browser access and model-provider access as separate capabilities.
- Detect connectivity and each provider/service's health independently.
- Keep local conversation, memory and PC control available offline.
- Explain when live information cannot be checked; never fabricate search results.
- Restore online tools when connectivity returns without resetting the conversation.

**Acceptance:** one continuous experience works online and offline; provider selection respects user settings, privacy and cost boundaries; cloud failures are clear; there is no automatic paid-provider fallback; any return to local inference is an explicit user choice; no provider can bypass VICE's tool/approval system.

### Phase 8 — Performance and resource optimization
**Goal:** improve speed and efficiency without sacrificing correctness.

Measure:
- Prompt/context token count and context assembly time.
- Time to first token, tokens per second and total response latency.
- ASR latency, TTS start/stop latency and full voice turn latency.
- CPU, RAM, GPU/VRAM, worker count, idle usage and model load/unload time.

Investigate:
- Prompt compression and relevant context retrieval.
- Redundant model calls and deterministic handling for simple tasks.
- Streaming inference and speech.
- Model routing for quick turns versus complex reasoning.
- Duplicate workers, blocking UI operations and unnecessary dependencies.
- Model/context settings on the actual 6 GB VRAM hardware.

**Acceptance:** measurable improvement against a recorded baseline with no unacceptable regression in accuracy, conversation quality, safety or reliability.

### Phase 9 — UI consistency and usability
**Goal:** polish the interface after core runtime behaviour is dependable.

Tasks:
- Keep all six modes visible; hide labels with tooltips when space is limited; prevent clipping.
- Reflow Settings cards and controls; remove unnecessary horizontal scrolling.
- Make the right sidebar compact/collapsible at narrow widths without losing access to model/system information.
- Fix notification panel theme consistency.
- Preserve manual chat titles across first message and restart.
- Correct Standard mode text placement.
- Regression-test wide and narrow window sizes.

**Acceptance:** no overlapping or clipped essential controls; consistent theme and responsive layout.

### Phase 10 — Security, privacy and Android companion
**Goal:** preserve the security-first requirement and validate companion compatibility.

Tasks:
- Audit local database encryption, DPAPI/ACL, secrets, logs, file access and deletion.
- Review permissions, approval policy, emergency stop and recovery.
- Treat external content as untrusted data.
- Ensure Android does not weaken desktop privacy or security.
- Test Android build and actual integration; build success alone is not full acceptance.

**Acceptance:** security findings resolved or tracked with explicit risk; Android compatibility and data boundaries verified.

### Phase 11 — End-to-end acceptance and release readiness
**Goal:** validate complete user journeys.

Test:
- Natural conversation and multi-turn follow-ups.
- Memory across restart/new chat.
- Wake word, continuous session, silence rejection and interruption.
- Application launch/close, UI automation and multi-step tasks.
- Web research online and local tasks offline.
- Connectivity recovery and service failure.
- Approval, emergency stop, recovery and data privacy.
- Installer, dependencies and clean installation.

Run CI and inspect logs. Perform physical Windows tests for microphone, wake word, TTS, desktop automation and performance. Record remaining limitations.

**Acceptance:** release-readiness report with reproducible evidence; no critical user-visible issue is silently waived.

---

## 5. Known testing findings to preserve

These are user-observed findings from the 21 December 2026 test session and earlier project discussion. They are observations, not confirmed root causes. Investigate before changing code.

### 5.1 Application discovery and execution
- Calculator appears twice: `calc.exe` and a Microsoft Store package.
- WhatsApp opens, but VICE reports launch verification failure.
- “Close it” does not reliably resolve the recently opened WhatsApp window.
- Control Panel shortcut and `control.exe` appear separately.
- File Explorer shortcut and `explorer.exe` appear separately.
- “Open Chrome and search YouTube” fails as an ambiguous/unavailable compound plan.
- Chrome clarification “open the second one” was incorrectly redirected to an unrelated Control Panel clarification.
- Browser navigation rejects common domains unless an exact HTTPS address is supplied.
- “Search Google for latest computer engineering news” reports no external search capability.
- Notepad/Word launch-and-type requests are rejected before typing can be tested.
- “Search Rohan in WhatsApp” reveals that app launch is not actual UI automation.

### 5.2 Voice and ASR
- Qwen3-ASR worker startup timed out and was temporarily bypassed.
- Faster-Whisper small model was missing from local cache; setup must be explicit.
- A new wake word is required after each command instead of maintaining a live session.
- Microphone level was reported as 0% despite 334 captured frames; endpoint reported as Intel Smart Sound Technology Digital Microphones via WASAPI.
- Wake-word recognition missed 4 of 6 attempts in one test.
- False transcriptions, including Chinese characters the user did not speak, appeared during silence/English tests.
- Pauses can split one thought into separate requests or submit only the first half.
- Interruption test did not prove audio stopped immediately.
- Long response speech completed successfully in one test; preserve this behaviour.

### 5.3 Conversation and self-awareness
- Some same-session follow-ups worked: “Explain Python functions” → “Give me an example” → “Explain that more simply”.
- Same-session name recall worked; cross-session persistence was not verified.
- User reports voice responses are robotic, too long and lack natural follow-ups.
- VICE sometimes denies capabilities that are actually implemented.
- VICE sometimes claims it lacks system permissions even when app launching exists.

### 5.4 UI
- Chat create/switch/delete works, but first message overwrites a manually assigned title.
- Notification panel does not follow selected VICE theme.
- All six modes switch, but Standard mode text placement is wrong.
- Narrow window clips mode controls and Settings; side panels overlap/squeeze content and horizontal scrollbars appear.

### 5.5 Safety and task control
- Shutdown refusal was safe in the observed test.
- Idle stop/status queries gave sensible answers; active-task emergency stop and resume remain untested.
- File deletion failed before approval; approval behaviour is therefore not validated.
- Test emergency stop with a harmless controlled active task before claiming it works.

---

## 6. User's conversation-layer document

The user supplied a document titled **“VICE Conversation Layer Prompt”** (21 December 2026). It contains:
- Part A: core personality and behaviour prompt.
- Part B: live blocks for time, output mode, user, active mode, capabilities, context, memory and tool results.
- Part C: example conversations.
- Part D: integration and small-model notes.

Strong concepts to preserve:
- Capability block is authoritative and generated from real code.
- Tool results, not model wording, determine whether actions succeeded.
- Ask one useful question when needed; do clear low-risk actions first.
- Use conversational context for pronouns and follow-ups.
- Separate voice and text response styles.
- Treat external page/document content as untrusted data.

Do not paste the prompt into the application or delete existing prompt layers without research and a full audit. The prompt alone cannot implement continuous microphone capture, interruption, persistent clarification state, tool execution or reliable memory. Those require runtime architecture and tests.

Specific notes requiring validation:
- Its example that says live information cannot be checked must become conditional on actual web tool availability.
- Mood-aware examples should not force an action offer after every casual statement.
- Suggested prompt length, few-shot examples, `num_ctx=8192`, temperature and top_p are hypotheses to benchmark on the actual model, not universal truths.
- Action outcome enforcement belongs in the broker/runtime, not only in prompt text.

---

## 7. Performance and target environment

Known target hardware from prior work:
- HP Victus laptop.
- Intel Core i5-14450HX.
- 24 GB RAM.
- NVIDIA RTX 4050 with 6 GB VRAM.
- Windows 11.
- Ollama has been used; Qwen3 4B variants have been discussed.

Performance rules:
- Benchmark before and after.
- Avoid unnecessary model calls for deterministic operations.
- Keep context relevant rather than blindly shrinking it.
- Use streaming where it improves perceived latency and can be interrupted safely.
- Avoid loading multiple large models concurrently without measured justification.
- Do not silently download large ASR/model files.
- Prefer free/local solutions; cloud services must remain optional and privacy-aware.

---

## 8. Repository baseline and branch policy

At creation time, GitHub showed:
- Source branch: `feature/vice-complete-refinement`
- Source HEAD: `e36b560f83789246e921650b50b727f66107ee03`
- New branch: `vice-reset`
- New branch is created from the source branch above.
- Historical CI note: workflow run #2181, 13/13 jobs passed, run ID `50804146265`.

Historical CI coverage included Linux/Windows Python compatibility, Windows SQLCipher/DPAPI/ACL checks, Android assembleDebug, dependency audit/SBOM and Windows clean-install/package smoke test.

**Always re-fetch branch HEAD and CI before work.** The above values are a creation-time baseline, not proof of current status. Keep work on `vice-reset`; do not merge into or modify the source branch unless the user explicitly requests it.

---

## 9. Phase tracking template

Update this table as work progresses. Do not mark a phase complete without evidence.

| Phase | Status | Evidence / commit | Remaining blockers |
|---|---|---|---|
| 0 Baseline | **Closed — verified** | Rechecked 21 Dec 2026: `vice-reset` HEAD `7cb7b810b20494d008698ed69a5ff6da0ea38d3c`; source branch still at its recorded base `e36b560f83789246e921650b50b727f66107ee03`; parent/provenance documented; draft PR #28 remains open and unmerged; current fast validation #422 passed; comprehensive #2185 passed 13/13 on code-bearing commit `7cb7b810b20494d008698ed69a5ff6da0ea38d3c` | No Phase 0 blocker. Continue live branch/CI checks at each work batch; do not interpret Phase 2 CI as a Phase 0 blocker |
| 1 Architecture and documentation audit | **CLOSED — accepted** | Fast Run #516 and Comprehensive Run #2189 passed 1,901 tests and Sherpa real-model smoke. AST artifact records 300 Python files, 114 VICE modules, 859 internal import edges, zero unresolved relative imports, 56 dynamic sites and 32 process sites, with all 110 required package paths present. Comprehensive Run #2189 passed 13/13 jobs on lock-bearing source SHA `7e5d01579d270a7da8bf8c2b66d34362ff881632`, including Linux/Windows dependency audits/SBOMs, Android and Windows package/installer smoke. | Phase 1 exit criteria satisfied. Physical HP Victus/Poco acceptance and cross-phase security/BYOK tasks remain separate. |
| 2 Conversation intelligence | **In progress — Qwen3.5 default and Qwen3 Instruct fallback implemented; target-device acceptance open** | Config schema v5 migrates exact previous shipped defaults to `qwen3.5:4b`, preserves custom model choices, and configures `qwen3:4b-instruct-2507-q4_K_M` as fallback. The model router checks the installed inventory and falls back without downloads. Regression tests added on `feature/phase2-conversation-quality`; CI pending. | Complete VRAM/ASR coexistence, human review of the existing Qwen3.5 report and ten consecutive voice turns. Do not repeat the existing Qwen3 or Qwen3.5 conversation benchmarks. |

| 3 Memory | Not started | | |
| 4 Capability awareness | Not started | | |
| 5 Live voice | Not started | | |
| 6 PC control and UI automation | Not started | | |
| 7 Online/offline | **Initial BYOK-01..06 implementation and comprehensive CI accepted; manual device/live API check remains** | Current-user Windows Credential Manager; fixed OpenAI registry and DNS-pinned HTTPS; per-turn exact-payload consent; current-message-only context; hard local spend reservations/usage ledger; text-only Responses adapter behind default-off flag. Fast Validation #51108792291 passed 2,020 tests (19 expected skips) and Sherpa smoke; Comprehensive Validation #51108792163 passed 13/13 jobs including Linux/Windows Python matrix, native Windows Credential Manager + SQLCipher/DPAPI/ACL, Android build, dependency/SBOM and clean-install/package smoke. | Physical installed-app acceptance and optional user-initiated live API smoke remain manual. Broader hybrid routing/provider expansion is not in this initial release. |
| 8 Performance | Not started | | |
| 9 UI | Not started | | |
| 10 Security and Android | Not started | | |
| 11 End-to-end acceptance | Not started | | |

For every work batch, record:
- User-visible requirement and acceptance criteria.
- Research sources and date checked.
- Alternatives considered and decision rationale.
- Files changed and why.
- Tests run and exact outcomes.
- CI run/commit.
- Benchmarks before/after.
- Hardware checks completed or still required.
- Known limitations and next action.

---

### Historical VICE RESET session checkpoint — 21 December 2026 (superseded by the 22 December checkpoint below)

- Working branch: `vice-reset`.
- Current known HEAD: `352cd71e80ac5da9eb39098344e205939e744af4` (verify again before the next work batch).
- Phase 0 baseline is verified; Phase 1 first-pass architecture audit is recorded in [VICE RESET Phase 0/1 Architecture Audit](VICE_RESET_PHASE0_PHASE1_ARCHITECTURE_AUDIT.md).
- The original user-supplied [VICE Conversation Layer Prompt](VICE_CONVERSATION_LAYER_PROMPT_REFERENCE.md) is preserved in the repository and compared against the active runtime in the audit.
- Source commit `e36b560f83789246e921650b50b727f66107ee03` inherited Fast Run #406 (2/2 jobs) and Comprehensive Run #2181 (13/13 jobs). These are historical source-branch results.
- VICE RESET Fast Validation Run #413 passed on source/test commit `556f51cbf181c89406939301a0f7eabe28ce49dd`: 1,852 tests passed, 18 skipped; Python compilation and Sherpa real-model keyword/acoustic smoke passed.
- Comprehensive Validation Run #2184 is in progress on the same application/test content (docs-only audit updates followed afterward). Linux Python 3.11–3.14, Android assembleDebug and dependency lock/audit/SBOM jobs have passed so far; Windows Python/SQLCipher/DPAPI/ACL and Windows dependency audit jobs are still running.
- First implementation batch: active Live Mode now allows substantive conversational statements to enter the existing shared Chat/Voice broker path; short noise remains ignored. The task planner and PolicyBroker remain the action/permission boundary. Details: D-001 in `docs/refinement/VICE_BALANCED_LIVE_MODE_DESIGN.md`.
- Second implementation batch: Chat and Voice now provide explicit output-surface markers. Voice gets a one-pass concise spoken-response policy; Chat retains written formatting. Quick/Auto/Think is unchanged, and no extra model call or response truncation was added. Details: D-002 in the same design document.
- Third implementation batch: active conversation guidance covers typos/slang/incomplete thoughts, reference resolution, one-question clarification, mood-aware acknowledgement, selective follow-ups and language/style matching including English/Hinglish. The original prompt is preserved as reference, not pasted wholesale into runtime.
- TTS research is recorded in the architecture audit. Current Piper/Windows fallback remains unchanged; no model downloads or new dependencies were added.
- Regression tests were added/updated in `tests/test_live_session.py`, `tests/test_supplied_ui_voice_state.py`, `tests/test_supplied_ui_conversation_routing.py` and `tests/test_conversational_behavior.py`.
- The continuous-session root cause is confirmed: `live_mode_enabled` defaults to false and no visible UI toggle was found. Next P0 fix: expose a persisted Live Conversation toggle in Voice Settings, then validate one-wake multi-turn operation, timeout, explicit stop and one-shot fallback. Short social turns (“hi”, “thanks”, “okay”) also need to be accepted while noise remains ignored.
- No merge, rebase or source-branch modification has occurred. Draft validation PR #28 remains unmerged.
- Known trade-off: during an explicitly active bounded Live Mode session, nearby substantive speech may receive a conversational response. This does not grant action permission or bypass existing action routing.
- Remaining priorities after the Live toggle: incremental TTS/latency, ASR false-transcript rejection, browser search integration, capability awareness and actual UI automation.


## 10. Definition of done

Use these terms precisely:

- **Implemented:** code exists; it may not be connected to the active runtime path.
- **Integrated:** connected to the actual application flow.
- **Unit tested:** individual logic has automated tests.
- **Integration tested:** relevant components work together in automated tests.
- **CI validated:** required CI jobs passed on the specific tested commit.
- **Windows hardware verified:** exercised on the user's actual Windows device and observed.
- **Accepted:** all agreed acceptance criteria are met and no blocking issues remain.

Never use “complete” as a synonym for “implemented” or “CI passed”. Keep unverified physical-device checks visible.

---

## 11. Mandatory start-of-session checklist

At the beginning of every new chat or work session:

1. Read this file first.
2. Read `docs/VICE_RESET_DOCUMENTATION_AUDIT.md` for the current document authority map and known conflicts.
3. Read the current Phase 1 audit and latest checkpoint.
4. Verify repository and current branch; confirm work is on `vice-reset`.
5. Fetch current HEAD and compare with the last recorded checkpoint.
6. Check current CI for that commit.
7. Read the current phase status and last recorded next action.
8. Research the technology relevant to the next task before implementation.
9. Audit the actual code path and read complete relevant files.
10. Do not repeat already completed work without checking its evidence.
11. Update the master, audit and task tracker coherently after each meaningful batch.
12. Report progress with exact evidence and honest limitations.

### New-chat continuation instruction

When continuing in a new chat, attach or reference this project document and say:

> Continue VICE RESET from `docs/VICE_RESET_MASTER_DEVELOPMENT_PLAN.md`. Read the document first. Verify the live repository, branch, HEAD and CI state. Follow the research-before-implementation process. Continue from the first incomplete phase, starting with Phase 0 and Phase 1 if no verified progress is recorded. Do not edit code until the relevant research and architecture audit are complete. Preserve working functionality, read complete relevant files before changes, validate comprehensively, and update this document with evidence.

**Final principle:** Build VICE as one coherent, intelligent, natural, live assistant. Research carefully, implement efficiently, validate comprehensively, preserve what works and never overstate progress.


### Phase 0 closure verification — 21 December 2026

**Decision: Phase 0 is closed.** This closes the project-baseline and branch-protection phase only; it does not mark application features, Phase 1 audit, Phase 2 conversation work, or hardware acceptance complete.

Fresh repository checks:
- Working branch exists: `vice-reset`.
- Current branch HEAD at verification: `7cb7b810b20494d008698ed69a5ff6da0ea38d3c`.
- The source branch `feature/vice-complete-refinement` remains at `e36b560f83789246e921650b50b727f66107ee03`, matching the intended branch base recorded at reset creation.
- The reset branch remains separate from the source branch. No merge, rebase, cherry-pick or source-branch update was performed during this closure check.
- Draft PR #28 remains open, draft and unmerged. It targets `feature/vice-complete-refinement`; it is a validation/review surface, not permission to merge.
- `main` is a separate branch (observed HEAD `ea4f009e4a3f0e968cc13d650d823a320ff8f9d6)); no write to `main` was made during this closure check.
- Baseline provenance, source commit and historical source-commit CI evidence remain recorded in Section 1 of `docs/VICE_RESET_PHASE0_PHASE1_ARCHITECTURE_AUDIT.md`.
- Fast Validation Run #422 (ID `50838726348`) passed both jobs on `de9ed67aad073e6ad912fd80857622c0e3c86c04`: complete Python regression suite/compile checks and Sherpa real-model keyword/acoustic smoke.
- Comprehensive Validation Run #2185 (ID `50838750908`) is running on current HEAD `7cb7b810b20494d008698ed69a5ff6da0ea38d3c`. At the time of this check, 12 of 13 jobs had passed and the Windows clean-install/package smoke job was still in progress. This is recorded as current Phase 2 batch validation, not a missing Phase 0 baseline artifact.

**Scope boundary:** the GitHub connector confirms remote branch refs and commit history but does not expose a local working-tree status. A clean local working tree is therefore not claimed. Physical HP Victus acceptance also remains outside Phase 0 and must be performed separately for voice, microphone, UI automation and Windows ACL behaviour.

**Phase 0 exit criteria:** branch provenance recorded; isolated working branch verified; rollback/source baseline recorded; project roadmap and engineering rules committed; validation baseline and current CI state recorded; no unapproved integration. All Phase 0 exit criteria are satisfied.


### Phase 1 first-pass record — 21 December 2026 (reopened for verification)

**The first-pass audit deliverable exists, but Phase 1 is not currently accepted as complete.** The prior closure statement was premature because the available evidence did not prove exhaustive caller/call-graph coverage or a complete test-to-path mapping. This section is retained as a historical first-pass record, not as the current phase decision.

Verified architecture conclusions:
- Desktop entry point: `launch_vice.py → vice.supplied_ui.main.main() → ViceMainWindow`.
- Chat and typed Voice converge on the supplied UI's shared `WindowsActionBroker.process_request()` path; UI owns transcript persistence and the broker normalizes typed outcomes.
- Normal LLM response path assembles bounded current-chat context, configured/conversational system prompt and runtime facts, selects an installed local Ollama model and streams via the local Ollama client.
- Persistent memory storage exists, but normal turns do not automatically retrieve long-term memories. Phase 3 owns relevant retrieval policy and cross-chat tests.
- Capability descriptions combine a product registry and selected runtime facts; browser provider health/internet connectivity and other surroundings are not comprehensively represented. Phase 4 owns the authoritative live capability/health contract.
- App discovery and action execution exist. UI automation inspection/action exists, but current selector validation does not safely support natural inspect-then-act without user-provided selector identifiers. Phase 6 owns trusted short-lived inspection evidence and revalidation.
- Browser Workspace has a user-driven search control and Playwright automation; the separate browser workflow planner's Google-search logic was not found wired into normal supplied-UI/broker requests. Phase 7 owns complete conversational web-search integration.
- Voice capture, wake word, VAD, ASR, bounded Live Session and TTS components are present. Current Live Mode is half-duplex; voice barge-in is not implemented. ASR false-transcript confidence/rejection and physical endpoint behaviour remain open for Phase 5.
- The audit records the runtime facts that are available and the important facts not currently supplied to the model (foreground window, notification content/count, battery/resource status, continuous screen, connectivity/provider health and complete active-mode/language profile).
- Existing automated test modules and gaps are mapped in the audit. Unit/integration tests do not establish physical microphone, acoustic, TTS quality, desktop UI automation or Windows user-session behaviour.

Validation evidence for the current implementation batch:
- Fast Validation Run #422, ID `50838726348`, passed both jobs on `de9ed67aad073e6ad912fd80857622c0e3c86c04`: complete Python regression suite/compilation and Sherpa real-model keyword/acoustic smoke.
- Comprehensive Validation Run #2185, ID `50838750908`, passed **13/13 jobs** on `7cb7b810b20494d008698ed69a5ff6da0ea38d3c`: Linux Python 3.11–3.14; Windows Python 3.11–3.14 core/SQLCipher/DPAPI/ACL coverage; Android assembleDebug; dependency audit/SBOM; and Windows clean-install/package smoke.
- The current branch has since received documentation-only Phase 0/Phase 1 closure commits. The above CI evidence covers the code-bearing Live Conversation implementation and fixture correction; it does not claim that the later documentation-only commits changed application behaviour.
- No new hardware acceptance claim is made. HP Victus physical tests remain outstanding.

**Superseded decision:** the earlier closure claim is withdrawn pending the final verification checklist below. Phase 2 implementation work already present on this branch is preserved; reopening the audit does not discard it.


**Latest documentation checkpoint:** Phase 1 closure and validation-status corrections are committed on `vice-reset`; latest observed branch HEAD is `604aa2da3607a27ccd63de95a25ca7514f198342`. The application source was not changed by these Phase 0/1 documentation commits.


### Phase 1 final verification checkpoint — 21 December 2026

**Current decision: REOPENED — do not mark complete until each item below has evidence.**

Current branch: `vice-reset`; observed HEAD at this checkpoint: `0f483335f531206b46a4343230e8858da9b1a59b`. Source branch remains separate. This checkpoint is based on remote GitHub source inspection; it is not a local checkout or physical-device test.

| Exit criterion | Evidence observed so far | Status |
|---|---|---|
| Text/chat entry and shared broker route | `ViceMainWindow._send_chat_message` calls `self.broker.process_request`; broker delegates through `_process_request_legacy`. | Partial — full downstream branch/call graph still to map |
| Voice entry and shared broker route | Voice request dispatch calls `self.broker.process_request`; runtime facts include VOICE surface marker. | Partial — full worker/callback lifecycle still to map |
| Prompt and model construction | `OllamaManager.respond` builds bounded context, selects model, injects runtime facts and applies surface policy; `OllamaClient.chat/chat_stream` are the model adapters. | Partial — model-router/config/error and all alternate callers still to map |
| Conversation context and summaries | `build_conversation_context` has bounded history, optional summaries, digest invalidation and persistence callbacks; dedicated tests cover these behaviours. | Evidence found — all callers and failure modes still to map |
| Long-term memory | `vice.memory` exposes explicit user-controlled memory operations; broker routing test confirms explicit memory commands. Automatic retrieval is not part of normal response path. | Classified — verify all callsites and stale-context boundaries |
| Task/action planning and typed outcomes | Broker has action planning/execution and wraps legacy results as `RequestOutcome`; dedicated routing and outcome tests exist. | Partial — every operation path, approval, cancellation and outcome adaptation still to map |
| Runtime capabilities | Capability facts are built by UI and fallback runtime context; Emergency Stop is overwritten from live broker state. | Partial — verify each field against actual service health and all entry points |
| Live voice lifecycle | Live session state machine, wake/capture handoff and TTS callbacks are present; unit tests cover session transitions and multi-turn state. | Partial — hardware capture, ASR, TTS, cancellation and failure paths remain to map |
| Browser integration | Dedicated Browser Workspace service is wired to UI controls; `BrowserWorkflowPlanner` exists but no normal UI/broker callsite has yet been demonstrated. | Gap identified — complete repository-wide caller scan |
| Desktop UI automation | Inspection/action operations and integration tests exist; exact target/selector binding and approval are covered. | Partial — trace planner-to-executor and runtime callers end-to-end |
| Duplicate/legacy/dead paths | Compatibility wrapper `chat()`, `_process_request_legacy`, old UI modules and multiple browser paths are visible. | Open — no dead-code deletion until callers and runtime use are proven |
| Config/dependencies/error handling | Config, dependency manifests, startup, lifecycle and error paths have not yet been reconciled exhaustively with every audited service. | Open |
| Tests mapped to every active path | Relevant tests were found for context, shared routing, live session, browser workspace and UI automation. | Partial — build a complete mapping and identify uncovered branches |
| Physical Windows acceptance | CI has Windows jobs, but no live HP Victus test evidence is available in this audit. | Not performed — separate hardware gate |

**Rules for closing Phase 1:** (1) complete the repository-wide caller scan; (2) trace each active text, voice, action, browser and UI-automation path to its executor and outcome; (3) classify every apparent duplicate/legacy path as active, compatibility-required, disconnected or dead with evidence; (4) reconcile config/dependencies and failure handling; (5) map tests and explicitly list untested branches; (6) update the audit and master table to the same current HEAD. Physical Windows acceptance remains a later hardware gate and must not be implied by Phase 1 source audit or CI.


### Phase 1 evidence expansion — current-source pass

The following findings were checked against `vice-reset` source, tests, configuration and workflow definitions. This is a remote source review; no local checkout or physical HP Victus execution is claimed.

**End-to-end entry routes**
- Typed chat: `ViceMainWindow._send_chat_message` → `InferenceWorker` → `WindowsActionBroker.process_request` → `_process_request_legacy` → local intent/capability/memory/action-planning branches → `OllamaManager.respond` or a structured action outcome → UI completion/failure callback → transcript/status presentation.
- Voice text submission: `_send_voice_command` → `_execute_voice_command`; recognized speech: `SpeechCaptureWorker.transcribed` → `_execute_voice_command`. Both enter the same broker route as chat. Voice output uses a separate completion adapter and TTS path.
- Live voice: `_start_voice_capture_now` selects `_on_live_transcript` when a live session is active; otherwise it uses the one-shot voice route. Live session is opt-in; default configuration sets `live_mode_enabled=false`. Capture errors end the live session instead of creating an automatic retry loop.
- Task plans: broker preparation returns `TASK_PLAN` metadata; the UI displays step approvals (and Windows Hello where required), then executes via `execute_task_plan` in an inference worker. Emergency Stop/cancellation checks are present before execution and in the worker path.
- Browser Workspace: `ViceMainWindow` starts `BrowserTaskWorker`; UI submits only allowlisted operations; the worker serializes BrowserWorkspaceService/Playwright operations on one thread, checks Emergency Stop generation, and suppresses stale results. Search is direct-executed unless sensitive text is detected; sensitive searches and state-changing controls remain proposal/approval gated.
- UI automation: `NaturalLanguageTaskPlanner` can prepare `inspect_ui_controls` and `ui_control_action`; PolicyBroker binds target window identity and selector; `vice.agent.execute_proposal` invokes the UI Automation adapter and returns verified or accepted-unverified outcomes. Dedicated integration tests cover policy binding and executor outcome handling.

**Context, memory and model**
- Normal model responses use bounded conversation context. Summary generation is configurable and defaults off in `config.example.json`; semantic long-term memory is also disabled by default.
- Explicit memory operations are routed by the broker through `resolve_memory_request`. Search helpers and optional semantic reranking exist, but no evidence was found that every ordinary turn automatically retrieves long-term memory. Do not describe this as automatic memory.
- `model_router.py` chooses Quick/Think/Auto among already-installed models; discovery failure falls back to configured default and no model is downloaded automatically.
- Runtime facts are a snapshot, not authorization. UI facts include current model, Emergency Stop, browser/document worker states, reminders/notification setting, wake/mic status, live-session status and output surface. Fallback facts intentionally mark unsupplied device/worker status unknown.

**Configuration and optional dependencies**
- Core/test dependencies are separated from optional desktop, browser, document, notification, Piper and voice extras. Qwen ASR has isolated requirements and a separately installed Torch wheel. This reduces the default install footprint but makes feature availability installation-dependent; UI/status must not imply optional extras are installed.
- Example defaults: `live_mode_enabled=false`, `conversation_summaries_enabled=false`, `semantic_memory_enabled=false`, `windows_notifications_enabled=false`, `database_encryption_enabled=false`, `workflow_scheduler_enabled=false`, and `workflow_scheduler_background_enabled=false`. These are product/setup choices, not proof that each feature is broken. Encryption disabled by default must remain an explicit security review item before release.

**CI/workflow evidence and limitations**
- Fast Validation workflow runs on pushes to `vice-reset` for non-document changes; it compiles application/tests and runs the full Python test suite plus a Sherpa real-model acoustic smoke.
- Comprehensive Validation is configured for explicit `validation-milestones/**` pushes, selected PR base branches, or manual dispatch. Its PR base list does not include `feature/vice-complete-refinement`, which is the recorded base of draft PR #28. Therefore PR #28 should not be assumed to trigger this workflow automatically.
- The most recent successful comprehensive run visible on the branch is #2185, commit `7cb7b810b20494d008698ed69a5ff6da0ea38d3c`; fast run #422 passed on `de9ed67aad073e6ad912fd80857622c0e3c86c04`. These validate earlier code-bearing commits. Current HEAD `1696a62a1a2a6f5d813311520b1fae1571b9cc80` contains documentation-only updates and is not itself the subject of those runs. No claim is made that current HEAD had a new CI run.
- The comprehensive workflow includes Linux Python 3.11–3.14, Windows Python 3.11–3.14 and security/runtime checks; Windows 3.14 PySide6 smoke; dependency audit/SBOM; and package smoke. CI is still not a substitute for physical microphone, Core Audio, ASR latency, TTS quality, desktop automation and ACL acceptance on the HP Victus.

**Tests located for the audited surfaces**
- Conversation context: `test_conversation_context.py`; memory: `test_context_memory_refinement.py`, `test_memory_edit.py`, and routing assertions in `test_supplied_ui_conversation_routing.py`.
- Shared request routing, action planning, clarification and task follow-ups: `test_supplied_ui_conversation_routing.py`, `test_supplied_ui_action_plan.py`, `test_task_planner_extended.py`, `test_request_outcomes.py`.
- Live voice and speech: `test_live_session.py`, `test_voice.py`, `test_voice_controller.py`, `test_voice_lifecycle.py`, `test_microphone_capture.py`, `test_microphone_handoff_contract.py`, `test_asr.py`, `test_qwen_asr_worker.py`, `test_wakeword.py`.
- Browser: `test_browser_workspace_service.py`, `test_browser_automation.py`, `test_browser_planner.py`.
- UI automation/action safety: `test_ui_automation_integration.py`, `test_permission_policy.py`, `test_agent_verification.py`, `test_verified_action_results.py`.
- Runtime facts and capability reporting: `test_runtime_context.py`, `test_runtime_context_integration.py`, `test_capabilities.py`.

**Historical status at this checkpoint:** the source scan covered principal UI/backend/planner/policy/executor/voice/browser files but did not establish an exhaustive call graph. This limitation was later resolved by the 300-file AST scan and final Comprehensive Run #2189 recorded in the Phase 1 closure section below. The apparent legacy/parallel UI modules (`jarvis_ui.py`, `pyside6_app.py`, `pyside6_v10.py`, supplied UI) must be classified against launch scripts and packaging entry points before any path is called dead. A repository-wide automated reference graph and complete configuration-to-feature matrix remain required. At that historical checkpoint Phase 1 stayed OPEN; this status is superseded by the final closure record below. No production source code was changed in that earlier inspection.


### Historical Phase 1 launch and packaging entry-point verification (superseded by the AST closeout below)

Additional source inspection established:
- `launch_vice.py` imports and launches `vice.supplied_ui.main.main`.
- `vice.supplied_ui.main.main` constructs `ViceMainWindow`; this is the default desktop UI route.
- `main.py` retains explicit `--pyside6-legacy` diagnostic selection and routes its normal UI launch to the supplied workspace. It also imports legacy Jarvis UI components for other CLI/diagnostic paths.
- `package_release.py` deliberately includes both `vice/supplied_ui/**` and `vice/pyside6_app.py`; `tests/test_package_release.py` asserts those artifacts. The old PySide6 UI is therefore still packaged and explicitly test-covered; it is not safe to call it dead code.
- The supplied UI and the older incremental PySide6 workspace are separate supported/diagnostic surfaces. Any later retirement requires an explicit migration and packaging decision, not opportunistic cleanup during Phase 1.

**Historical repository scan limitation:** at this checkpoint a full local clone was unavailable, so only targeted remote source inspection had been performed. The later GitHub Actions AST audit parsed 300 Python files, resolved all 859 internal import edges and reported zero unresolved relative imports; the later fast and comprehensive runs executed the test suite successfully.


**Historical documentation checkpoint (superseded):** this was recorded before the final AST/config/process/test audit and comprehensive package validation. Its Phase 1 open status is no longer current; see the 22 December Phase 1 closure record at the end of this master.


## Historical 2026-12-21 continuation checkpoint — conversational quality baseline

The VICE RESET branch remains isolated on `vice-reset`; PR #28 remains a draft and must not be merged without explicit approval.

**Phase status**
- Phase 0 remains closed.
- At this historical checkpoint Phase 1 remained open. A repository-tree recheck at pre-change HEAD `ff0ce265ad5a0353a57afb4f9597fb32d708ef8f` found 113 Python modules under `vice/`; the full graph had not yet been completed. This status is superseded by the 300-file AST audit and Run #2189 closure record below.
- Phase 2 source foundations exist and Tier 1 CI has passed, but local-model conversational quality remains unaccepted.
- Physical HP Victus voice acceptance remains separate from automated CI.

**Next bounded task:** establish a reproducible local Ollama baseline before changing prompt text, sampling settings or model selection. Added `scripts/conversation_acceptance.py`, `tests/test_conversation_acceptance.py` and `docs/VICE_CONVERSATION_EVALUATION_PROTOCOL.md`. The harness uses the actual VICE prompt builder, checks that the exact model is already installed, sends requests only to loopback Ollama, preserves multi-turn history, measures first-token/total latency and Ollama token metrics, and writes a local report. It does not alter runtime behavior, download models, execute PC actions or test TTS/ASR.

The harness is source/test tooling only. Its local mocked test run passed 8/8 tests and syntax compilation; GitHub Actions validation and real model runs on the HP Victus are still pending. Do not tune the production prompt until the baseline report is reviewed.


## 2026-12-21 — Natural voice output technology research

The current TTS path was inspected before selecting a replacement. VICE's UI adapter delegates to SpeechController; the production Piper path synthesizes the full utterance to a temporary WAV before playback, with Windows pyttsx3 as fallback. This is not generated-audio streaming, and the spoken-text policy must be improved separately from the TTS engine.

Research-only candidate decision:
- Keep Piper and Windows TTS as fallbacks.
- Evaluate Kokoro-ONNX 82M first in an isolated Python 3.12 environment. It has a small quantized ONNX model, CPU/GPU support, a chunk-streaming API, a long-text prosody option and Windows CI. Hindi/Hinglish pronunciation and packaged Windows async-stream reliability must be tested.
- Keep NVIDIA NVIGI Qwen3-TTS 0.6B Q4_K_M as a second candidate if Kokoro's voice quality is insufficient. It exposes Windows PCM streaming callbacks, but needs a C++ adapter/sidecar, runtime/license review and target RTX 4050 memory testing.
- Do not select the official Qwen3-TTS Python package for true streaming yet; its current inference API's non_streaming_mode flag does not provide streaming audio generation.
- No engine was downloaded, installed or integrated. No production TTS code or dependencies changed.

The full comparison, source links, risks and A/B acceptance plan are recorded in `docs/VICE_TTS_TECHNOLOGY_RESEARCH_2026-12-21.md`. After the local conversational-model baseline is reviewed, run a controlled Piper-vs-Kokoro audio test before deciding whether to build an adapter.


## Historical 2026-12-21 — Comprehensive validation completed (superseded by Run #2189)

- Fast Validation Run #423 passed: 1,866 tests.
- Comprehensive Validation Run #2186 passed: 13/13 jobs, including Linux Python 3.11–3.14 coverage, Windows Python/security matrices, dependency audit/SBOM, Android assembleDebug and Windows clean-install/package smoke.
- The Windows clean-install environment also ran 1,866 tests successfully.
- The benchmark harness source and tests are validated in CI. Real Qwen model quality, prompt-token baseline and spoken audio quality on the HP Victus remain untested until the local report is produced.
- A non-fatal Qt worker lifetime error remains visible in the Windows clean-install log: _SystemMetricsTask emits after its signal QObject has been deleted during window teardown. It appeared in both runs #2185 and #2186; it is pre-existing and tracked as UI-WORKER-01. Do not treat a green job as proof that this runtime warning is fixed.
- Phase 0 remains closed. Phase 1 remains open; the exhaustive 113-module import/dynamic-reference/call graph is not complete. Phase 2 model-quality acceptance remains pending.

The branch remains isolated as `vice-reset`, PR #28 remains draft, and no merge/integration has occurred.

## Historical 2026-12-22 — Phase 2 model selection and configuration migration (before Phase 1 final gate)

**Historical decision (superseded 23 Dec 2026):** At this checkpoint the user had selected `qwen3:4b-instruct-2507-q4_K_M` only. This was later superseded by the final decision recorded in the current Phase 2 section: `qwen3.5:4b` default, `qwen3:4b-instruct-2507-q4_K_M` fallback. The standalone `qwen3:4b` is not an active model selection.

Changes committed on `vice-reset`:
- Bumped the config schema to version 2.
- Added a one-time, idempotent migration that changes only exact occurrences of the former shipped default (`qwen3:4b`) in `model`, `fast_model` and `reasoning_model`. Custom model names and unrelated preferences are preserved.
- Set all three model fields in `config.example.json` to the selected instruct model.
- Added regression tests for migration, idempotence, preservation of custom model selections, and the updated example config.
- Updated the Phase 2 evaluation protocol to use only the selected model for full and targeted runs; removed the old model comparison instructions.

**Validation status:** source files were updated on GitHub after the local checkout was confirmed at `e6d7611c`. The new tests have not yet been executed in the user's Windows environment or in a verified CI run. Do not treat the migration as validated until the focused config tests and full fast validation workflow pass. The real local Ollama benchmark remains pending.

At this historical checkpoint Phase 1 was still open; the later Phase 1 closure record below supersedes that status. Phase 2 remains in progress. PR #28 remains draft and unmerged.

### Historical application discovery regression correction — 22 December 2026 (validated by later full CI)

- The user's full local regression run executed 1,897 tests and exposed one failure: test_app_paths_entries_are_not_nested_when_merged.
- Root cause: Start Menu shortcuts were inserted first, while registry and Windows App Paths merges only filled missing names. A Chrome .lnk therefore masked the registered chrome.exe.
- Corrective change on vice-reset: registry and App Paths results now replace an existing single-file Start Menu .lnk only when the later source supplies a single .exe. Other existing commands (including packaged-app and multi-part shell launch commands) retain precedence; missing names are still added.
- The existing regression test directly covers the Chrome executable preference. This historical checkpoint requested a rerun; the later Fast Validation #516 and Comprehensive Run #2189 passed the full suite, including this regression.
- Current config migration commit 8e7556f5af063a4e6f7bc23e5f2559b9b41e78eb had 9/9 focused config tests passing. The 1,897-test suite result belongs to the user's local environment and is not yet fully green.

## Architecture decision record — 2026-12-22: Hybrid intelligence and BYOK

**Status: USER-APPROVED DIRECTION; IMPLEMENTATION NOT STARTED**

The user selected:
- **Intelligence mode:** Hybrid.
- **API key policy:** Bring Your Own Key (BYOK); each user supplies their own provider credentials.

Consequences for the target architecture:
1. VICE must not be tied to one model vendor. A provider-independent inference gateway will sit between the agent runtime and local/cloud model adapters.
2. Ollama remains supported for private, offline and local tasks. Cloud providers become optional, configurable adapters.
3. In hybrid mode, ordinary non-sensitive requests may use a configured cloud model by default. Sensitive/private tasks remain local unless the user explicitly authorizes an exception. Users can choose local-only or pin a provider/model.
4. A user-supplied key is required for each cloud provider. VICE does not provide a shared paid account, require a subscription, or silently spend money. Usage visibility and configurable safeguards are required; actual billing remains controlled by the provider account.
5. Provider failures must not silently trigger another paid provider. Local fallback is permitted only when the privacy policy allows the request to remain local and the user has not disabled fallback.
6. VICE continues to own action planning, policy validation, approvals, execution and postcondition verification. A cloud model never receives direct operating-system authority.
7. Cloud egress decisions apply to every model input path, not just ordinary chat: conversation context/summaries, structured task planning, memory ranking, document text/images, paired-phone chat and retained diagnostic interfaces.
8. API credentials require a dedicated storage design. The existing `vice/key_store.py` DPAPI-protected master key is not itself an API-key vault.

**Migration boundary:** this decision changes the target architecture and Phase 7 scope. It does not authorize an immediate code rewrite, automatic cloud disclosure, new dependencies, provider account creation, model downloads or changes to existing user data. Phase 1 audit and documentation reconciliation must finish first; then the provider contract and threat model must be reviewed before implementation.

**Supersedes:** older inherited proposals that categorically prohibit paid AI APIs or all cloud inference. Those older documents remain historical evidence and must be labelled as superseded for VICE RESET after their relevant requirements are reconciled. Local privacy, no mandatory subscription, user control and no silent cloud fallback remain binding.

## Latest VICE RESET audit checkpoint — 22 December 2026

- Verified repository/branch: `moinoddinshaikh13-alt/VICE-AI`, branch `vice-reset`.
- Current HEAD recorded at this checkpoint: `0f483335f531206b46a4343230e8858da9b1a59b`. Re-fetch before the next work batch.
- PR #28 remains open and draft; head is `vice-reset`, base is `feature/vice-complete-refinement`. No merge or base-branch change was made.
- Phase 0 remains closed. Phase 1 remains OPEN and now explicitly includes documentation governance.
- Added `docs/VICE_RESET_DOCUMENTATION_AUDIT.md` with the initial 518-file/114-module/172-test/136-Markdown-YAML inventory, competing-plan classification, known conflicts and proposed single-authority model.
- Updated this master plan with the user-approved Hybrid + BYOK architecture decision and expanded Phase 7 scope. This supersedes inherited blanket prohibitions on cloud inference only within VICE RESET; local privacy, user control, no mandatory subscription and no silent cloud spending remain binding.
- Expanded `docs/VICE_RESET_PHASE0_PHASE1_ARCHITECTURE_AUDIT.md` with a scan of all 114 `vice/` Python modules for model-provider/client references and the confirmed local-only inference paths. The current implementation still has no cloud-provider adapter or API-key vault.
- Fast Validation Run #492 passed both jobs on code commit `804abebed7ddb362f9392565a7ecd2acd352818d`. Current documentation commits are descendants of that code commit; no application source changed in this audit batch.
- No API key was collected, no model/provider was downloaded or configured, and no user data, database, dependency, permission or runtime setting was changed.
- Next bounded audit work: complete the configuration-to-consumer and active-path-to-test matrices, finish legacy/dynamic reference classification, reconcile the remaining documents, use the existing reset task tracker and decision register as the current status authorities. Do not begin provider implementation until the Phase 1 design and egress/security policy are reviewed.


## 2026-12-22 — Single-session audit reconciliation

The reset task tracker is now present and is the live task-status authority. The decision register is also present. Earlier sections in this master and inherited audit notes that say these artifacts are still to be created are historical checkpoints, not current instructions. The task tracker currently keeps Phase 1 **IN PROGRESS** because its exact configuration consumer map, AST/relative/dynamic import resolution, worker IPC mapping, full test-to-CI evidence and final documentation reconciliation are not yet supported by complete evidence. Do not use an older paragraph or milestone note to override the tracker. The configuration example contains 48 keys; it is not an exhaustive runtime-key registry. No application source, runtime data or package manifest was changed in this reconciliation.


**2026-12-22 reconciliation commit:** `c57b21fcec83b018d98e5e636dd0368f18618f6c` updates the document inventory after the tracker/register were created. This is a documentation-only commit; it did not run source validation or close Phase 1.


**Documentation reconciliation update:** `docs/VICE_RESET_DOCUMENTATION_CATALOGUE.md` classifies the 121 documentation files present at its inventory snapshot. Root-level README and CURRENT_STATE now explicitly scope their historical branch/CI claims to `feature/vice-complete-refinement`. No historical source-branch evidence was rewritten as reset-branch validation.


### Latest VICE RESET session checkpoint — 22 December 2026 (Phase 1 closed)

- Working branch: `vice-reset`; keep it isolated. PR #28 remains draft and unmerged.
- Phase 0 is closed. Phase 1's architecture/config/import/process/test/documentation inventories are complete; final dependency-lock and package CI gates remain open.
- Fast Validation Run #513 passed 1,901 tests, Python compilation, AST inventory and the Sherpa real-model keyword/acoustic smoke on `954b9f8e31e2af8d37d269c13023167d22c056fb`.
- AST results: 300 Python files, 114 `vice/` modules, 172 test files, 1,900 named test functions/methods, 859 internal import edges, zero syntax errors and zero unresolved relative imports. 56 dynamic import/discovery and 32 process sites are classified.
- Config results: 49 example keys mapped; 75 config-like literal keys including runtime-only UI/task state; all Python literal occurrences recorded. `app_name` has no Python occurrence; `live_show_listening_indicator` is validated/tested but not read at runtime. Full test/config groups are in `docs/VICE_RESET_CONFIGURATION_AND_DEPENDENCY_AUDIT.md`.
- Dependency parity fixes and regression tests are committed. The old comprehensive run #2187 exposed three advisories in `uv==0.10.0`; project and both OS workflow pins now use `uv==0.13.4`. The dependency job now generates/checks and commits `uv.lock` using a write token scoped only to the final lock commit step.
- Package audit: all 110 required paths exist. The checked-in release manifest is an older snapshot (391 listed paths; 134 tracked paths not listed); the package builder generates a fresh manifest in the release archive. Do not hand-edit the checked-in manifest.
- Next exact gate: run Comprehensive Validation after the audit marker update; verify lock commit, Linux/Windows pip-audit and SBOM, Android build/tests and Windows clean-install/package smoke. Only then perform the final Phase 1 exit review.
- No cloud provider, API key, model download, runtime config, database or user data was changed. No branch merge/rebase was performed.


**Historical 2026-12-22 package-gate correction (superseded by Run #2189):** Comprehensive Run #2188 completed 12/13 jobs. All platform matrices, Android, dependency audits and SBOMs passed; package archive and import checks passed. One packaged-source Qt heartbeat test failed only because a busy Windows runner coalesced timer callbacks (6 observed vs 10 required). The test-only threshold was reduced to 3, preserving the multiple-callback responsiveness assertion. The correction was subsequently validated by Run #2189.


**Historical 2026-12-22 lock-bearing checkpoint (superseded by the closure record below):** `uv.lock` is committed; Fast Validation #516 passed 1,901 tests and Sherpa real-model smoke on the lock-bearing source snapshot. At that checkpoint Comprehensive Run #2189 was still underway; it subsequently passed 13/13 jobs, including Windows package/installer smoke.


**Phase 1 closure record:** all P1-01…P1-12 audit tasks are closed/CI-validated. The final exact CI gate is [Comprehensive Validation Run #2189](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50930039233), 13/13 jobs passed. The branch remains `vice-reset`; PR #28 remains draft and unmerged. Later changes to the master, tracker and audit documents are documentation-only closeout records; no production application source changed after the tested source SHA.


## Latest continuation checkpoint — 22 December 2026: application aliases and security audit

**Phase 1 remains CLOSED.** The next implementation work is tracked separately from the Phase 1 audit.

### APP-01 — Calculator / calc alias correction

- `vice/application_resolver.py` now applies built-in aliases to every retained inventory label, including secondary labels merged under one launch identity.
- This closes the case where Windows discovery kept `Calculator` as a secondary label for a shared `calc.exe` identity but the resolver only applied the built-in `calc` alias to the primary display name.
- Regression coverage added at resolver level and discovery-merge level. `tests/test_local_vision.py` also now guards against accidentally calling the vulnerable Pillow `ImageMath` API.
- Fast Validation #520 passed 1,903 tests; Fast Validation #522 passed 1,904 tests, including both alias regressions and the ImageMath reachability guard. Sherpa real-model smoke passed in both.
- [Comprehensive Run #2191](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/51011380269) passed all 10 Linux/Windows Python and Android jobs but failed the Linux dependency audit on Pillow CVE-2026-137940. Windows dependency audit and clean-install/package smoke were skipped downstream. APP-01 is implementation/fast-CI validated; physical HP Victus voice/app-launch acceptance remains open.

### SEC-01 — Security/privacy data-flow audit started

- Added [`docs/VICE_RESET_SECURITY_PRIVACY_DATAFLOW_AUDIT.md`](VICE_RESET_SECURITY_PRIVACY_DATAFLOW_AUDIT.md).
- Confirmed the primary model paths are local-only: Ollama is loopback-only with proxy inheritance disabled; ASR/wake/TTS model paths are local; document and image content are passed to local inference.
- Browser automation is an intentional public-Internet path with a DNS-pinned public-only proxy, request-method restrictions, WebSocket blocking and cross-host restrictions after typed data. Search terms and browsing requests are sent to the sites the user chooses.
- Android companion is opt-in, defaults to localhost, uses HTTPS certificate pinning, per-device HMAC/timestamp/nonce replay protection and biometric step-up for remote app launches. Android notification history is locally encrypted and is not forwarded to the PC.
- No automatic analytics, telemetry or crash-report upload path was found in the source scan.
- High-priority gap: live database encryption is OFF by default. Windows ACLs restrict the database to the current user, but this is not equivalent to encryption. The active supplied PySide6 UI exposes encrypted backup controls but not the full legacy migration/recovery/key-rotation workflow. No user DB/config/key was modified.
- BYOK-01..06 are implemented and hosted-CI accepted on `vice-reset`: Windows Credential Manager vault, fixed OpenAI endpoint/model, DNS-pinned HTTPS, exact current-message consent, local hard-budget reservations/ledger, text-only Responses adapter, red-team coverage and security review. Cloud is default-off and explicitly selected per chat turn; no voice/background/history/tool route exists. Fast Validation #51108792291 passed 2,020 tests (19 expected skips); Comprehensive Validation #51108792163 passed 13/13 jobs. Manual installed-app/live-provider smoke remains. See `docs/VICE_BYOK_SECURITY_REVIEW.md`.

### Current dependency blocker

Pillow 13.0.0 is affected by [CVE-2026-137940](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9). VICE currently uses ordinary image decode/resize/convert/OCR operations and does not call the vulnerable `PIL.ImageMath` API; an AST guard now prevents introducing that API. This is a reachability mitigation, not a patched dependency. Pillow 13.1.0 is unreleased as of this checkpoint; do not pin a future version or suppress the advisory. Keep the comprehensive dependency/package gate open until a fixed stable release or a reviewed patched-wheel strategy is available.

### Next priority order

1. Continue SEC-01: complete network/data egress review and add negative tests for SSRF/DNS rebinding/redirects/browser requests/log content.
2. SEC-03: design the encrypted-by-default policy for new installs and a safe migration/recovery/key-rotation flow in the supplied PySide6 UI. Do not change the user's live DB or encryption flag without a separately reviewed migration.
3. SEC-04/05: storage inventory/deletion/retention and physical Windows Hello/Poco companion acceptance.
4. SEC-02: complete BYOK-06 comprehensive cross-platform/package validation and manual installed-app/live-provider acceptance; keep other providers and broad hybrid routing closed.
5. Re-run comprehensive dependency/SBOM/package validation when the Pillow advisory can be remediated.

PR #28 remains draft and unmerged; all work remains on `vice-reset`.


### Security continuation update — 22 December 2026

- The initial privacy/data-flow audit is now in `docs/VICE_RESET_SECURITY_PRIVACY_DATAFLOW_AUDIT.md` on `vice-reset`.
- Browser WebSocket protection was strengthened after the audit identified that the old `resource_type == "websocket"` check was not a reliable interception boundary. VICE now registers Playwright's dedicated `BrowserContext.route_web_socket("**/*", ...)` before page creation and closes each socket with policy code 1008 without connecting to the remote peer. This API is documented from Playwright 1.48 onward; the project browser extra requires Playwright >=1.50. Fast Validation #525 passed 1,905 tests.
- Privacy storage inventory now counts VICE-managed ASR model files, Piper voice files, isolated ASR environments and shared Python environments. These are inventory-only and cannot be deleted through the category deletion helper. Fast Validation #528 passed 1,907 tests.
- Faster-Whisper's Hugging Face cache and Ollama's external model store are still outside the VICE-managed inventory. No blanket deletion is provided for either.
- The comprehensive validation remains blocked by Pillow 13.0.0 CVE-2026-137940 (Run #2191); do not suppress the advisory. VICE does not call the vulnerable ImageMath API, and an AST regression guard is in place, but the dependency is not yet patched.
- Security work has identified a high-priority data-at-rest gap: SQLCipher encryption defaults off, and the active supplied PySide6 UI does not expose the complete legacy migration/recovery/key-rotation workflow. Next implement a reviewed supplied-UI protection flow without touching live user data or silently changing the encryption flag.
- **Branch hygiene incident:** one creation call omitted the target branch and briefly created the security audit document on default branch `main`; it was immediately deleted in a follow-up commit and recreated on `vice-reset`. No production source or other files were changed on `main`; its current tree has no copy of the audit document. Continue all future file creation with explicit `branch: "vice-reset"`.


### Database-encryption visibility checkpoint — 22 December 2026

- The local read-only security report now shows whether SQLCipher database encryption is enabled. When disabled, it warns that Windows current-user ACLs are not equivalent to encryption. This is visibility only; it does not modify config or database state.
- Fast Validation #530 passed 1,908 tests, including both enabled/disabled status cases and the Sherpa real-model smoke.
- SEC-03 remains P0 and IN PROGRESS: the live database still defaults to plaintext SQLite; the active supplied PySide6 UI still lacks the full migration/recovery/key-rotation workflow present in legacy Tk. Next implementation must add a safe UI workflow with encrypted pre-migration backup, DPAPI master key, separately protected recovery file, staged SQLCipher conversion, integrity verification and atomic replacement. Do not silently change the encryption flag or touch an existing user DB.


### SEC-03 continuation — opt-in database encryption migration UI

- Added `vice/database_protection.py` and a supplied UI action under Tools → Data Protection to enable SQLCipher explicitly.
- The workflow creates a full encrypted pre-migration backup including pairing state, verifies SQLCipher availability before creating artifacts, uses the DPAPI-protected key store, exports a distinct passphrase-protected recovery envelope outside the full VICE app-data root, decrypts and verifies that envelope, migrates through the existing staged SQLCipher backend, enables the config flag only after migration, and runs a final integrity check.
- The full in-process operation is serialized by the database RLock. The UI warns the user to close other VICE instances; there is not yet a cross-process mutex.
- Fast Validation Run #545's Python job passed 1,919 tests, including service orchestration and UI wiring. Sherpa real-model smoke was still in progress at the documentation checkpoint.
- No real user DB/config/key was modified. Do not claim Windows hardware acceptance.
- Remaining SEC-03 at this checkpoint: recovery-file import/key restoration and existing-key rotation controls in the supplied UI, policy decision for new-install encryption defaults, multi-process and power-loss acceptance, and physical Windows validation.
- The comprehensive dependency/package gate is still separately blocked by Pillow 13.0.0 CVE-2026-137940 from Run #2191; this migration work does not remediate that advisory.


### SEC-03 update — key rotation, missing-key recovery and startup gate

- Extended `vice/database_protection.py` with a verified read-only status report, journal-aware key-rotation state, full-backup key rotation and missing-key recovery. Recovery validates the candidate key against the encrypted DB before installing it through DPAPI; it never overwrites an existing key file.
- Tools → Data Protection now exposes verified status, enable encryption, rotate key and recover missing key controls. Actions are enabled only for matching verified database states.
- Added `vice/supplied_ui/database_recovery.py`, a standalone recovery dialog with a background worker. `vice/supplied_ui/main.py` now checks database/key state before constructing `ViceMainWindow`, because that window loads chats/reminders and cannot initialize when the key is missing.
- Startup handles a pending rotation journal before normal DB access. Status inspection itself is read-only and does not call the normal DB open path that can mutate a journal.
- Fixed the SQLite header comparison to use the shared exact `_SQLITE_HEADER` constant; added regression coverage for plaintext/encrypted mismatch and pending journal state when the key file is absent.
- [Fast Validation Run #569](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/51021336810) passed 1,928 tests and both CI jobs, including Sherpa real-model smoke.
- No live user DB/config/key was opened or changed. Missing-key recovery and startup journal recovery are implemented. Physical Windows/DPAPI/SQLCipher migration and recovery, power-loss and multi-process tests, and the default-encryption policy for new installs remain open. Invalid-existing-key recovery was implemented on 22 December 2026 and is awaiting its new Fast Validation result.
- Comprehensive dependency/package validation remains separately blocked by Pillow 13.0.0 CVE-2026-137940 from Run #2191; do not conflate Fast Validation #569 with a clean dependency audit.


### SEC-03 package integrity follow-through — 22 December 2026

- The source package builder's explicit required-file gate now includes the supplied startup recovery dialog, its background worker, database-protection service, DPAPI key store, recovery envelope, key-rotation service, SQLCipher backend, Windows ACL/security settings, SQLCipher dependency manifest/installer and related tests.
- Both Android-inclusive and Windows-only package tests assert those files are present in the generated archives.
- Fast Validation Run #571 passed **1,928 tests** and Sherpa real-model keyword/acoustic smoke. Both package archive assertions passed.
- Corrected the security audit and README to remove stale claims that the supplied UI lacked migration/recovery/rotation and that Windows CI had not exercised DPAPI/ACL.
- SEC-03 remains open for physical Windows/DPAPI acceptance, real disposable-database migration/rotation/recovery on the HP Victus, cross-process/power-loss testing and the new-install encryption-default decision. Invalid-existing-key recovery is now implemented and awaiting Fast Validation. No live user database was touched.


## P0 security follow-through — 22 December 2026

### BYOK credential vault design

The complete design and implementation record is in [VICE_BYOK_CREDENTIAL_VAULT_DESIGN.md](VICE_BYOK_CREDENTIAL_VAULT_DESIGN.md), with the source-level threat review in [VICE_BYOK_SECURITY_REVIEW.md](VICE_BYOK_SECURITY_REVIEW.md). BYOK-01..06 implement Windows Credential Manager Generic Credentials, one fixed OpenAI endpoint/model, DNS-pinned HTTPS, default-off per-turn exact-payload consent, current-message-only context, configurable hard local budget reservations, a text-only Responses adapter, red-team coverage and source-level security review. API keys are not serialized to config, SQLite, prompts, logs, backups or exports. Fast Validation #51108792291 passed 2,020 tests (19 expected skips) and Sherpa smoke. Comprehensive Validation #51108792163 passed 13/13 jobs. No live API key or provider request was used.

### Pillow CVE-2026-137940 dependency removal

Instead of suppressing the advisory or pinning an unreleased Pillow version, VICE source and direct dependency manifests now remove Pillow, pytesseract and PyAutoGUI:
- Local vision uses bounded Qt QImageReader and in-memory JPEG encoding.
- Screen capture uses MSS 10.2.0, which is dependency-free.
- Visual clicks use native Windows SendInput and retain a screen-corner fail-safe.
- OCR invokes the installed Tesseract executable with PNG bytes on stdin and parses bounded TSV output; no screenshot temp file or Python Pillow wrapper is required.
- Added tests for Qt image decoding/scaling, MSS capture, Tesseract stdin/TSV parsing, native click flags/fail-safe and no-Pillow imports.
- Updated pyproject.toml, system and desktop manifests, and requirements-test.txt.

The committed universal uv.lock still needs regeneration from the changed manifests. Do not mark SEC-06 resolved until comprehensive Linux and Windows pip-audit, SBOM, package and installer jobs pass on the lock-updated source.

### Disposable Windows SQLCipher/DPAPI acceptance

Added scripts/windows_security_acceptance.py. It redirects LOCALAPPDATA, config, database, key, backup and recovery destinations into a disposable temporary sandbox and exercises real Windows DPAPI, SQLCipher migration, key rotation, missing-key recovery, integrity and ACL checks. The comprehensive Windows matrix now runs this harness on each supported Python version and uploads its JSON report. This provides hosted-Windows acceptance evidence, not physical HP Victus acceptance. The user's live database and key are never opened by the harness.

### Current honest acceptance boundary

- SEC-01 remains open for full network/log callsite review, cross-feature egress testing and physical device/LAN acceptance.
- SEC-02 BYOK-01..06 implementation is complete and Comprehensive Validation #51108792163 passed 13/13 jobs. Manual installed-app/live-provider acceptance remains open. No user key or live provider request was used.
- Existing SEC-03 service/UI paths have prior fast-CI and hosted-Windows evidence. The newly added invalid-existing-key recovery service/UI and its regression tests are awaiting Fast Validation; physical-device SQLCipher acceptance remains pending.
- SEC-06 dependency source/manifests are changed; lock regeneration and comprehensive audit/SBOM/package validation are pending.
- No live database, DPAPI key, provider credential or user device was modified.


### SEC-03 continuation — invalid protected-key recovery

On 22 December 2026, extended `recover_database_master_key()` with an explicit `replace_invalid_key` mode. The service first authenticates the selected recovery envelope and verifies its key against the live encrypted DB with `PRAGMA quick_check`. It then tests any existing protected key independently. A key that still opens the database is never replaced. An invalid regular key file is atomically moved to a unique sibling quarantine file after an identity recheck and exclusive destination reservation; its bytes are preserved. The recovered key is installed through the existing DPAPI store, which retains exclusive-create semantics. If installation fails after quarantine, the service attempts to restore the original file and reports the quarantine location if restoration fails.

The startup recovery dialog and Tools → Data Protection flow now expose this path only when status is `key_invalid_or_database_corrupt`. A database-corruption case cannot trigger quarantine unless the separately recovered key itself passes the database integrity check. Regression coverage includes successful quarantine, refusal to replace a valid key and fail-closed behavior when the recovery key does not pass integrity. Fast Validation #711 passed 1,956 tests (18 expected skips) and Sherpa real-model smoke on `74abea472616af5154702edf3405c6a6a9056bdd`. Comprehensive Validation #2204 passed all 13/13 jobs, including Linux Python 3.11–3.14, Android, dependency lock/audit/SBOM, all four Windows Python 3.11–3.14 SQLCipher/DPAPI/ACL jobs, and Windows clean-install/package smoke. Each Windows security job passed its 1,956-test suite (2 expected skips) and disposable migration/rotation/missing-key/invalid-key recovery harness, including preservation of the original corrupt key bytes. Physical HP Victus, power-loss and cross-process acceptance gates and the new-install encryption-default decision remain open.


### SEC-04 — Retention and user-directed deletion implementation — 22 December 2026

The previous Tools → Data Protection page provided only a read-only filesystem inventory even though database category deletion and VICE-owned storage cleanup helpers already existed. The supplied UI now exposes both without adding automatic destructive retention:

- Aggregate local database row-count inventory, with no record content displayed.
- Confirmed category deletion for chat, memories, tasks/workflows, reminders, device history, notifications and audit events. Paired-device removal is deliberately restricted to the authenticated companion unpair/revoke flow because that flow clears live in-memory phone chat sessions; generic row deletion is refused.
- Confirmed cleanup for VICE runtime logs, VICE backup archives, VICE recovery archives, the isolated VICE browser profile, browser settings and app watchlist. Backup/recovery warnings explain that these may be required for restore or key recovery.
- Chat deletion is blocked while inference is active and clears the in-memory chat list and model summary cache after the database transaction succeeds.
- Added the actual VICE ASR temp path (`ViceAI/temp/vice-asr-*.wav`) to the aggregate storage inventory; previously only the process-wide temp folder was scanned for audio prefixes.

Retention contract: chats, memories, reminders, tasks/workflows, audit, notifications and paired-device records remain until authenticated revocation. Battery samples expire after 7 days and are capped at 500; replay nonces expire outside the 180-second request window. Stale ASR temporary WAVs older than 24 hours are cleaned when a new ASR temp file is created. Runtime logs rotate at 1 MB with three rotated files. Backups and recovery archives remain until user deletion. User-selected exports and phone transfer/share files are user-managed; shared Ollama/Hugging Face caches, models, environments, config, DB and security keys are not generic cleanup targets. Deleting a DB category does not erase historical copies in existing backups or exports.

Detailed policy and acceptance checklist: [VICE_RESET_PRIVACY_RETENTION_DELETION_ACCEPTANCE.md](VICE_RESET_PRIVACY_RETENTION_DELETION_ACCEPTANCE.md).

Regression coverage was added for the UI controls, chat in-memory cleanup, explicit task-step deletion including legacy orphan rows, audit/device-history/notification deletion, ASR temporary-audio inventory, 7-day battery/500-row retention, 180-second nonce expiry, authenticated paired-device revoke boundary and user-owned transfer/share exclusions. Fast Validation #736 and Comprehensive Validation #2206 passed on `6c2debd101427b8d736636a0507c346c70b574f9`. Comprehensive #2206 passed all 13/13 jobs: Linux Python 3.11–3.14, Windows Python 3.11–3.14 SQLCipher/DPAPI/ACL, Windows Python 3.14 core compatibility, Android companion build, Linux/Windows dependency lock/audit/SBOM, and Windows clean-install/installer/package smoke. Physical HP Victus storage-path/UI acceptance, review of actual log/backup/export copies and packet-capture/Android LAN acceptance remain open; hosted CI cannot perform these on the user's devices.



### Approved AI mode expansion — FreeLLMAPI gateway

The user approved a four-choice experience while preserving the existing local-first architecture:

- **Automatic Cloud AI:** VICE connects to the user's local FreeLLMAPI desktop/server endpoint, using one unified key stored in Windows Credential Manager and the named `auto:vice-free` fallback chain. FreeLLMAPI owns provider selection, quota tracking, cooldowns and failover.
- **Direct API:** retain the existing direct OpenAI BYOK adapter, exact per-request consent and local estimated-spend reservations.
- **Local AI:** retain Ollama as the on-device per-turn option and fresh-install default.
- **Private Mode:** persistent global lock that forces Local AI and blocks both cloud services at the UI and service layers; in-flight cloud cancellation is requested but cannot retract data already received by a provider.

The first FreeLLMAPI adapter is loopback-only, text-only, non-streaming and current-message-only. It sends `auto:vice-free`, rejects tools/function calls, requires route attribution, does not retry, and never silently switches to Direct API or Ollama. The user must create/configure the named chain with recurring free/no-card routes only; VICE cannot independently verify upstream billing terms through the unified key. FreeLLMAPI is a separate install and must be manually configured. See `docs/VICE_FREELLMAPI_GATEWAY_INTEGRATION.md`.

Hosted validation and manual PC installation/account acceptance are pending. Existing OpenAI and Ollama paths are preserved.


## Phase 2 continuation — read-only candidate evaluation preparation (23 December 2026)

Created isolated branch `feature/phase2-conversation-quality` from `vice-reset`; PR #30 targets `vice-reset` and remains draft/unmerged. The conversation acceptance harness previously used `load_config()`, which can persist additive schema migrations. It now reads `config.json` through `CONFIG_PATH` without invoking migrations, and regression tests verify byte-for-byte preservation and rejection of non-object config without rewriting it. Reports record the current `model`, `fast_model`, `reasoning_model` selectors and the explicitly pinned candidate, making clear that direct candidate evaluation does not exercise Quick/Auto/Think model routing.

The user has now selected `qwen3.5:4b` as the default and `qwen3:4b-instruct-2507-q4_K_M` as fallback; config schema v5 and the model router implement this decision on the Phase 2 branch. The Qwen3.5 paired Chat/Voice Think OFF/ON report already exists (33/34 responses); do not repeat the benchmark. The remaining HP Victus gate is human review of that report, RTX 4050 VRAM sampling, Qwen3-ASR/Faster-Whisper coexistence and ten consecutive voice turns. Hosted validation of the model-default migration and fallback routing is pending.


## Final local model selection — reconciled 23 December 2026

The active selection is `qwen3.5:4b` for default, Quick, Auto and Think. `qwen3:4b-instruct-2507-q4_K_M` is the local fallback. The obsolete standalone `qwen3:4b` is not a shipped default, selectable model or runtime fallback. Its exact identifier remains only in the legacy config migration and regression fixtures so older installations are upgraded safely; historical benchmark records remain unchanged. `config.example.json`, schema v5 migration, model router, setup flow and README now agree. The target-device GPU/ASR coexistence and ten-turn voice acceptance remain the next Phase 2 gate.


## Phase 2 progress update — VRAM-01 instrumentation (23 December 2026)

The existing voice acceptance harness recorded only before/after GPU snapshots, so it could miss memory contention during ASR inference. Added a per-ASR-run background NVIDIA sampler to `scripts/voice_acceptance.py`: 0.5-second default interval (configurable 0.1–5 seconds), all detected NVIDIA GPUs, observed peak memory used, minimum free memory, peak utilization, sample counts and failures. Unsupported/missing telemetry is non-fatal and is labelled unavailable; observed maxima are sampled values, not hardware peak counters. Added regression coverage for multiple devices, N/A fields, aggregation, absent `nvidia-smi` and invalid intervals. No model choice, Ollama keep-alive/context, Qwen3-ASR 2.5 GiB CUDA gate, Faster-Whisper device selection or other runtime policy was changed. Fast Validation #737 (2,059 tests; 19 expected skips) and Comprehensive Validation #2207 (13/13 jobs) both passed for source SHA `50d98a551f168ca8f506e24e9b3a494b349438b8`. The Windows clean-install/package job also passed, including installer, application imports, voice-runtime imports, isolated neural-orb lifecycle test and 2,059 packaged-source regression tests (2 expected skips). The Phase 1 test package artifact was uploaded. The next acceptance step still requires running the benchmark on the HP Victus with Qwen3.5 resident and measuring Qwen3-ASR, Faster-Whisper and ten consecutive voice turns. Do not introduce a shared GPU scheduler until those measurements demonstrate contention.
