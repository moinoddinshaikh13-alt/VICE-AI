"""Voice catalogue and safe local voice discovery for VICE.

Piper voice models are optional local files. This module never downloads a model
unless install_voice() is explicitly called by the user.
"""
from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

PIPER_VOICES = {
    "en_US-amy-medium": {
        "name": "Amy", "language": "English", "accent": "American",
        "gender": "Female", "style": "Natural",
    },
    "en_US-ryan-medium": {
        "name": "Ryan", "language": "English", "accent": "American",
        "gender": "Male", "style": "Natural",
    },
    "en_GB-alba-medium": {
        "name": "Alba", "language": "English", "accent": "British",
        "gender": "Female", "style": "Natural",
    },
    "en_GB-alan-medium": {
        "name": "Alan", "language": "English", "accent": "British",
        "gender": "Male", "style": "Natural",
    },
    "hi_IN-pratham-medium": {
        "name": "Pratham", "language": "Hindi", "accent": "Indian",
        "gender": "Male", "style": "Natural",
    },
    "hi_IN-priyamvada-medium": {
        "name": "Priyamvada", "language": "Hindi", "accent": "Indian",
        "gender": "Female", "style": "Natural",
    },
    "hi_IN-rohan-medium": {
        "name": "Rohan", "language": "Hindi", "accent": "Indian",
        "gender": "Male", "style": "Natural",
    },
    "ml_IN-arjun-medium": {
        "name": "Arjun", "language": "Malayalam", "accent": "Indian",
        "gender": "Male", "style": "Natural",
    },
    "ml_IN-meera-medium": {
        "name": "Meera", "language": "Malayalam", "accent": "Indian",
        "gender": "Female", "style": "Natural",
    },
    "mr_IN-google-medium": {
        "name": "Google", "language": "Marathi", "accent": "Indian",
        "gender": "Unspecified", "style": "Natural",
    },
    "te_IN-maya-medium": {
        "name": "Maya", "language": "Telugu", "accent": "Indian",
        "gender": "Female", "style": "Natural",
    },
    "te_IN-padmavathi-medium": {
        "name": "Padmavathi", "language": "Telugu", "accent": "Indian",
        "gender": "Female", "style": "Natural",
    },
    "te_IN-venkatesh-medium": {
        "name": "Venkatesh", "language": "Telugu", "accent": "Indian",
        "gender": "Male", "style": "Natural",
    },
}

SAMPLE_TEXT = "Hello, I'm VICE. How can I help you today?"
VOICE_SAMPLE_TEXTS = {
    "English": SAMPLE_TEXT,
    "Hindi": "नमस्ते, मैं VICE हूँ। आज मैं आपकी कैसे मदद कर सकता हूँ?",
    "Malayalam": "നമസ്കാരം, ഞാൻ VICE ആണ്. ഇന്ന് നിങ്ങളെ എങ്ങനെ സഹായിക്കാം?",
    "Marathi": "नमस्कार, मी VICE आहे. आज मी तुम्हाला कशी मदत करू शकतो?",
    "Telugu": "నమస్కారం, నేను VICE. ఈ రోజు మీకు ఎలా సహాయం చేయగలను?",
}


# These are delivery presets, not claims of emotional voice cloning.
VOICE_STYLES = {
    "natural": {"rate_multiplier": 1.00, "noise_scale": 0.667, "noise_w_scale": 0.80},
    "friendly": {"rate_multiplier": 1.04, "noise_scale": 0.72, "noise_w_scale": 0.85},
    "professional": {"rate_multiplier": 0.98, "noise_scale": 0.60, "noise_w_scale": 0.72},
    "calm": {"rate_multiplier": 0.90, "noise_scale": 0.55, "noise_w_scale": 0.65},
}



def default_voice_directory() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / "ViceAI" / "voices"
    return Path(__file__).resolve().parent.parent / "models" / "piper"


