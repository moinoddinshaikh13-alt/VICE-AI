"""VICE package metadata. VERSION.txt is the canonical release-version source."""
from pathlib import Path


def _read_release_version():
    version_file = Path(__file__).resolve().parent.parent / "VERSION.txt"
    try:
        label = version_file.read_text(encoding="utf-8").splitlines()[0].split()[-1]
    except (OSError, IndexError):
        return "0+unknown"
    return label[:-4] + ".dev0" if label.endswith("-dev") else label


__version__ = _read_release_version()
del _read_release_version
