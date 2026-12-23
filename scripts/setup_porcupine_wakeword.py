"""Generate a custom Windows 'Hey VICE' Porcupine model.

Only the phrase text is sent to Picovoice's model-training API. Microphone
recordings are not collected by this script. The resulting .ppn is used for
on-device inference and is stored under the current user's LocalAppData.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def main() -> int:
    access_key = os.environ.get("VICE_PORCUPINE_ACCESS_KEY", "").strip()
    if not access_key:
        print(
            "Set VICE_PORCUPINE_ACCESS_KEY in the environment before running setup.",
            file=sys.stderr,
        )
        return 2

    try:
        import pvporcupine
    except ImportError:
        print(
            "Porcupine is not installed. Install voice-optional-requirements.txt "
            "in VICE's Python environment first.",
            file=sys.stderr,
        )
        return 2

    root = Path(os.environ.get("LOCALAPPDATA") or Path.home())
    model_dir = root / "ViceAI" / "models" / "porcupine"
    model_dir.mkdir(parents=True, exist_ok=True)
    destination = model_dir / "hey-vice_windows.ppn"
    temporary = model_dir / "hey-vice_windows.tmp.ppn"

    try:
        print("Requesting a custom Windows wake-word model for 'Hey VICE'...")
        print("The request sends the phrase text only; no microphone audio is used.")
        pvporcupine.train_wake_word_from_phrase(
            access_key=access_key,
            output_path=str(temporary),
            language="en",
            phrase="Hey VICE",
            platform="windows",
        )
        if not temporary.is_file() or temporary.stat().st_size <= 0:
            raise RuntimeError("Picovoice did not return a non-empty .ppn model.")
        temporary.replace(destination)
        print(f"Custom Hey VICE model installed: {destination}")
        print("Set VICE_WAKEWORD_ENGINE=auto to select Porcupine when VICE starts.")
        return 0
    except Exception as exc:
        temporary.unlink(missing_ok=True)
        print(
            f"Porcupine model generation failed: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
