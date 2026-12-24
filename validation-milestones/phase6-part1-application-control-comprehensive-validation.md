# Phase 6 Part 1 — Application discovery and PC control comprehensive validation

Milestone purpose: run the repository's comprehensive VICE validation workflow against the exact `vice-reset` source checkpoint containing the Phase 6 Part 1 application discovery, identity, launch verification, task continuity, compound navigation, clarification, UI automation and capability-reporting changes.

Acceptance evidence required from this run:
- Linux Python 3.11, 3.12, 3.13 and 3.14 full regression suites and compilation.
- Windows Python 3.11, 3.12, 3.13 and 3.14 full regression suites plus disposable real-Windows SQLCipher, DPAPI, ACL, migration and recovery acceptance.
- Windows Python 3.14 desktop/Tk runtime and regression smoke.
- Dependency lock verification, Linux and Windows dependency audits and SBOM generation.
- Android companion build and unit tests.
- Windows clean-install/package smoke and packaged-source regression suite.

This hosted validation does not replace physical acceptance on the user's HP Victus. In particular, live WhatsApp/packaged-app window discovery, actual Chrome navigation, interactive UI Automation against installed desktop applications, and user-specific app inventory still require device acceptance.

Do not mark Phase 6 Part 1 fully accepted unless all required jobs pass and physical-device acceptance is recorded separately.
