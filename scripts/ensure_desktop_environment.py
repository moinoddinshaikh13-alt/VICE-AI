"""Install optional desktop dependencies only when installed versions violate the manifest."""
from __future__ import annotations

import argparse
from importlib import metadata
from pathlib import Path
import subprocess
import sys

from pip._vendor.packaging.requirements import InvalidRequirement, Requirement
from pip._vendor.packaging.version import InvalidVersion, Version


def read_requirements(manifest: Path) -> list[Requirement] | None:
    """Parse PEP 508 requirements, or return None for pip-specific directives."""
    requirements: list[Requirement] = []
    for raw_line in manifest.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            requirements.append(Requirement(line))
        except InvalidRequirement:
            # Options such as --index-url need pip's own resolver.
            return None
    return requirements


def desktop_requirements_satisfied(manifest: Path) -> bool:
    requirements = read_requirements(manifest)
    if requirements is None:
        return False

    for requirement in requirements:
        if requirement.marker is not None and not requirement.marker.evaluate():
            continue
        try:
            installed_version = metadata.version(requirement.name)
        except metadata.PackageNotFoundError:
            return False

        if requirement.specifier:
            try:
                version = Version(installed_version)
            except InvalidVersion:
                return False
            if not requirement.specifier.contains(version, prereleases=True):
                return False
    return True


def ensure_desktop_environment(
    project_root: Path,
    python_executable: str | Path = sys.executable,
) -> bool:
    """Install/update desktop dependencies only when local versions need it.

    pip's normal persistent cache is deliberately retained. Binary wheels are
    preferred so a desktop install does not unexpectedly compile Qt from source.
    Returns True when pip was invoked and False when the local environment was
    already correct.
    """
    project_root = project_root.resolve()
    manifest = project_root / "desktop-requirements.txt"
    if not manifest.is_file():
        raise FileNotFoundError(f"Desktop dependency manifest is missing: {manifest}")

    if desktop_requirements_satisfied(manifest):
        print("Desktop dependencies already satisfy the manifest; skipping PyPI.")
        return False

    print("Installing missing or incompatible desktop dependencies (pip cache retained)...")
    command = [
        str(python_executable),
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "--prefer-binary",
        "--retries",
        "5",
        "--timeout",
        "30",
        "-r",
        str(manifest),
    ]
    subprocess.run(command, cwd=str(project_root), check=True)

    if not desktop_requirements_satisfied(manifest):
        raise RuntimeError("Desktop dependency installation finished, but installed versions still do not satisfy the manifest.")
    print("Desktop dependencies installed and verified.")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Ensure VICE's optional PySide6 desktop runtime.")
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        ensure_desktop_environment(args.project_root)
    except Exception as exc:
        print(f"VICE desktop dependency setup failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
