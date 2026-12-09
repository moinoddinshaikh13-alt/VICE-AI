"""Install the optional offline Sherpa-ONNX wake-word model.

The model is stored under LocalAppData so VICE updates do not download it again.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

MODEL_NAME = "sherpa-onnx-kws-zipformer-zh-en-3M-2025-12-20"
MODEL_URL = (
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/"
    + MODEL_NAME
    + ".tar.bz2"
)
MODEL_SHA256 = "68447f4fbc67e70eee3a93961f36e81e98f47aef73ce7e7ca00885c6cd3616a6"
REQUIRED_FILES = (
    "tokens.txt",
    "en.phone",
    "encoder-epoch-13-avg-2-chunk-8-left-64.int8.onnx",
    "decoder-epoch-13-avg-2-chunk-8-left-64.onnx",
    "joiner-epoch-13-avg-2-chunk-8-left-64.int8.onnx",
)


def _model_is_ready(model_dir: Path) -> bool:
    return all((model_dir / name).is_file() for name in REQUIRED_FILES) and (
        model_dir / "keywords.txt"
    ).is_file()


def _download(url: str, destination: Path) -> None:
    request = urllib.request.Request(
        url, headers={"User-Agent": "VICE-AI-Voice-Setup/1.0"}
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        with destination.open("wb") as output:
            shutil.copyfileobj(response, output, length=1024 * 1024)


def _verify_sha256(path: Path) -> None:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != MODEL_SHA256:
        raise RuntimeError("The wake-word model archive SHA-256 did not match the pinned release digest.")


def _safe_extract(archive_path: Path, destination: Path) -> None:
    root = destination.resolve()
    with tarfile.open(archive_path, "r:bz2") as archive:
        members = archive.getmembers()
        for member in members:
            if (
                member.issym() or member.islnk() or member.isdev()
                or not (member.isfile() or member.isdir())
            ):
                raise RuntimeError(f"Refusing unsafe model archive entry: {member.name}")
            target = (destination / member.name).resolve()
            if os.path.commonpath((str(root), str(target))) != str(root):
                raise RuntimeError(f"Refusing model archive path traversal: {member.name}")
        archive.extractall(destination, members=members)


def _generate_keywords(model_dir: Path) -> None:
    raw_keywords = model_dir / "keywords_raw.txt"
    keyword_file = model_dir / "keywords.txt"
    raw_keywords.write_text(
        "VICE @VICE\nHEY VICE @HEY_VICE\n",
        encoding="utf-8",
    )
    cli = Path(sys.executable).with_name("sherpa-onnx-cli.exe")
    if not cli.is_file():
        found = shutil.which("sherpa-onnx-cli") or shutil.which("sherpa-onnx-cli.exe")
        if not found:
            raise RuntimeError("sherpa-onnx-cli was not installed with sherpa-onnx.")
        cli = Path(found)
    subprocess.run(
        [
            str(cli),
            "text2token",
            "--tokens",
            str(model_dir / "tokens.txt"),
            "--tokens-type",
            "phone+ppinyin",
            "--lexicon",
            str(model_dir / "en.phone"),
            str(raw_keywords),
            str(keyword_file),
        ],
        check=True,
        timeout=120,
    )
    generated = keyword_file.read_text(encoding="utf-8")
    if "@VICE" not in generated or "@HEY_VICE" not in generated:
        raise RuntimeError("The generated keyword list does not contain both VICE phrases.")


def main() -> int:
    local_app_data = os.environ.get("LOCALAPPDATA")
    root = (
        Path(local_app_data) / "ViceAI" / "models"
        if local_app_data
        else Path(__file__).resolve().parent / "models"
    )
    root.mkdir(parents=True, exist_ok=True)
    model_dir = root / MODEL_NAME
    if _model_is_ready(model_dir):
        print(f"Sherpa wake-word model already installed: {model_dir}")
        return 0

    if model_dir.exists():
        shutil.rmtree(model_dir)
    archive_path = root / f"{MODEL_NAME}.tar.bz2"
    try:
        print("Downloading the small offline VICE wake-word model...")
        _download(MODEL_URL, archive_path)
        _verify_sha256(archive_path)
        _safe_extract(archive_path, root)
        if not all((model_dir / name).is_file() for name in REQUIRED_FILES):
            raise RuntimeError("The downloaded archive is missing required ONNX model files.")
        _generate_keywords(model_dir)
        if not _model_is_ready(model_dir):
            raise RuntimeError("The Sherpa wake-word model failed its final integrity check.")
        print(f"Sherpa wake-word model installed: {model_dir}")
        return 0
    except Exception as exc:
        if model_dir.exists():
            shutil.rmtree(model_dir, ignore_errors=True)
        print(f"Sherpa wake-word setup failed: {exc}", file=sys.stderr)
        return 1
    finally:
        try:
            archive_path.unlink(missing_ok=True)
        except OSError:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
