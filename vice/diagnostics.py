"""Local VICE diagnostics. Checks setup locally and never uploads the report."""
import importlib.util
import json
import os
import platform
import shutil
import sys
import urllib.request
from urllib.parse import urlsplit
from pathlib import Path

from .config import ROOT, CONFIG_PATH
from . import database
from .voice import inspect_voice_setup
from .runtime_logging import _redact_message


# Each optional feature points to its existing, purpose-specific installer.
OPTIONAL_CAPABILITIES = {
    "Desktop keyboard automation (pyautogui)": {
        "module": "pyautogui", "installer": "install_desktop.bat",
    },
    "Window title detection (pygetwindow)": {
        "module": "pygetwindow", "installer": "install_desktop.bat",
    },
    "Excel workbooks (openpyxl)": {
        "module": "openpyxl", "installer": "install_document_extras.bat",
    },
    "Browser automation (playwright)": {
        "module": "playwright", "installer": "install_browser.bat",
    },
    "Windows audio volume (pycaw)": {
        "module": "pycaw", "installer": "install_system_extras_pinned.bat",
    },
    "Display brightness (screen_brightness_control)": {
        "module": "screen_brightness_control", "installer": "install_system_extras_pinned.bat",
    },
    "Image OCR (pytesseract)": {
        "module": "pytesseract", "installer": "install_system_extras_pinned.bat",
    },
    "Image processing (Pillow)": {
        "module": "PIL", "installer": "install_system_extras_pinned.bat",
    },
    "Windows toast notifications (winotify)": {
        "module": "winotify", "installer": "install_notifications.bat",
    },
    "SQLCipher database encryption": {
        "module": "sqlcipher3", "installer": "install_security_extras.bat",
    },
}


def _check(label, ok, detail, optional=False):
    status = "OK" if ok else ("OPTIONAL" if optional else "NEEDS ATTENTION")
    return {"check": label, "status": status, "detail": _redact_message(str(detail))[:500]}


def _capability_is_optional(label, config):
    """SQLCipher becomes required only when live database encryption is enabled."""
    return not (
        label == "SQLCipher database encryption"
        and isinstance(config, dict)
        and config.get("database_encryption_enabled") is True
    )


def _is_loopback_ollama_url(value):
    """Accept only plain-HTTP URLs whose parsed host is an exact loopback name."""
    try:
        parsed = urlsplit(str(value))
        # Accessing .port also validates malformed port values.
        _ = parsed.port
        return (
            parsed.scheme == "http"
            and parsed.hostname in {"127.0.0.1", "localhost", "::1"}
            and parsed.username is None
            and parsed.password is None
            and not parsed.query
            and not parsed.fragment
        )
    except (TypeError, ValueError):
        return False


def _module_available(module):
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


def _voice_report_detail(item):
    """Keep useful readiness guidance without exposing device names or model paths."""
    name = str(item.get("check", ""))
    ready = bool(item.get("ready"))
    if name == "Microphone device":
        return "A usable input device is available." if ready else "No usable input device was detected. Check Windows Voice & Devices."
    if name == "Audio output device":
        return "A usable output device is available." if ready else "No usable output device was detected. Check Windows sound settings."
    if name == "Silero VAD":
        return "Local VAD model and runtime are ready." if ready else "Optional VAD is unavailable; adaptive RMS capture remains available."
    if name == "Wake-word detector":
        return "Local wake-word detector is ready." if ready else "Wake-word detection is not ready. Check the local detector runtime and model setup."
    if name == "ASR model diagnostics":
        return "ASR model status is available." if ready else "Could not inspect local ASR model status."
    detail = str(item.get("detail", ""))
    return _redact_message(detail)


