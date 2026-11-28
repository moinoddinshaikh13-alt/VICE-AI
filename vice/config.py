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
