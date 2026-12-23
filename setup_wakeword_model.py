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
import tempfile
import urllib.request
from pathlib import Path

MODEL_NAME = "sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01"
MODEL_URL = (
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/"
    + MODEL_NAME
    + ".tar.bz2"
)
MODEL_SHA256 = "f170013b4716e41b62b9bfd809687c207cef798ef9bc6534d524e17af9b6561a"
REQUIRED_FILES = (
    "tokens.txt",
    "bpe.model",
    "encoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx",
    "decoder-epoch-12-avg-2-chunk-16-left-64.onnx",
    "joiner-epoch-12-avg-2-chunk-16-left-64.int8.onnx",
)


def _model_files_ready(model_dir: Path) -> bool:
    return all((model_dir / name).is_file() for name in REQUIRED_FILES)


def _keywords_are_ready(keyword_file: Path) -> bool:
    try:
        generated = keyword_file.read_text(encoding="utf-8")
    except OSError:
        return False
    return (
        "@VICE" in generated and "@HEY_VICE" in generated
        and "#0.15" in generated and "#0.12" in generated
    )


def _model_is_ready(model_dir: Path) -> bool:
    return _model_files_ready(model_dir) and _keywords_are_ready(
        model_dir / "keywords.txt"
    )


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
    """Regenerate both wake phrases without risking the last usable keyword file."""
    raw_keywords = model_dir / "keywords_raw.txt"
    keyword_file = model_dir / "keywords.txt"
    temporary_keyword_file = model_dir / "keywords.txt.tmp"
    raw_keywords.write_text(
        "VICE :2.0 #0.15 @VICE\nHEY VICE :2.0 #0.12 @HEY_VICE\n",
        encoding="utf-8",
    )
    cli = Path(sys.executable).with_name("sherpa-onnx-cli.exe")
    if not cli.is_file():
        found = shutil.which("sherpa-onnx-cli") or shutil.which("sherpa-onnx-cli.exe")
        if not found:
            raise RuntimeError(
                "sherpa-onnx-cli was not installed in this voice environment. "
                "Install voice-optional-requirements.txt with the VICE Python interpreter."
            )
        cli = Path(found)
    try:
        subprocess.run(
            [
                str(cli), "text2token", "--tokens", str(model_dir / "tokens.txt"),
                "--tokens-type", "bpe", "--bpe-model", str(model_dir / "bpe.model"),
                str(raw_keywords), str(temporary_keyword_file),
            ],
            check=True, timeout=120,
        )
        if not _keywords_are_ready(temporary_keyword_file):
            raise RuntimeError("The generated keyword list does not contain both VICE phrases.")
        temporary_keyword_file.replace(keyword_file)
    finally:
        temporary_keyword_file.unlink(missing_ok=True)


def main() -> int:
    local_app_data = os.environ.get("LOCALAPPDATA")
    root = (
        Path(local_app_data) / "ViceAI" / "models"
        if local_app_data else Path(__file__).resolve().parent / "models"
    )
    root.mkdir(parents=True, exist_ok=True)
    model_dir = root / MODEL_NAME

    # Reuse complete model assets, but explicitly regenerate the configured phrases.
    if _model_files_ready(model_dir):
        had_valid_keywords = _keywords_are_ready(model_dir / "keywords.txt")
        try:
            _generate_keywords(model_dir)
            if not _model_is_ready(model_dir):
                raise RuntimeError("The Sherpa wake-word model failed its final integrity check.")
            print(f"Sherpa wake-word model verified; VICE and HEY VICE keywords regenerated: {model_dir}")
            return 0
        except Exception as exc:
            if had_valid_keywords:
                print(f"Keyword regeneration failed; preserving the previously verified model: {exc}", file=sys.stderr)
                return 0
            print(f"Sherpa wake-word keyword generation failed: {exc}", file=sys.stderr)
            return 1

    archive_path = root / f"{MODEL_NAME}.tar.bz2"
    staging_root = Path(tempfile.mkdtemp(prefix=f".{MODEL_NAME}-", dir=root))
    backup_dir = root / f".{MODEL_NAME}.previous"
    moved_existing = False
    try:
        print("Downloading the small offline VICE wake-word model...")
        _download(MODEL_URL, archive_path)
        _verify_sha256(archive_path)
        _safe_extract(archive_path, staging_root)
        staged_model_dir = staging_root / MODEL_NAME
        if not _model_files_ready(staged_model_dir):
            raise RuntimeError("The downloaded archive is missing required ONNX model files.")
        _generate_keywords(staged_model_dir)
        if not _model_is_ready(staged_model_dir):
            raise RuntimeError("The staged Sherpa wake-word model failed its integrity check.")

        # Replace an incomplete installation only after the staged model is verified.
        if backup_dir.exists():
            shutil.rmtree(backup_dir, ignore_errors=True)
        if model_dir.exists():
            shutil.move(str(model_dir), str(backup_dir))
            moved_existing = True
        try:
            os.replace(staged_model_dir, model_dir)
        except Exception:
            if moved_existing and backup_dir.exists() and not model_dir.exists():
                shutil.move(str(backup_dir), str(model_dir))
                moved_existing = False
            raise
        if backup_dir.exists():
            shutil.rmtree(backup_dir, ignore_errors=True)
        print(f"Sherpa wake-word model installed and verified: {model_dir}")
        return 0
    except Exception as exc:
        if moved_existing and backup_dir.exists() and not model_dir.exists():
            try:
                shutil.move(str(backup_dir), str(model_dir))
            except OSError:
                print(f"WARNING: previous model backup remains at {backup_dir}", file=sys.stderr)
        print(f"Sherpa wake-word setup failed; existing model data was preserved: {exc}", file=sys.stderr)
        return 1
    finally:
        shutil.rmtree(staging_root, ignore_errors=True)
        try:
            archive_path.unlink(missing_ok=True)
        except OSError:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
