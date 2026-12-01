import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"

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
    """Atomically update selected local preferences without dropping other settings."""
    if not isinstance(updates, dict) or not updates:
        raise ValueError("Configuration updates must be a non-empty object.")
    try:
        with CONFIG_PATH.open("r", encoding="utf-8") as stream:
            current = json.load(stream)
    except FileNotFoundError:
        current = {}
    if not isinstance(current, dict):
        raise ValueError("The local configuration file must contain a JSON object.")
    current.update(updates)
    temporary = CONFIG_PATH.with_name(CONFIG_PATH.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(current, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, CONFIG_PATH)
    return current
