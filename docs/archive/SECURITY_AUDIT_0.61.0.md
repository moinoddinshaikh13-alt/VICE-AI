# VICE AI security audit snapshot — 0.61.0-dev

Static source-level review only; not a penetration test or certification.

## Added
- Wi-Fi profile connection is restricted to the current Windows saved-profile list.
- Wi-Fi saved passwords are never retrieved or displayed.
- Wi-Fi connect/disconnect require explicit UI confirmation.
- Bluetooth actions target only exact devices returned by the current PnP inventory and require explicit confirmation.
- Windows subprocesses use argument arrays, bounded output/timeouts and no `shell=True`.
- PowerShell action is encoded as UTF-16LE Base64; device identifiers are quoted as literals.
- Nine mocked wireless-control tests pass.

## Open risks and limitations
- Windows commands and real hardware have not been exercised on Windows.
- Bluetooth device enable/disable may require administrator elevation; accessory pairing/connection is not implemented.
- Live SQLite remains plaintext; SQLCipher migration is not complete.
- Encrypted backup restore temporarily stages plaintext DB bytes on disk.
- Windows DPAPI calls and key directory/file ACLs are not verified.
- Browser DNS rebinding/TOCTOU, full data deletion across all stores, dependency SBOM/scanning and independent security review remain open.
- No physical Windows/Android integration tests or penetration test have been run.

**Release decision: development only; not production-ready.**
