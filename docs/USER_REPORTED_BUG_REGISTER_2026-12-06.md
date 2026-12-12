# User-reported bug register — maintained 2026-12-10

**Source:** defects reported while testing a local aites5 archive. Repository fixes below are on feature/phase1-8-integrated-completion; the local archive was downloaded on December 2 and is older than the current GitHub branch.

**Latest audited source HEAD:** `b018fecad589b503bb78c68e2be2d2d6668f7060`.  
**Latest full CI:** [run #1359](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/48547371827) passed **13/13 jobs**; 687 tests passed in each Linux/Windows Python regression suite and in the clean Windows package test. Android debug build, dependency audits/SBOMs and Windows clean-install/package smoke passed.  
**PR #15:** open, draft and unmerged. Main remains unchanged; branch is two commits behind main and must not be rebased/merged without explicit review.

## Status legend

- **Source fix + CI:** code change and regression tests are in the branch; the latest full CI passed. This is not physical-device acceptance.
- **Partial:** behavior is improved, but a reliable postcondition or target-device test remains.
- **Device test pending:** requires the user's actual Windows GUI, installed apps, microphone or speakers.
- **Blocked / clarify:** the relevant page or control could not be identified in the current repository source.

## Defect ledger

| ID | Reported issue | Repository change | Remaining verification |
|---|---|---|---|
| BUG-001 | Saying “open settings” produced a response but did not open Settings | Windows Settings is now an explicit ms-settings: launch target. “Open VICE settings” opens VICE's internal settings drawer. | Test both commands on Windows and confirm the intended destination |
| BUG-002 | VICE could report a launch without proving the window appeared | Launch responses distinguish Windows accepting a ShellExecute request from process-level verification. Unverifiable ShellExecute launches are not described as confirmed windows. | **Partial:** add/validate window-level postconditions for ShellExecute targets |
| BUG-003 | Applications did not launch reliably | Explicit app resolution uses the current local inventory and bounded typo-tolerant matching; system locations have dedicated safe launch entries. | Test representative installed applications (including WhatsApp and EA SPORTS FC 26 where installed) and report any failure; CI discovery fixtures do not prove these titles are present or launchable on the target PC |
| BUG-004 | Application launching felt slow | Application discovery is cached for 30 seconds and warmed in a background thread after startup. | Measure first and repeat launch latency on the target laptop |
| BUG-005 | “Hey VICE” and “VICE” did not activate wake-word listening | UI remains STARTING until the Vosk microphone stream opens; partial and final wake-word hypotheses remain supported. | **Device test pending:** detection accuracy, missed triggers and false triggers |
| BUG-006 | Applications scrollbar did not respond to the mouse wheel | Root-level wheel routing now scrolls the Applications canvas even when the pointer is over nested cards and controls. | Verify on the target Windows UI |
| BUG-007 | Other scrollable interfaces might have the same wheel issue | Wheel routing covers the Applications canvas, settings drawer and nested chat transcripts; the chat-history Listbox retains native scrolling. | Verify every visible scroll surface with wheel, scrollbar drag and trackpad |
| BUG-008 | File Management settings could not be opened | No dedicated File Management Settings page or matching route was found in the current branch; the existing device/settings drawer is now scrollable. | **Blocked / clarify:** identify the exact button/page with its label or a screenshot before inventing a new screen |
| BUG-009 | WhatsApp, FC 26 and other installed apps were missing | Discovery now merges Start Menu shortcuts, registered packaged apps from Windows Get-StartApps, uninstall-registry entries with valid executable icons, validated local Steam-library games and known Windows targets. | **Device test pending:** confirm WhatsApp and EA SPORTS FC 26 appear on the user's PC |
| BUG-010 | Voice capture stopped after a fixed seven seconds | Push-to-talk now uses adaptive RMS voice activity detection, 300 ms pre-roll, silence hangover, an initial-speech timeout and a configurable maximum duration (30 seconds by default). | **Device test pending:** quiet speech, room noise, long utterances and natural pauses |
| BUG-011 | Spoken “open Recycle Bin” generated a plan but did not open it | Recycle Bin is a dedicated allowlisted Windows shell target; voice-prefix normalization supports “Hey VICE, open …” in one utterance. | Test Recycle Bin and other Windows system locations on Windows |
| BUG-012 | Typing mistakes prevented commands from being understood | Near-match action verbs and unambiguous app names are normalized against the local inventory; ambiguous matches are rejected. | Test common typos and ensure ambiguous targets ask for clarification |
| BUG-013 | Spoken sentences and partially recognized words were not interpreted reliably | Wake-prefix stripping and conservative multiword/partial-token matching now feed the same command path; unknown/ambiguous targets are not guessed. | **Device test pending:** actual Faster-Whisper transcripts, accent/noise cases and command execution |

| BUG-014 | FC 26 fuzzy matching could select an uninstaller/repair/setup entry if it appeared in the app inventory | Maintenance/uninstaller labels are now filtered from Start Menu, packaged-app, Steam and registry sources and from explicit app-name matching. Regression tests cover uninstaller-only and real-game-plus-uninstaller inventories. | **Source + CI:** passed run #1359; actual game presence/launch still requires target-PC acceptance |
| BUG-015 | File Explorer launched by absolute explorer.exe path could be reported as failed because its launcher process exits/reuses an existing process | Absolute Explorer paths are recognized by Windows basename and opened with ShellExecute; absence of a process handle is reported as unverified, not failed. | **Source + CI:** passed run #1359; verify the Explorer window/folder on target Windows |
| BUG-016 | Python 3.14 emitted a tarfile extraction-filter deprecation warning | The Parakeet archive extractor now passes the explicit data filter on Python 3.12+ and retains the validated Python 3.11-compatible path. | **Source + CI:** both version branches covered and run #1359 passed |
| BUG-017 | Duplicate push and PR events caused redundant full CI matrices and superseded pending runs | Removed the separate push trigger, unified concurrency by source branch and retained manual dispatch. The `paths-ignore` filter skips fully documentation-only PR diffs; docs-only commits in a mixed code PR may still retrigger CI. Checkout/setup-python, artifact, Java, Android SDK and Gradle actions upgraded to Node 24-compatible majors; CI token is read-only. | **Source + CI:** run #1359 passed; one PR matrix per source-branch update |


## Additional audit findings fixed (not user-reported entries)

- The ASR acceptance benchmark now calls the Faster-Whisper adapter with its supported signature and uses the configured recording sample rate.
- Qwen model readiness checks the pinned processor/tokenizer/chat-template/weight assets, preventing a partial cache from being treated as a complete install.
- The Parakeet archive extractor retains manual path/symlink/device checks and uses the explicit tarfile data filter where supported.
- The latest 13-job run confirms the fixes above; target-device voice accuracy/latency and physical app-launch behavior remain unverified.

## Important local test-environment note

The December 2 aites5 archive contains nested project folders. The earlier ModuleNotFoundError: cryptography occurred when launching with global py -3.12; the project's .venv already reported cryptography 50.0.2. Launch from the inner repository directory with:

```powershell
.\.venv\Scripts\python.exe .\main.py
```

Do not use that older archive to validate the December 6 branch fixes. A fresh test package is produced by the current CI run, but installation on the user's laptop remains deferred until repository work is complete.

## Acceptance boundary

The CI result #1359 proves automated source, test, packaging and clean-installer checks on source HEAD `b018fecad589b503bb78c68e2be2d2d6668f7060`. It does not prove microphone/wake-word performance, visual scrolling behavior, successful opening of the user's installed WhatsApp/FC 26 applications, or File Management Settings behavior. BUG-008 remains unimplemented until the intended screen is identified. Do not mark this register fully closed until applicable target-Windows acceptance is recorded.