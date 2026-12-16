# VICE AI 0.78.1-dev — dependency security audit

Date: 2026-11-28

## Scope

This report summarizes automated third-party dependency vulnerability scanning performed by the VICE validation workflow. It is not a source-code audit, penetration test, threat-model review or guarantee that VICE is vulnerability-free.

Authoritative run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46145862223

## Results

| Resolved environment | Dependency records | pip-audit findings |
|---|---:|---:|
| Linux | 61 | **0 known vulnerabilities** |
| Windows | 64 | **0 known vulnerabilities** |

Both audits completed successfully. The workflow also generated:
- Universal `uv.lock`
- Linux and Windows resolved requirement exports
- Linux and Windows pip-audit JSON reports
- Linux and Windows CycloneDX JSON SBOMs

All evidence is included under `release-evidence/` in the Phase 1 package.

## Dependency remediation

The Pillow pin was raised to 13.0.0, which requires Python 3.11 or later. Python 3.10 was removed from the supported CI/install matrix; supported versions are Python 3.11–3.14.

## Limitations and remaining work

- pip-audit detects known advisories for resolved Python packages; it does not assess VICE application logic, operating-system APIs, Android permissions, cryptographic design or runtime configuration.
- No independent security review or penetration test has been completed.
- Physical Windows and Android acceptance remains pending.
- Database encryption remains OFF by default pending the supervised target-device test session.

**Conclusion:** the dependency audit gate passed with zero reported findings on both Linux and Windows. Do not interpret this as an independent security certification.
