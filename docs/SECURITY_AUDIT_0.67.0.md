# VICE AI security audit snapshot — 0.67.0-dev

Static source-level review only; not a penetration test or certification.

## Added
- Toast notifications are disabled by default and require explicit user opt-in.
- App monitoring is disabled until explicitly started and requires a user-maintained process-name watchlist.
- Monitor collects only PID and process name; it does not collect command lines, executable paths, window titles or process content.
- Watchlist is bounded to 50 process names, validated and stored under the current user's LOCALAPPDATA.
- Background monitoring stops on app shutdown.
- Seventeen app-monitor/notification tests pass.

## Open risks and limitations
- Windows toast behavior and lock-screen visibility have not been tested on Windows.
- Process enumeration and monitor reliability have not been tested on target Windows versions.
- Live SQLite remains plaintext; SQLCipher migration is not complete.
- Encrypted backup restore temporarily stages plaintext DB bytes on disk.
- DPAPI calls and key ACLs are not verified.
- No independent security review or penetration test.
- Physical Windows/Android integration remains pending.

**Release decision: development only; not production-ready.**
