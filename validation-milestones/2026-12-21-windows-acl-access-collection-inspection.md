# Windows ACL integration inspection update

The Windows ACL integration test no longer depends on PowerShell's optional
Microsoft.PowerShell.Security module. The earlier Windows runner failures
showed that `Get-Acl` could not be loaded even though the command was
discoverable. The test now captures the DACL through `icacls /save` and reads
the current user's SID through `whoami /user`.

The saved DACL uses SDDL trustee identifiers. Well-known principals can be
represented by two-character aliases rather than numeric SIDs; in particular,
`SY` represents LocalSystem (S-1-5-18), while `WD` represents Everyone
(S-1-1-0). The test now normalizes those aliases before asserting that the
DACL contains exactly the current user and LocalSystem. A focused parser
regression test covers the alias normalization.

This is a test-inspection correction only. The production ACL-hardening
implementation and its current-user-plus-SYSTEM policy are unchanged.

Validation acceptance: all Windows Python matrix jobs must pass the real file
and directory ACL integration test, and the complete comprehensive workflow
must pass before this issue is marked closed.
