# Windows ACL integration inspection update

The Windows ACL integration test no longer depends on PowerShell's optional
Microsoft.PowerShell.Security module. The earlier Windows runner failures
showed that `Get-Acl` could not be loaded even though the command was
discoverable. The test captures the DACL through `icacls /save` and reads
the current user's SID through `whoami /user`.

The first `icacls /save` implementation exposed two additional test issues
in comprehensive run #2179:
- The saved file stores each relative path and its SDDL descriptor on
  separate lines. The parser now pairs those lines before inspecting ACEs.
- SDDL can use aliases for well-known principals. The test expands `SY`
  to LocalSystem (S-1-5-18), `WD` to Everyone (S-1-1-0), and recognizes
  `LA` as the built-in local Administrator only when `whoami` confirms
  the current SID has the built-in Administrator RID (500).

The same run also caught over-escaped backslashes in two mocked ACL command
assertions. Those expected command arguments have been corrected. Focused
regression tests now cover SDDL alias normalization.

This is a test-inspection correction only. The production ACL-hardening
implementation and its current-user-plus-SYSTEM policy are unchanged.

Validation acceptance: all Windows Python matrix jobs must pass the real file
and directory ACL integration test, the full cross-platform Python regression
matrix must pass, and the comprehensive workflow must pass before this issue
is marked closed.
