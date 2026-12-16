# VICE AI — current state

Last updated: 16 December 2026. This is the single current-state reference for the active desktop branch.

## Repository and release checkpoint
- Repository: `moinoddinshaikh13-alt/VICE-AI`
- Active development branch: `vice-v1-latest-ui-upload`
- Last validated source commit before this documentation/test batch: `36726fb6ce76619bae059eb9ee9e7ec1fcdd93f0`
- Validation: [VICE v10 UI validation #936](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49853037718) passed on that exact commit.
- `main` remains unchanged; no merge or rebase is authorized by this status page.
- Update this page whenever the validated branch checkpoint or user-facing supported scope materially changes.

## Default desktop interface
The default launcher opens the supplied PySide6 v10 workspace. Chat and Voice share the active conversation and the `WindowsActionBroker.process_request()` request path; `execute_voice_intent()` is a compatibility wrapper around that same path. Legacy interfaces remain available for rollback/diagnostics and do not have complete feature parity.

## Supported scope
- Local Ollama chat with Quick, Auto and Think routing and bounded conversation context.
- Voice push-to-talk and local transcription when optional runtimes and models are installed. Busy/paused recognized requests are preserved visibly.
- Installed-app discovery and approval-gated application launch.
- Supported file search/read/summarize/create-folder/rename/copy/move actions inside configured roots, with policy approval where required.
- Browser and document workspaces with their own service and approval boundaries.
- Reminders, recurring reminders, timers, Study Mode and Study Focus Timer.
- Supported Windows system/media/window actions through the approved action broker; Emergency Stop blocks action execution.
- Read-only local reports and workspace settings/memory controls.

GFG/class automation remains removed and must not be reintroduced. Generic arbitrary clicking/scrolling, unrestricted remote-desktop control and unsupported operations are not promised. A successful CI run does not certify physical Windows hardware, microphone/headset/speaker behavior, local Ollama response quality, Android hardware or independent security review.

## Validation and acceptance
- Automated source/test/package validation is recorded by the GitHub Actions run for the exact commit.
- Physical Windows GUI, audio-device, local model/voice, sleep/resume and Android acceptance remain separate manual acceptance tasks.
- Security audit documents are historical evidence, not a current security certification. Review the current security posture in [SECURITY_AUDIT.md](docs/SECURITY_AUDIT.md) and [THREAT_MODEL_PHASE6.md](docs/THREAT_MODEL_PHASE6.md).

## Canonical references
- [Master roadmap](docs/VICE_MASTER_ROADMAP.md)
- [User-reported bug register](docs/USER_REPORTED_BUG_REGISTER_2026-12-06.md)
- [Reliability checklist](docs/VICE_COMPLETE_RELIABILITY_CHECKLIST.md)
- [Phase 1 test readiness](docs/PHASE1_TEST_READINESS.md)
- [Phase 2/3 acceptance](docs/PHASE2_3_ACCEPTANCE.md)
- [Voice recognition and acceptance](docs/VOICE_RECOGNITION.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)

## Historical records
Versioned security audits and the superseded state snapshot are retained under [docs/archive/](docs/archive/). They are not authoritative descriptions of the current branch.
