# VICE AI dependency security snapshot — 0.72.0-dev

Date: 2026-11-27

## Exact direct pins

Core:
- requests 2.34.2 — PyPI release includes provenance metadata.
- pypdf 7.2.0 — released 2026-11-26 with PyPI provenance.
- python-docx 1.2.0 — latest project release shown by PyPI; release files do not show provenance.
- cryptography 50.0.2 — PyPI release includes provenance metadata.

Optional Windows system:
- psutil 7.2.2
- pycaw 20260927
- screen-brightness-control 0.27.2
- Pillow 13.0.0 — PyPI release includes provenance metadata.
- pytesseract 0.3.13

Optional:
- sqlcipher3 0.6.5
- winotify 1.1.0

Audit tooling:
- pip-audit 2.10.1 — PyPI release includes provenance metadata.
- uv 0.10.0

## Workflow files
- `pyproject.toml`: exact direct dependency declarations and optional groups.
- `lock_dependencies.bat`: creates `uv.lock` when PyPI is reachable.
- `audit_dependencies.bat`: runs pip-audit and emits `docs/pip-audit.json` plus `docs/sbom.cdx.json` (CycloneDX JSON).
- `requirements.txt` and `system-requirements-pinned.txt`: exact direct pins.

## Not completed in this build
The build environment could not resolve `pypi.org` (DNS failure). Consequently:
- No `uv.lock` full transitive lockfile was generated.
- pip-audit was not run.
- No CycloneDX SBOM or vulnerability report was generated.
- The actual resolved Windows environment has not been scanned.

Exact direct pins are not a substitute for a full transitive lockfile or vulnerability audit. Do not treat this snapshot as a clean security scan.
