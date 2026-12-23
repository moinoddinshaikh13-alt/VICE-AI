"""Fail CI if removed legacy wake-vendor references reappear in tracked files."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKENS = (
    "porcu" + "pine",
    "pico" + "voice",
    "pv" + "porcu" + "pine",
    "pv" + "accesskey",
)


def scan(root: Path = ROOT) -> list[tuple[str, str]]:
    try:
        paths = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=root,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ).stdout.decode("utf-8", errors="strict").split("\0")
    except (OSError, subprocess.CalledProcessError, UnicodeDecodeError) as exc:
        raise RuntimeError(f"Unable to enumerate tracked repository files: {exc}") from exc
    findings = []
    for relative in filter(None, paths):
        path = root / relative
        if not path.is_file():
            continue
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise RuntimeError(f"Unable to audit {relative}: {exc}") from exc
        if b"\0" in data:
            continue
        text = data.decode("utf-8", errors="replace").casefold()
        for token in TOKENS:
            if token in text:
                findings.append((relative, token))
    return findings


def main() -> int:
    findings = scan()
    if findings:
        for path, token in findings:
            print(f"LEGACY WAKE REFERENCE: {path}: {token}")
        return 1
    print("Legacy wake-vendor audit passed: no forbidden references in tracked files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