def run_diagnostics(timeout=2.5):
    results = []
    config = {}
    results.append(_check(
        "Operating system", sys.platform == "win32",
        f"{platform.system()} {platform.release()} ({platform.machine()}); Windows controls require Windows."
    ))
    results.append(_check(
        "Python", (3, 11) <= sys.version_info[:2] < (3, 15),
        f"{sys.version.split()[0]} (VICE supports Python 3.11-3.14)."
    ))
    try:
        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        if not isinstance(config, dict):
            raise ValueError("Configuration root must be a JSON object.")
        required = ("ollama_base_url", "model", "system_prompt", "search_roots")
        missing = [key for key in required if key not in config]
        results.append(_check(
            "Configuration", not missing,
            "Required settings present." if not missing else "Missing: " + ", ".join(missing)
        ))
        url = str(config.get("ollama_base_url", ""))
        if not _is_loopback_ollama_url(url):
            results.append(_check(
                "Ollama endpoint", False,
                "Configured endpoint is not loopback. Diagnostics will not contact a non-local host."
            ))
        else:
            try:
                request = urllib.request.Request(
                    url.rstrip("/") + "/api/tags", headers={"Accept": "application/json"}
                )
                with urllib.request.urlopen(request, timeout=max(0.5, min(float(timeout), 5))) as response:
                    payload = json.loads(response.read(1_000_000).decode("utf-8"))
                models = [
                    item.get("name", "") for item in payload.get("models", [])
                    if isinstance(item, dict)
                ]
                selected = config.get("model", "")
                results.append(_check(
                    "Ollama service", True, f"Connected locally. {len(models)} model(s) available."
                ))
                results.append(_check(
                    "Selected model", selected in models,
                    f"{selected} " + (
                        "is available." if selected in models
                        else "was not found in the local model list."
                    )
                ))
            except Exception as exc:
                results.append(_check(
                    "Ollama service", False,
                    "Local connection failed. Check that the local Ollama service is running."
                ))
    except Exception as exc:
        config = {}
        results.append(_check(
            "Configuration", False, "Could not read configuration. Verify that config.json contains valid JSON settings."
        ))

    base = os.environ.get("LOCALAPPDATA")
    data_dir = Path(base) / "ViceAI" if base else ROOT / "data"
    db_path = data_dir / "vice.db"
    try:
        if db_path.exists():
            db = database.connect_database(db_path)
            try:
                integrity = db.execute("PRAGMA quick_check").fetchone()[0]
                count = db.execute(
                    "SELECT COUNT(*) FROM sqlite_master WHERE type='table'"
                ).fetchone()[0]
            finally:
                db.close()
            results.append(_check(
                "Local database", integrity == "ok",
                f"Local database found; {count} tables; integrity={integrity}."
            ))
        else:
            results.append(_check(
                "Local database", False,
                "Database has not been created yet. Start VICE once to initialize it."
            ))
    except Exception as exc:
        results.append(_check(
            "Local database", False, "Could not inspect the local database. Check database availability and permissions."
        ))

    core_dependencies = {
        "System monitoring (psutil)": "psutil",
        "PDF reading (pypdf)": "pypdf",
        "Word documents (python-docx)": "docx",
    }
    for label, module in core_dependencies.items():
        present = _module_available(module)
        results.append(_check(
            label, present,
            "Core dependency installed." if present
            else "Required core dependency is missing; repair the VICE installation."
        ))

    for label, capability in OPTIONAL_CAPABILITIES.items():
        module = capability["module"]
        present = _module_available(module)
        detail = "Installed." if present else (
            "Optional capability is not installed; see the setup instructions below."
        )
        if label == "Image OCR (pytesseract)" and present:
            if shutil.which("tesseract"):
                detail = "Python package and Tesseract OCR executable are available."
            else:
                present = False
                detail = (
                    "Python package is installed, but the Tesseract OCR engine was not found "
                    "on PATH. Install Tesseract separately and restart VICE."
                )
        if label == "SQLCipher database encryption" and not present:
            detail += " Database encryption remains OFF; installing the driver will not enable it."
        optional = _capability_is_optional(label, config)
        if not present and not optional:
            detail = (
                "Database encryption is enabled in config.json, but the SQLCipher driver "
                "is missing. Restore the driver before opening VICE; do not disable encryption "
                "unless you have verified the database format and matching key."
            )
        results.append(_check(label, present, detail, optional=optional))

    model_dir = ROOT / str(
        config.get("vosk_model_path", "models/vosk-model-small-en-us-0.15")
    )
    try:
        voice_status = inspect_voice_setup(str(model_dir))
        for item in voice_status["checks"]:
            results.append(_check(
                "Voice · " + item["check"], item["ready"], _voice_report_detail(item),
                optional=not item.get("required", True),
            ))
        results.append(_check(
            "Voice input and wake-word readiness",
            voice_status["listen"] and voice_status["wake_word"],
            "Ready." if voice_status["listen"] and voice_status["wake_word"]
            else "Not ready. Run /voice for the exact missing components."
        ))
        results.append(_check(
            "Voice output readiness", voice_status["speak"],
            "Ready." if voice_status["speak"]
            else "Install the optional offline speech output package with setup_voice_model.bat."
        ))
    except Exception as exc:
        results.append(_check(
            "Voice readiness", False, "Could not inspect local voice readiness. Check Voice & Devices and local voice setup."
        ))
    return results


def format_diagnostics(results):
    lines = ["VICE LOCAL DIAGNOSTICS", "=" * 24]
    for item in results:
        lines.append(f"[{item['status']}] {item['check']}: {item['detail']}")

    good = sum(item["status"] == "OK" for item in results)
    optional_missing = {
        item["check"] for item in results if item["status"] == "OPTIONAL"
    }
    setup_needed = optional_missing | {
        item["check"] for item in results
        if item["check"] == "SQLCipher database encryption"
        and item["status"] == "NEEDS ATTENTION"
    }
    required_attention = sum(
        item["status"] == "NEEDS ATTENTION" for item in results
    )
    lines.append("")
    summary = f"Summary: {good}/{len(results)} checks OK."
    if optional_missing:
        summary += (
            f" {len(optional_missing)} optional capability/capabilities not ready."
        )
    if required_attention:
        summary += f" {required_attention} required check(s) need attention."
    else:
        summary += " No required checks need attention."
    lines.append(summary)

    if setup_needed:
        lines.extend(["", "CAPABILITY SETUP", "Install or repair only the capabilities you need:"])
        installers = {}
        for label in setup_needed:
            capability = OPTIONAL_CAPABILITIES.get(label, {})
            installer = capability.get("installer")
            if installer:
                installers.setdefault(installer, []).append(label)
        for installer, labels in installers.items():
            lines.append(f"- {installer}: " + ", ".join(sorted(labels)))
        if "Image OCR (pytesseract)" in optional_missing:
            lines.append(
                "- OCR also requires the separate Tesseract OCR engine installed on Windows "
                "and available on PATH."
            )
        if "SQLCipher database encryption" in setup_needed:
            if "SQLCipher database encryption" in optional_missing:
                lines.append(
                    "- Installing SQLCipher does not enable database encryption. Keep encryption "
                    "OFF unless you have a verified backup and explicitly complete the migration."
                )
            else:
                lines.append(
                    "- Encryption is already configured. Restore the SQLCipher driver and verify "
                    "the existing key; do not disable encryption or start a new migration."
                )
        if not installers:
            lines.append("- No installer is required for the missing optional items.")
    lines.extend(["", "Diagnostics are local; no report was uploaded."])
    return "\n".join(lines)
