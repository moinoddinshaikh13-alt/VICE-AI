"""Verify or optionally pull VICE's configured local Ollama model."""
from __future__ import annotations

import re
import shutil
import subprocess
from typing import Callable

from vice.config import load_config

_MODEL_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}\Z")


def validate_model_name(value: object) -> str:
    if not isinstance(value, str) or not _MODEL_RE.fullmatch(value):
        raise ValueError("Configured Ollama model name contains unsupported characters.")
    return value


def prepare_model(
    model: str,
    *,
    ollama_executable: str | None = None,
    runner: Callable = subprocess.run,
    ask: Callable[[str], str] = input,
) -> str:
    """Return installed/skipped status; never invoke a shell or download silently."""
    model = validate_model_name(model)
    executable = ollama_executable or shutil.which("ollama")
    if not executable:
        return "ollama_not_installed"

    try:
        listing = runner([executable, "list"], capture_output=True, text=True, timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return "ollama_unavailable"
    if listing.returncode != 0:
        return "ollama_unavailable"

    try:
        existing = runner([executable, "show", model], capture_output=True, text=True, timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return "ollama_unavailable"
    if existing.returncode == 0:
        return "already_installed"

    answer = ask(f"Model '{model}' is not installed. Download it now? This may use several GB of internet/data. [y/N] ")
    if str(answer).strip().lower() not in {"y", "yes"}:
        return "download_skipped"

    try:
        pulled = runner([executable, "pull", model], check=False, timeout=7200)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("Ollama model download did not complete. Check Ollama and your network, then retry.") from exc
    if pulled.returncode != 0:
        raise RuntimeError("Ollama could not download the configured model. Check Ollama output and retry.")
    return "downloaded"


def main() -> int:
    try:
        config = load_config()
        model = validate_model_name(config.get("model"))
        fallback = validate_model_name(config.get("fallback_model"))
        print(f"VICE default local model: {model}")
        primary_status = prepare_model(model)
        print(f"VICE fallback local model: {fallback}")
        fallback_status = (
            "already_installed" if fallback == model else prepare_model(fallback)
        )
    except Exception as exc:
        print(f"Model setup failed: {exc}")
        return 1

    messages = {
        "ollama_not_installed": "Ollama was not found. Install Ollama, then run setup_model.bat.",
        "ollama_unavailable": "Ollama is installed but not responding. Start Ollama, then run setup_model.bat.",
        "already_installed": "Model is already installed.",
        "download_skipped": "Model download skipped; VICE will use this model only if it is installed later.",
        "downloaded": "Model downloaded successfully.",
    }
    print(f"Default: {messages[primary_status]}")
    print(f"Fallback: {messages[fallback_status]}")
    if primary_status in {"ollama_not_installed", "ollama_unavailable"}:
        return 1
    if fallback_status in {"ollama_not_installed", "ollama_unavailable"}:
        return 1
    if primary_status == "download_skipped" and fallback_status == "download_skipped":
        print("Neither configured local model is installed; VICE cannot answer until one is installed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
