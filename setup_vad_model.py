#!/usr/bin/env python3
"""Install the small local Silero VAD model used by Sherpa-ONNX."""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

MODEL_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/silero_vad.onnx"
MODEL_SIZE = 643854
MODEL_SHA256 = "9e2449e1087496d8d4caba907f23e0bd3f78d91fa552479bb9c23ac09cbb1fd6"


def _data_root() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local) / "ViceAI"
    return Path.home() / ".viceai"


def model_path() -> Path:
    return _data_root() / "models" / "silero-vad" / "silero_vad.onnx"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_model(path: Path) -> bool:
    try:
        return path.is_file() and path.stat().st_size == MODEL_SIZE and _sha256(path) == MODEL_SHA256
    except OSError:
        return False


def _download(url: str, destination: Path) -> None:
    last_error = None
    for attempt in range(3):
        try:
            request = urllib.request.Request(
                url, headers={"User-Agent": "VICE-AI-Silero-VAD-Installer"}
            )
            with urllib.request.urlopen(request, timeout=45) as response, destination.open("wb") as output:
                shutil.copyfileobj(response, output)
            return
        except (OSError, urllib.error.URLError) as exc:
            last_error = exc
            destination.unlink(missing_ok=True)
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Silero VAD download failed after 3 attempts: {last_error}")


def install(*, force: bool = False) -> bool:
    destination = model_path()
    if not force and verify_model(destination):
        print(f"Silero VAD is already installed: {destination}")
        return True

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(".onnx.part")
    temporary.unlink(missing_ok=True)
    try:
        print("Downloading the small Silero VAD ONNX model...")
        _download(MODEL_URL, temporary)
        if temporary.stat().st_size != MODEL_SIZE:
            raise RuntimeError(
                f"Silero VAD size mismatch: expected {MODEL_SIZE}, got {temporary.stat().st_size}"
            )
        actual = _sha256(temporary)
        if actual != MODEL_SHA256:
            raise RuntimeError(f"Silero VAD SHA-256 mismatch: {actual}")
        os.replace(temporary, destination)
        notice = destination.parent / "MODEL_NOTICE.txt"
        try:
            notice.write_text(
                "Silero VAD ONNX model\n"
                "Source: https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/silero_vad.onnx\n"
                "Model license: MIT\n"
                f"SHA-256: {MODEL_SHA256}\n",
                encoding="utf-8",
            )
        except OSError as exc:
            print(f"Warning: could not write model notice: {exc}")
        print(f"Silero VAD installed: {destination}")
        return True
    except Exception as exc:
        temporary.unlink(missing_ok=True)
        print(f"Silero VAD installation failed: {exc}")
        return False


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="check the cached model without downloading")
    parser.add_argument("--force", action="store_true", help="download and verify a fresh copy")
    args = parser.parse_args(argv)
    path = model_path()
    if args.check:
        if verify_model(path):
            print(f"Silero VAD ready: {path}")
            return 0
        print(f"Silero VAD missing or invalid: {path}")
        return 1
    return 0 if install(force=args.force) else 1


if __name__ == "__main__":
    raise SystemExit(main())
