"""Local VICE diagnostics. Checks configuration and optional capabilities without changing data."""
import importlib.util
import json
import platform
import sqlite3
import sys
import urllib.error
import urllib.request
from pathlib import Path
from .config import ROOT, CONFIG_PATH, database_path
from . import database
from .voice import inspect_voice_setup


def _check(label, ok, detail):
    return {"check": label, "status": "OK" if ok else "NEEDS ATTENTION", "detail": str(detail)[:500]}


def run_diagnostics(timeout=2.5):
    results = []
    results.append(_check("Operating system", sys.platform == "win32",
                          f"{platform.system()} {platform.release()} ({platform.machine()}); Windows controls require Windows."))
    results.append(_check("Python", (3, 11) <= sys.version_info[:2] < (3, 15), f"{sys.version.split()[0]} (VICE supports Python 3.11-3.14)."))
    try:
        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        required = ("ollama_base_url", "model", "system_prompt", "search_roots")
        missing = [key for key in required if key not in config]
        results.append(_check("Configuration", not missing, "Required settings present." if not missing else "Missing: " + ", ".join(missing)))
        url = str(config.get("ollama_base_url", ""))
        if not url.startswith(("http://127.0.0.1:", "http://localhost:", "http://[::1]:")):
            results.append(_check("Ollama endpoint", False, "Configured endpoint is not loopback. Diagnostics will not contact a non-local host."))
        else:
            try:
                request = urllib.request.Request(url.rstrip("/") + "/api/tags", headers={"Accept": "application/json"})
                with urllib.request.urlopen(request, timeout=max(0.5, min(float(timeout), 5))) as response:
                    payload = json.loads(response.read(1_000_000).decode("utf-8"))
                models = [item.get("name", "") for item in payload.get("models", []) if isinstance(item, dict)]
                selected = config.get("model", "")
                results.append(_check("Ollama service", True, f"Connected locally. {len(models)} model(s) available."))
                results.append(_check("Selected model", selected in models, f"{selected} " + ("is available." if selected in models else "was not found in the local model list.")))
            except Exception as exc:
                results.append(_check("Ollama service", False, f"Local connection failed: {type(exc).__name__}: {exc}"))
    except Exception as exc:
        results.append(_check("Configuration", False, f"{type(exc).__name__}: {exc}"))

    db_path = database_path()
    try:
        if db_path.exists():
            db = database.connect_database(db_path)
            try:
                integrity = db.execute("PRAGMA quick_check").fetchone()[0]
                count = db.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
            finally:
                db.close()
            results.append(_check("Local database", integrity == "ok", f"{db_path}; {count} tables; integrity={integrity}."))
        else:
            results.append(_check("Local database", False, "Database has not been created yet. Start VICE once to initialize it."))
    except Exception as exc:
        results.append(_check("Local database", False, f"{type(exc).__name__}: {exc}"))

    optional = {
        "Desktop keyboard automation (pyautogui)": "pyautogui",
        "Window title detection (pygetwindow)": "pygetwindow",
        "PDF reading (pypdf)": "pypdf",
        "Word documents (python-docx)": "docx",
        "Excel workbooks (openpyxl)": "openpyxl",
        "Browser automation (playwright)": "playwright",
        "Windows audio volume (pycaw)": "pycaw",
        "Display brightness (screen_brightness_control)": "screen_brightness_control",
        "Image OCR (pytesseract)": "pytesseract",
        "Image processing (Pillow)": "PIL",
        "Windows toast notifications (winotify)": "winotify",
        "SQLCipher database encryption": "sqlcipher3",
    }
    core_dependencies = {"System monitoring (psutil)": "psutil"}
    for label, module in core_dependencies.items():
        present = importlib.util.find_spec(module) is not None
        results.append(_check(label, present, "Core dependency installed." if present else "Required core dependency is missing; repair the VICE installation."))
    for label, module in optional.items():
        present = importlib.util.find_spec(module) is not None
        results.append(_check(label, present, "Installed." if present else "Optional capability is unavailable until its extra is installed."))
    model_dir = ROOT / str(config.get("vosk_model_path", "models/vosk-model-small-en-us-0.15")) if "config" in locals() else ROOT / "models/vosk-model-small-en-us-0.15"
    try:
        voice_status = inspect_voice_setup(str(model_dir))
        for item in voice_status["checks"]:
            results.append(_check("Voice · " + item["check"], item["ready"], item["detail"]))
        results.append(_check("Voice input and wake-word readiness", voice_status["listen"] and voice_status["wake_word"],
                              "Ready." if voice_status["listen"] and voice_status["wake_word"] else
                              "Not ready. Run /voice for the exact missing components."))
        results.append(_check("Voice output readiness", voice_status["speak"],
                              "Ready." if voice_status["speak"] else
                              "Install the optional offline speech output package with setup_voice_model.bat."))
    except Exception as exc:
        results.append(_check("Voice readiness", False, f"{type(exc).__name__}: {exc}"))
    return results


def format_diagnostics(results):
    lines = ["VICE LOCAL DIAGNOSTICS", "=" * 24]
    for item in results:
        lines.append(f"[{item['status']}] {item['check']}: {item['detail']}")
    good = sum(item["status"] == "OK" for item in results)
    lines.extend(["", f"Summary: {good}/{len(results)} checks OK.", "Diagnostics are local; no report was uploaded."])
    return "\n".join(lines)
