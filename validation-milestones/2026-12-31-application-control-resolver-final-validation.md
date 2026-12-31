# VICE RESET application-control and resolver validation milestone — 2026-12-31

This milestone requests the full cross-platform validation workflow for the current `vice-reset` source state.

## Source and focused validation

- Application-control/resolver source commit under validation: `418d3dcf79ea8765dbfd9e041928cd3f155e7233`.
- Latest progress-log commit: `54dc8001c4ea68d8febe9905aaca5dde08149e10`.
- Focused workflow run #1982: passed.
- Fast Python regression suite: 2,399 tests, 19 skipped, 0 failures.
- Sherpa real-model keyword/acoustic smoke: passed. The eSpeak-generated Hey VICE sample remains skipped when its known-keyword control does not validate the synthetic audio; the upstream English sample/stream API test passed.

## Specific regressions validated in the focused run

- Real `vice.agent.execute_approved` Emergency Stop race at the application launch side-effect gate: passed.
- Native Win32 close denial/UIPI boundary: passed.
- Native Win32 activation/foreground permission denial: passed.
- Process termination `psutil.AccessDenied` handling without a forceful fallback: passed.
- Legacy application resolver compatibility suite, including FC variants, fuzzy ambiguity, Calculator aliases, Google Chrome aliases, ASR spacing/token order, saved aliases, duplicate names, and identity-bound candidate selection: passed.
- Existing application discovery tests, including merged Calculator display-label aliases: passed.

## Required comprehensive workflow

Run the `VICE validation` workflow on this branch. It covers Linux Python 3.11–3.14, Windows Python 3.11–3.14 with SQLCipher/DPAPI/ACL acceptance, Windows Python 3.14 desktop compatibility, Linux and Windows dependency audits/SBOMs, Android companion build/unit tests, and Windows clean-install/package smoke.

Do not mark the milestone complete until every required workflow job succeeds. A workflow success does not replace physical acceptance on the user's target Windows PC; actual installed-app launch, existing-window behavior, close/minimize/restore, and elevated-process permission behavior still require target-device verification.
