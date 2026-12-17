"""Regenerate the checked-in release manifest from the exact package payload.

The package builder remains the single source of truth for inclusion/exclusion
rules and SHA-256 calculation. This command writes the verified manifest back
to the repository so the source tree and every generated archive stay aligned.
"""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import zipfile
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from package_release import build


def sync_manifest(source: Path) -> dict:
    source = source.resolve(strict=True)
    manifest_path = source / "VICE_RELEASE_MANIFEST.json"
    with tempfile.TemporaryDirectory(prefix="vice-manifest-") as temp_dir:
        archive_path = Path(temp_dir) / "VICE-release-manifest-check.zip"
        result = build(source, archive_path)
        with zipfile.ZipFile(archive_path, "r") as archive:
            manifest_bytes = archive.read("VICE_RELEASE_MANIFEST.json")
        manifest = json.loads(manifest_bytes.decode("utf-8"))
        if manifest["file_count"] != len(manifest["files"]) + 1:
            raise RuntimeError("Generated manifest file_count is inconsistent.")
        manifest_path.write_bytes(manifest_bytes)

    # Re-read the checked-in bytes and ensure they are exactly the verified
    # manifest emitted by package_release.build().
    if manifest_path.read_bytes() != manifest_bytes:
        raise RuntimeError("Checked-in release manifest differs from verified output.")
    return {
        "manifest": str(manifest_path),
        "file_count": manifest["file_count"],
        "payload_files": len(manifest["files"]),
        "package_sha256": result["sha256"],
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    print(json.dumps(sync_manifest(args.source), indent=2))
