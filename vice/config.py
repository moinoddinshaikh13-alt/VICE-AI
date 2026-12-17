import json
import os
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"
_CONFIG_UPDATE_LOCK = threading.RLock()

def load_config():
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        cfg = json.load(f)
    cfg["search_roots"] = [
        str(Path(os.path.expandvars(p)).expanduser())
        for p in cfg.get("search_roots", [])
    ]
    return cfg

def database_path():
    base = os.environ.get("LOCALAPPDATA")
    data_dir = Path(base) / "ViceAI" if base else ROOT / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "vice.db"


def database_encryption_enabled():
    """Read the explicit live-database encryption flag; defaults safely to False."""
    try:
        with CONFIG_PATH.open("r", encoding="utf-8") as stream:
            config = json.load(stream)
    except FileNotFoundError:
        return False
    value = config.get("database_encryption_enabled", False)
    if not isinstance(value, bool):
        raise ValueError("database_encryption_enabled must be true or false in config.json.")
    return value


def save_config_updates(updates: dict):
    """Serialize read/modify/write updates and atomically replace the config file."""
    if not isinstance(updates, dict) or not updates:
        raise ValueError("Configuration updates must be a non-empty object.")
    with _CONFIG_UPDATE_LOCK:
        try:
            with CONFIG_PATH.open("r", encoding="utf-8") as stream:
                current = json.load(stream)
        except FileNotFoundError:
            current = {}
        if not isinstance(current, dict):
            raise ValueError("The local configuration file must contain a JSON object.")
        current.update(updates)
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary_name = tempfile.mkstemp(
            prefix=f".{CONFIG_PATH.name}.", suffix=".tmp", dir=str(CONFIG_PATH.parent)
        )
        temporary = Path(temporary_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                json.dump(current, stream, indent=2, ensure_ascii=False)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, CONFIG_PATH)
        finally:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
        return current
