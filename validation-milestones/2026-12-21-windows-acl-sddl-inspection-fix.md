# Windows ACL SDDL inspection correction — comprehensive validation

- Source branch: `feature/vice-complete-refinement`
- Corrective source commit under validation: `46b674bffa04728b70f1c4b698c8a3a5e581ee90`
- Scope: test-only correction in `tests/test_windows_acl.py`.
- The PowerShell integration test now obtains the access-control SDDL using `GetSecurityDescriptorSddlForm(Access)` instead of relying on the `$acl.Sddl` property.
- Reason for rerun: the previous comprehensive run failed in the Windows ACL integration test because the SDDL inspection returned an empty value in the runner context.
- Acceptance criteria:
  1. Windows Python 3.11, 3.12, 3.13 and 3.14 regression/security matrix passes, including the real `icacls` ACL test.
  2. Windows Python 3.14 core compatibility passes.
  3. Windows clean-install/package smoke test passes.
  4. Linux regression matrix, dependency audits/SBOM, and Android companion build pass.
- This file records the validation request only. The ACL correction is not considered fully validated until the Windows jobs pass.
