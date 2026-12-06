# User-reported bug register — 2026-12-06

**Source:** defects reported while testing a local aites5 archive. Repository fixes below are on feature/phase1-8-integrated-completion; the local archive was downloaded on December 2 and is older than the current GitHub branch.

**Latest audited application/test commit:** `efef62fae1b00b7aec8608af931fa1bccb1d6d51` (subsequent commits in this audit update documentation only).  
**Latest previously verified full CI:** run [#883](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47676528537) passed **13/13 jobs** on the preceding commit. Validation for the new workflow-history reliability changes is queued in runs [#898](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47678095919) and [#899](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47678102680); current code HEAD is not yet declared CI-green. Earlier runs #768/#769 are historical evidence for the earlier source batch.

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

## Important local test-environment note

The December 2 aites5 archive contains nested project folders. The earlier ModuleNotFoundError: cryptography occurred when launching with global py -3.12; the project's .venv already reported cryptography 50.0.2. Launch from the inner repository directory with:

```powershell
.\.venv\Scripts\python.exe .\main.py
```

Do not use that older archive to validate the December 6 branch fixes. A fresh test package is produced by the current CI run, but installation on the user's laptop remains deferred until repository work is complete.

## Acceptance boundary

The CI result proves automated source, test, packaging and clean-installer checks. It does not prove microphone/wake-word performance, visual scrolling behavior, successful opening of the user's installed WhatsApp/FC 26 applications, or File Management Settings behavior. BUG-008 remains unimplemented until the intended screen is identified. Do not mark this register fully closed until applicable target-Windows acceptance is recorded.