class VoiceManager:
    """Discover installed local voices and manage explicit Piper voice installs."""

    def __init__(self, voices_dir: str | Path | None = None):
        self.voices_dir = Path(voices_dir).expanduser() if voices_dir else default_voice_directory()

    def piper_paths(self, voice_id: str) -> tuple[Path, Path]:
        if voice_id not in PIPER_VOICES:
            raise ValueError("Unknown VICE Piper voice.")
        return (
            self.voices_dir / f"{voice_id}.onnx",
            self.voices_dir / f"{voice_id}.onnx.json",
        )

    def piper_runtime_available(self) -> bool:
        try:
            return importlib.util.find_spec("piper") is not None
        except (ImportError, ValueError):
            return False

    def is_piper_voice_installed(self, voice_id: str) -> bool:
        try:
            model, config = self.piper_paths(voice_id)
            return model.is_file() and config.is_file()
        except ValueError:
            return False

    def catalogue(self) -> list[dict]:
        profiles = []
        for voice_id, metadata in PIPER_VOICES.items():
            profiles.append({
                "id": f"piper:{voice_id}",
                "engine": "piper",
                "model_id": voice_id,
                "display_name": (
                    f"{metadata['name']} · {metadata['accent']} {metadata['language']} · "
                    f"{metadata['gender']}"
                ),
                "installed": self.is_piper_voice_installed(voice_id),
                "runtime_available": self.piper_runtime_available(),
                **metadata,
            })
        profiles.extend(self._windows_voices())
        return profiles

    def available_voices(self) -> list[dict]:
        return [item for item in self.catalogue() if item["installed"] and (item["engine"] != "piper" or item["runtime_available"])]

    def _windows_voices(self) -> list[dict]:
        try:
            import pyttsx3
            engine = pyttsx3.init()
            voices = engine.getProperty("voices") or []
            result = []
            for voice in voices:
                voice_id = str(getattr(voice, "id", "") or "").strip()
                if not voice_id:
                    continue
                name = str(getattr(voice, "name", "") or voice_id)
                languages = getattr(voice, "languages", []) or []
                language = ", ".join(
                    value.decode("utf-8", "ignore") if isinstance(value, bytes) else str(value)
                    for value in languages
                ) or "System language"
                result.append({
                    "id": f"windows:{voice_id}",
                    "engine": "windows",
                    "model_id": voice_id,
                    "display_name": f"{name} · Windows",
                    "name": name,
                    "language": language,
                    "accent": "System voice",
                    "gender": "Unspecified",
                    "style": "System default",
                    "installed": True,
                })
            try:
                engine.stop()
            except Exception:
                pass
            return result
        except Exception:
            return []

    def install_voice(self, voice_id: str, runner=subprocess.run) -> Path:
        """Download one allowlisted Piper model after an explicit user request."""
        model_path, config_path = self.piper_paths(voice_id)
        if model_path.is_file() and config_path.is_file():
            return model_path
        if not self.piper_runtime_available():
            raise RuntimeError("Piper is not installed. Run setup_voice_model.bat and opt in to Piper, or install piper-requirements.txt in VICE's virtual environment.")
        self.voices_dir.mkdir(parents=True, exist_ok=True)
        command = [
            sys.executable, "-m", "piper.download_voices", voice_id,
            "--download-dir", str(self.voices_dir),
        ]
        try:
            result = runner(
                command, capture_output=True, text=True, timeout=900, check=False
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError("Piper voice download failed. Check the optional voice setup and network connection.") from exc
        if getattr(result, "returncode", 1) != 0 or not model_path.is_file() or not config_path.is_file():
            raise RuntimeError("Piper did not install the complete voice model and configuration.")
        return model_path


    def find_profile(self, query: str, profiles=None) -> dict | None:
        """Find a profile by exact name, gender, language or supported accent."""
        value = str(query or "").strip().lower()
        profiles = list(profiles) if profiles is not None else self.catalogue()
        aliases = {
            "female": "en_US-amy-medium",
            "female voice": "en_US-amy-medium",
            "male": "en_US-ryan-medium",
            "male voice": "en_US-ryan-medium",
            "american": "en_US-amy-medium",
            "american accent": "en_US-amy-medium",
            "british": "en_GB-alba-medium",
            "british accent": "en_GB-alba-medium",
            "hindi": "hi_IN-priyamvada-medium",
            "malayalam": "ml_IN-meera-medium",
            "marathi": "mr_IN-google-medium",
            "telugu": "te_IN-maya-medium",
        }
        preferred = aliases.get(value)
        if preferred:
            target = f"piper:{preferred}"
            return next((item for item in profiles if item["id"] == target), None)
        exact = next(
            (item for item in profiles if value in {
                str(item.get("id", "")).lower(),
                str(item.get("model_id", "")).lower(),
                str(item.get("name", "")).lower(),
                str(item.get("display_name", "")).lower(),
            }),
            None,
        )
        if exact:
            return exact
        if "indian" in value and "english" in value:
            return next(
                (item for item in profiles
                 if item["engine"] == "windows"
                 and ("india" in item["display_name"].lower()
                      or "indian" in item["display_name"].lower()
                      or "en-in" in item.get("language", "").lower()
                      or "heera" in item["display_name"].lower())),
                None,
            )
        if "indian" in value and "accent" in value:
            # Prefer a genuine installed Indian-English Windows voice when one is present.
            system_voice = next(
                (item for item in profiles
                 if item["engine"] == "windows"
                 and ("india" in item["display_name"].lower()
                      or "indian" in item["display_name"].lower()
                      or "en-in" in item.get("language", "").lower())),
                None,
            )
            # Piper's India entries in this catalogue speak Hindi, not Indian-accented English.
            return system_voice
        return next(
            (item for item in profiles
             if value in str(item.get("accent", "")).lower()
             or value in str(item.get("gender", "")).lower()
             or value in str(item.get("language", "")).lower()),
            None,
        )

    def resolve_selection(self, profile_id: str) -> dict:
        if not isinstance(profile_id, str):
            raise ValueError("Select a voice from the available VICE voice list.")
        if profile_id.startswith("piper:"):
            model_id = profile_id.split(":", 1)[1]
            if model_id not in PIPER_VOICES:
                raise ValueError("Unknown VICE Piper voice.")
            if not self.piper_runtime_available():
                raise RuntimeError("Piper is not installed. Run setup_voice_model.bat and opt in to Piper.")
            if not self.is_piper_voice_installed(model_id):
                raise ValueError("This Piper voice is not installed yet. Install it before selecting it.")
            return {
                "voice_engine": "auto",
                "piper_voice_id": model_id,
                "voice_id": "",
            }
        if profile_id.startswith("windows:"):
            voice_id = profile_id.split(":", 1)[1]
            if not voice_id or len(voice_id) > 1024 or any(char in voice_id for char in "\r\n"):
                raise ValueError("The Windows voice identifier is invalid.")
            return {
                "voice_engine": "windows",
                "piper_voice_id": "",
                "voice_id": voice_id,
            }
        raise ValueError("Select a voice from the available VICE voice list.")


def parse_voice_command(message: str):
    """Parse only complete, explicit voice-control phrases; ordinary chat is untouched."""
    original = str(message or "").strip()
    if re.fullmatch(
        r"(?:hey\s+)?vice[\s,:-]+(?:(?:please\s+)?(?:open|show)\s+)?(?:your\s+)?settings",
        original, re.I
    ) or re.fullmatch(
        r"(?:please\s+)?(?:open|show)\s+(?:your\s+)?vice\s+settings",
        original, re.I
    ):
        return {"action": "open_settings"}
    text = original
    text = re.sub(r"^(?:hey\s+)?vice[\s,:-]*", "", text, flags=re.I).strip()
    lower = text.lower()
    if re.fullmatch(r"(?:please\s+)?(?:restore|reset|use) (?:the )?(?:default|original) voice", lower):
        return {"action": "default"}
    mode = re.fullmatch(r"(?:please\s+)?(?:use|switch to|enable) (quick|auto|think) mode", lower)
    if mode:
        return {"action": "response_mode", "mode": mode.group(1)}
    speed = re.fullmatch(r"(?:please\s+)?set (?:the )?(?:speaking )?speed to (\d{2,3})", lower)
    if speed:
        return {"action": "rate", "rate": int(speed.group(1))}
    if re.fullmatch(r"(?:please\s+)?(speak|talk) (?:a little )?slower", lower):
        return {"action": "rate_delta", "delta": -20}
    if re.fullmatch(r"(?:please\s+)?(speak|talk) (?:a little )?faster", lower):
        return {"action": "rate_delta", "delta": 20}
    style = re.fullmatch(r"(?:please\s+)?(?:speak|talk|use|switch to) (?:in )?(?:a )?(natural|friendly|professional|calm)(?: style| tone)?", lower)
    if style:
        return {"action": "style", "style": style.group(1)}
    language = re.fullmatch(r"(?:please\s+)?(?:use|speak in|switch to) (?:a )?(hindi|malayalam|marathi|telugu)(?: voice| language)?", lower)
    if language:
        return {"action": "language", "language": language.group(1)}
    gender = re.fullmatch(r"(?:please\s+)?(?:use|switch to|change to) (?:a )?(male|female) voice", lower)
    if gender:
        return {"action": "select", "query": gender.group(1)}
    accent = re.fullmatch(
        r"(?:please\s+)?(?:use|speak in|switch to|change to) (?:an? )?(indian|british|american) (?:english )?accent",
        lower,
    )
    if accent:
        return {"action": "select", "query": accent.group(1) + " accent"}
    voice = re.fullmatch(r"(?:please\s+)?(?:change|switch|set|use) (?:your )?voice (?:to|as) (.+)", text, re.I)
    if voice:
        return {"action": "select", "query": voice.group(1).strip(" .!?")}
    return None
