"""Install VICE's local Qwen3-ASR and NVIDIA Parakeet models.

The Qwen Transformers environment and both model caches live under LocalAppData
so updates to the VICE source folder do not reinstall or redownload them.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import venv
from pathlib import Path, PurePosixPath

QWEN_MODEL_ID = "Qwen/Qwen3-ASR-0.6B-hf"
QWEN_MODEL_REVISION = "7f1569a48a89f3e3f4dc3a5c9d28bddd903bc76c"
QWEN_REQUIRED_FILES = (
    "config.json", "generation_config.json", "processor_config.json",
    "tokenizer.json", "tokenizer_config.json", "chat_template.jinja",
    "model.safetensors",
)
PARAKEET_MODEL_NAME = "sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8"
PARAKEET_URL = (
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
    + PARAKEET_MODEL_NAME + ".tar.bz2"
)
PARAKEET_SHA256 = "1495e91b59d7fc53ddca91f3431758ec99f8fa253fdb0e1e851be0f72b14b0f9"
PARAKEET_ARCHIVE_SIZE = 487211443
PARAKEET_REQUIRED_FILES = (
    "encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt",
)


def _data_root() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local) / "ViceAI"
    return Path.home() / ".viceai"


def _qwen_python() -> Path:
    return _data_root() / "asr-environments" / "qwen3-asr-py312" / "Scripts" / "python.exe"


def _qwen_model_dir() -> Path:
    return _data_root() / "models" / "Qwen3-ASR-0.6B-hf"


def _parakeet_model_dir() -> Path:
    return _data_root() / "models" / PARAKEET_MODEL_NAME


def _parakeet_ready(path: Path) -> bool:
    return all((path / name).is_file() for name in PARAKEET_REQUIRED_FILES)


def _qwen_ready(path: Path) -> bool:
    """Treat a Qwen cache as ready only when every pinned runtime asset exists."""
    return all((path / name).is_file() for name in QWEN_REQUIRED_FILES)


def _run(command: list[str], *, timeout: int = 1800) -> None:
    print("+", subprocess.list2cmdline(command))
    subprocess.run(command, check=True, timeout=timeout)


def _download(url: str, destination: Path) -> None:
    request = urllib.request.Request(
        url, headers={"User-Agent": "VICE-AI-ASR-Setup/1.0"}
    )
    last_error = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                with destination.open("wb") as output:
                    shutil.copyfileobj(response, output, length=1024 * 1024)
            return
        except (OSError, urllib.error.URLError) as exc:
            last_error = exc
            destination.unlink(missing_ok=True)
            if attempt == 2:
                break
            delay = 2 ** (attempt + 1)
            print(f"Model download attempt {attempt + 1} failed; retrying in {delay}s: {exc}")
            time.sleep(delay)
    raise RuntimeError(f"Could not download the Parakeet model after 3 attempts: {last_error}") from last_error


def _verify_parakeet_archive(path: Path) -> None:
    if path.stat().st_size != PARAKEET_ARCHIVE_SIZE:
        raise RuntimeError(
            f"Parakeet archive size mismatch: expected {PARAKEET_ARCHIVE_SIZE}, "
            f"received {path.stat().st_size} bytes."
        )
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != PARAKEET_SHA256:
        raise RuntimeError("Parakeet archive SHA-256 did not match the pinned digest.")


def _safe_extract(archive_path: Path, destination: Path) -> None:
    root = destination.resolve()
    with tarfile.open(archive_path, "r:bz2") as archive:
        members = archive.getmembers()
        for member in members:
            if "\x00" in member.name:
                raise RuntimeError(f"Refusing unsafe Parakeet archive entry: {member.name!r}")
            path = PurePosixPath(member.name.replace("\\", "/"))
            if (
                path.is_absolute()
                or any(part in {"..", ""} or ":" in part for part in path.parts)
                or member.issym()
                or member.islnk()
                or member.isdev()
                or not (member.isfile() or member.isdir())
            ):
                raise RuntimeError(f"Refusing unsafe Parakeet archive entry: {member.name}")
            target = (destination.joinpath(*path.parts)).resolve()
            if os.path.commonpath((str(root), str(target))) != str(root):
                raise RuntimeError(f"Refusing Parakeet archive path traversal: {member.name}")
        if sys.version_info >= (3, 12):
            # Use the explicit data filter on runtimes that support it. The
            # archive members are validated above as well, and Python 3.11
            # retains the same manual checks without the unavailable keyword.
            archive.extractall(destination, members=members, filter="data")
        else:
            archive.extractall(destination, members=members)


def install_parakeet() -> bool:
    root = _data_root() / "models"
    root.mkdir(parents=True, exist_ok=True)
    model_dir = _parakeet_model_dir()
    if _parakeet_ready(model_dir):
        print(f"Parakeet model already installed: {model_dir}")
        return True

    archive_path = root / f"{PARAKEET_MODEL_NAME}.tar.bz2"
    try:
        print("Downloading NVIDIA Parakeet TDT 0.6B v3 (int8) from the sherpa-onnx release...")
        _download(PARAKEET_URL, archive_path)
        _verify_parakeet_archive(archive_path)
        with tempfile.TemporaryDirectory(prefix="vice-parakeet-", dir=root) as temp:
            extraction = Path(temp)
            _safe_extract(archive_path, extraction)
            source = extraction / PARAKEET_MODEL_NAME
            if not _parakeet_ready(source):
                candidates = [p for p in extraction.rglob("tokens.txt") if _parakeet_ready(p.parent)]
                if len(candidates) != 1:
                    raise RuntimeError("The Parakeet archive did not contain one complete model directory.")
                source = candidates[0].parent
            staging = root / f".{PARAKEET_MODEL_NAME}.staging"
            if staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
            shutil.copytree(source, staging)
            if not _parakeet_ready(staging):
                raise RuntimeError("Parakeet model failed its staged integrity check.")
            (staging / "VICE_MODEL_NOTICE.txt").write_text(
                "NVIDIA NeMo Parakeet TDT 0.6B v3, converted to ONNX for sherpa-onnx. "
                "Model license: CC-BY-4.0. Source: https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3 "
                "Runtime/model conversion: https://github.com/k2-fsa/sherpa-onnx\n",
                encoding="utf-8",
            )
            if model_dir.exists():
                shutil.rmtree(model_dir)
            staging.replace(model_dir)
        print(f"Parakeet model installed: {model_dir}")
        return True
    except Exception as exc:
        print(f"Parakeet setup failed: {exc}", file=sys.stderr)
        return False
    finally:
        archive_path.unlink(missing_ok=True)


def install_qwen() -> bool:
    environment_dir = _data_root() / "asr-environments" / "qwen3-asr-py312"
    python = _qwen_python()
    environment_dir.parent.mkdir(parents=True, exist_ok=True)
    if not python.is_file():
        print(f"Creating isolated Qwen Python 3.12 environment: {environment_dir}")
        if sys.version_info[:2] == (3, 12):
            venv.EnvBuilder(with_pip=True, clear=False).create(environment_dir)
        else:
            launcher = shutil.which("py")
            if not launcher:
                raise RuntimeError("Python launcher 'py' is required to create the isolated Python 3.12 environment.")
            _run([launcher, "-3.12", "-m", "venv", str(environment_dir)], timeout=600)
        if not python.is_file():
            raise RuntimeError("Python 3.12 is not installed or the isolated Qwen environment was not created.")

    _run([
        str(python), "-c",
        "import sys; assert sys.version_info[:2] == (3, 12), "
        "'Qwen ASR environment must use Python 3.12'",
    ], timeout=180)

    requirements = Path(__file__).resolve().parent / "qwen-asr-requirements.txt"
    torch_requirements = Path(__file__).resolve().parent / "qwen-asr-torch-requirements.txt"
    _run([str(python), "-m", "pip", "install", "--upgrade", "pip"], timeout=600)

    # PyTorch 2.13.0 no longer publishes CUDA 12.8 wheels. Use the official
    # CUDA 13.0 channel and verify native imports; fall back to the official CPU
    # wheel if the GPU wheel cannot install or load on this Windows machine.
    try:
        _run([
            str(python), "-m", "pip", "install",
            "--retries", "5", "--timeout", "30",
            "--index-url", "https://download.pytorch.org/whl/cu130",
            "-r", str(torch_requirements),
        ])
        _run([str(python), "-c", "import torch; print(torch.__version__)"], timeout=180)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
        print("CUDA 13.0 PyTorch install/import failed; force-reinstalling the official CPU wheel.")
        _run([
            str(python), "-m", "pip", "install", "--force-reinstall", "--retries", "5", "--timeout", "30",
            "--index-url", "https://download.pytorch.org/whl/cpu",
            "-r", str(torch_requirements),
        ])
        _run([str(python), "-c", "import torch; print(torch.__version__)"], timeout=180)

    _run([str(python), "-m", "pip", "install", "--retries", "5", "--timeout", "30", "-r", str(requirements)], timeout=1800)
    _run([
        str(python), "-c",
        "import torch, transformers, soundfile, librosa; "
        "from transformers import AutoModelForMultimodalLM, AutoProcessor; "
        "print('Qwen runtime ready:', transformers.__version__, torch.__version__, torch.cuda.is_available())",
    ], timeout=300)
    _run([str(python), "-m", "pip", "check"], timeout=600)

    model_dir = _qwen_model_dir()
    model_dir.parent.mkdir(parents=True, exist_ok=True)
    if not _qwen_ready(model_dir):
        print(f"Downloading {QWEN_MODEL_ID} at pinned revision {QWEN_MODEL_REVISION}...")
        download_code = (
            "from huggingface_hub import snapshot_download; "
            f"snapshot_download(repo_id={QWEN_MODEL_ID!r}, "
            f"revision={QWEN_MODEL_REVISION!r}, local_dir={str(model_dir)!r})"
        )
        _run([str(python), "-c", download_code], timeout=3600)
    if not _qwen_ready(model_dir):
        raise RuntimeError("Qwen3-ASR model download did not produce config.json and safetensors.")
    (model_dir / "VICE_MODEL_NOTICE.txt").write_text(
        f"{QWEN_MODEL_ID} at Hugging Face revision {QWEN_MODEL_REVISION}. "
        "Model license: Apache-2.0. Source: https://huggingface.co/" + QWEN_MODEL_ID + "\n",
        encoding="utf-8",
    )
    print(f"Qwen3-ASR model installed: {model_dir}")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Install VICE's offline ASR models.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--all", action="store_true", help="Install both ASR models (the default).")
    group.add_argument("--qwen-only", action="store_true")
    group.add_argument("--parakeet-only", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()

    if args.check:
        print(f"Qwen environment: {'READY' if _qwen_python().is_file() else 'MISSING'}")
        print(f"Qwen model: {'READY' if _qwen_ready(_qwen_model_dir()) else 'MISSING'}")
        print(f"Parakeet model: {'READY' if _parakeet_ready(_parakeet_model_dir()) else 'MISSING'}")
        return 0

    results = []
    if not args.parakeet_only:
        try:
            results.append(("Qwen3-ASR", install_qwen()))
        except Exception as exc:
            print(f"Qwen setup failed: {exc}", file=sys.stderr)
            results.append(("Qwen3-ASR", False))
    if not args.qwen_only:
        results.append(("Parakeet TDT v3", install_parakeet()))

    for name, ready in results:
        print(f"{name}: {'READY' if ready else 'NOT INSTALLED'}")
    return 0 if all(ready for _name, ready in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
