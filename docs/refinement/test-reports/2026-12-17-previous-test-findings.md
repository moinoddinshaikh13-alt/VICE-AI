# VICE AI — Previous Test Findings
**Test evidence date:** 17 December 2026  
**Repository branch for requirements:** feature/vice-complete-refinement  
**Status:** Recorded for audit; no application-code fix is implied by this report.

This report consolidates the user's observations from the previous VICE test. Each item is a reproduction requirement, not a confirmed source root cause unless separately identified by source audit.

## 1. Voice and long-session reliability

1. **Wake-word recovery buffer exception** — Listener repeatedly reports “a bytes-like object is required”, can immediately report “ready”, then fails to reopen the microphone after three recovery attempts. Investigate the exact buffer type boundary, stream state transitions, recovery and duplicate notifications. Maps to VOICE-010.
2. **Microphone and Neural Orb become unresponsive after prolonged use** — Initially work, then both mic and Orb clicks stop responding. Investigate GUI event-loop stalls, worker/thread deadlocks, signal/slot disconnection and recovery callbacks. Keep distinct from the stream-reopen error. Maps to REL-012.

## 2. Application and Windows control

3. **Close Workshop rejected as unsupported** — “Close workshop” is not routed through normal app/window close. Maps to DESK-012.
4. **Close WhatsApp rejected as unsupported** — Direct “Close WhatsApp” also fails, showing this is not limited to one app name. Maps to DESK-012.
5. **Retry closing WhatsApp does not retry** — VICE says it will retry, then claims it lacks system-level access/permission instead of invoking the existing executor. Preserve original target context, revalidate and retry. Maps to CTX-011 and DESK-012.
6. **Generic File Manager opens 7-Zip** — Generic “file manager” should resolve to Windows File Explorer; explicit “7-Zip” should still open 7-Zip. Maps to DESK-013.
7. **Notepad and Notepad++ are confused** — Exact “Notepad” request displayed Notepad, Notepad++ and 64-bit Notepad++ candidates. Preserve meaningful punctuation and match exact names before fuzzy matching. Maps to LANG-001 and existing resolver coverage; included in DESK-013 resolver regression suite.
8. **FC 26 voice recognition/launch fails** — “F C” yields duplicate EA Sports FC 26 entries; “EA Sports FC twenty six” then returns unsupported. Cover spoken letters/numbers, ASR normalization, trademarks, duplicate identity and Gaming Mode handoff. Maps to LANG-011 and DESK-001/DESK-006.
9. **Chrome duplicate aliases** — “Chrome” and “Google Chrome” appear as separate candidates; explicit clarification repeats the same list. Canonicalize aliases and deduplicate same executable/package identity. Maps to DESK-013, LANG-010 and CTX-010.
10. **Open Pictures folder in File Explorer fails** — Natural folder navigation returns a generic unsafe-plan error. Resolve Windows known folders and verify Explorer destination. Maps to DESK-014.
11. **XAMPP generic name ambiguous** — “Open XAMPP” should prefer XAMPP Control Panel; htdocs remains available as an explicit folder target. Maps to DESK-013.
12. **VLC generic name ambiguous** — “Open VLC” should prefer normal VLC Media Player; skinned/reset-preferences shortcuts remain explicit options. Maps to DESK-013.
13. **Settings generic name ambiguous** — “Open Settings” should prefer Windows Settings; HP PC Privacy Settings remains explicitly addressable. Maps to DESK-013.
14. **CMD/PowerShell generic names ambiguous** — CMD should resolve Command Prompt, not unrelated iediag; generic PowerShell should prefer standard 64-bit Windows PowerShell, while ISE/x86 variants remain explicit. Maps to DESK-013.

## 3. Notifications and conversational quality

15. **Duplicate bottom notification** — Notifications section works, but same notification also appears in obsolete bottom area. Keep the working section and remove only the duplicate rendering path. Maps to UI-010.
16. **Routine app actions flood notification history** — Successful open/close actions should be confirmed in chat, not logged as persistent notifications. Reserve notification history for important events and deduplicate repeated warnings. Maps to UI-011.
17. **Cannot answer notification-history questions** — “What is the latest notification?” claims no access despite the Notifications section working. Route natural-language queries to the same history store. Maps to UI-006 (expanded acceptance).
18. **Simple questions receive overly technical answers** — “What time is it?” should receive a short natural answer, not a diagnostic timestamp and timezone dump. Maps to CONV-009.

## 4. Intended mode behaviour — clarification from the user

The user clarified that modes are PC environment workflows, not separate assistants or separate chat products. One VICE assistant and one shared general interaction surface should remain available; voice should work while any mode is active. Selecting a mode must execute its actual setup workflow:
- Gaming: prepare the gaming environment and launch selected games with verified results.
- Work: open ChatGPT and VS Code and arrange side by side where supported; restore the prior layout on exit.
- Study: activate the study environment and focus workflow while preserving timer state.
- Coding: prepare the development environment and selected tools/project context.
- Relax: switch to an appropriate power-saving profile, open the Videos/media folder and handle natural-language media requests through installed/observable players.
- Standard: general conversation and everyday PC control.

Activation, active-mode commands, exit and restoration must be treated as distinct workflow stages with preconditions, verification and rollback. Do not duplicate Standard chat history beneath every mode panel. Maps to MODE-011 and existing MODE-001…010.

## Important boundaries

- These are user-observed reproductions. They do not, by themselves, establish code-level root causes.
- Related symptoms are linked, but separate reproductions remain in the acceptance tests.
- Preserve existing fuzzy application resolver functionality; audit how aliases, inventory deduplication, clarification and executors interact before changing it.
- Routine application open/close should remain under risk-based policy without unnecessary approvals; do not weaken safeguards for ambiguous, destructive or high-impact operations.
- No source code, tests, runtime configuration, model files or database schema were changed by this requirements capture.
