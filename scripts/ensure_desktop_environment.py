"""Install optional desktop dependencies only when the pinned versions are absent."""
from __future__ import annotations

import argparse
from importlib import metadata
from pathlib import Path
import re
import subprocess
import sys


_PINNED_REQUIREMENT = re.compile(
    r"^([A-Za-z0-9][A-Za-z0-9._-]*)\\s*==\\s*([A-Za-z0-9][A-Za-z0-9.!+_-]*)$"
)


def read_pinned_requirements(manifest: Path) -> list[tuple[str, str]] | None:
    """Return exact pins, or None when the manifest needs normal pip resolution."""
    requirements: list[tuple[str, str]] = []
    for raw_line in manifest.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        match = _PINNED_REQUIREMENT.fullmatch(line)
        if match is None:
            return None
        requirements.append((match.group(1), match.group(2)))
    return requirements


def desktop_requirements_satisfied(manifest: Path) -> bool:
    requirements = read_pinned_requirements(manifest)
    if requirements is None:
        return False
    for name, expected_version in requirements:
        try:
            installed_version = metadata.version(name)
        except metadata.PackageNotFoundError:
            return False
        if installed_version != expected_version:
            return False
    return True


def ensure_desktop_environment(
    project_root: Path,
    python_executable: str | Path = sys.executable,
) -> bool:
    """Install/update the desktop manifest only when local versions need it.

    pip's normal persistent cache is deliberately retained. Binary wheels are
    required so a desktop install never unexpectedly compiles Qt from source.
    Returns True when pip was invoked and False when the local environment was
    already correct.
    """
    project_root = project_root.resolve()
    manifest = project_root / "desktop-requirements.txt"
    if not manifest.is_file():
        raise FileNotFoundError(f"Desktop dependency manifest is missing: {manifest}")

    if desktop_requirements_satisfied(manifest):
        print("Pinned desktop dependencies are already installed; skipping PyPI.")
        return False

    print("Installing missing or changed desktop dependencies (pip cache retained)...")
    command = [
        str(python_executable),
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "--prefer-binary",
        "--only-binary=:all:",
        "--retries",
        "5",
        "--timeout",
        "30",
        "-r",
        str(manifest),
    ]
    subprocess.run(command, cwd=str(project_root), check=True)

    if not desktop_requirements_satisfied(manifest):
        raise RuntimeError("Desktop dependency installation finished, but pinned versions did not validate.")
    print("Pinned desktop dependencies installed and verified.")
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
