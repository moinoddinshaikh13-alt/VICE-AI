import json
import os
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"
CONFIG_SCHEMA_VERSION = 6
PROMPT_SCHEMA_VERSION = 1
_CONFIG_UPDATE_LOCK = threading.RLock()

def _default_user_search_roots():
    """Return only the user's standard data folders, including redirected locations."""
    from .windows_paths import get_known_folder_path

    roots = []
    seen = set()
    for name in ("documents", "desktop", "downloads", "pictures"):
        try:
            path = get_known_folder_path(name)
            if not path.is_dir():
                continue
            resolved = path.resolve(strict=True)
        except (OSError, RuntimeError, ValueError):
            continue
        key = os.path.normcase(str(resolved))
        if key not in seen:
            seen.add(key)
            roots.append(str(resolved))
    return roots


def _resolve_standard_known_folder_alias(path):
    """Resolve a configured default user-folder path to its redirected location."""
    from .windows_paths import get_known_folder_path

    for name in ("documents", "desktop", "downloads", "pictures"):
        conventional = (Path.home() / name.title()).resolve(strict=False)
        if path.resolve(strict=False) != conventional:
            continue
        try:
            actual = get_known_folder_path(name)
            return actual if actual.is_dir() else path
        except (OSError, RuntimeError, ValueError):
            return path
    return path


def _write_config_atomic(current):
    """Atomically persist a complete config object without dropping unknown keys."""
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


def _migrate_config(current):
    """Apply additive, lossless config migrations; never replace user values."""
    if not isinstance(current, dict):
        raise ValueError("The local configuration file must contain a JSON object.")
    version = current.get("config_schema_version", 0)
    if isinstance(version, bool) or not isinstance(version, int) or version < 0:
        raise ValueError("config_schema_version must be a non-negative integer.")
    if version > CONFIG_SCHEMA_VERSION:
        raise ValueError(
            f"Config schema {version} is newer than this VICE build supports "
            f"({CONFIG_SCHEMA_VERSION}); refusing to downgrade or overwrite it."
        )
    changed = False
    # VICE now uses one supported local conversation model for every response
    # mode. Migrate only the former shipped default; preserve any model name the
    # user explicitly customized. This is safe to repeat and is gated by schema v2.
    if version < 2:
        previous_shipped_model = "qwen3:4b"
        selected_model = "qwen3:4b-instruct-2507-q4_K_M"
        for key in ("model", "fast_model", "reasoning_model"):
            if current.get(key) == previous_shipped_model:
                current[key] = selected_model
                changed = True

    # Qwen3.5 4B is now the user-approved default for every local response
    # mode. Keep the previously shipped Qwen3 Instruct model as an explicit
    # fallback, and migrate only exact former shipped defaults. Custom model
    # selections remain untouched.
    if version < 5:
        previous_shipped_model = "qwen3:4b-instruct-2507-q4_K_M"
        selected_model = "qwen3.5:4b"
        for key in ("model", "fast_model", "reasoning_model"):
            if current.get(key) == previous_shipped_model:
                current[key] = selected_model
                changed = True

    model_defaults = {
        "model": "qwen3.5:4b",
        "fast_model": "qwen3.5:4b",
        "reasoning_model": "qwen3.5:4b",
        "fallback_model": "qwen3:4b-instruct-2507-q4_K_M",
    }
    for key, default in model_defaults.items():
        if key not in current:
            current[key] = default
            changed = True
    for key in model_defaults:
        value = current[key]
        if not isinstance(value, str) or not value.strip() or len(value) > 160:
            raise ValueError(f"{key} must be a non-empty Ollama model name of at most 160 characters.")

    # Balanced Live Mode remains opt-in for existing installations. Add only
    # missing defaults so a user's explicit preferences are never overwritten.
    live_defaults = {
        "live_mode_enabled": False,
        "live_session_idle_seconds": 25,
        "live_turn_start_timeout_seconds": 8,
        "live_turn_max_seconds": 30,
        "live_barge_in_enabled": False,
        "live_intent_uncertain_policy": "ignore",
        "live_show_listening_indicator": True,
    }
    for key, default in live_defaults.items():
        if key not in current:
            current[key] = default
            changed = True

    # Validate the opt-in feature's safety-critical settings before any UI or
    # audio worker consumes them. Invalid values fail closed rather than being
    # silently coerced into a more permissive behavior.
    for key in ("live_mode_enabled", "live_barge_in_enabled", "live_show_listening_indicator"):
        if not isinstance(current[key], bool):
            raise ValueError(f"{key} must be true or false in config.json.")
    for key, minimum, maximum in (
        ("live_session_idle_seconds", 5, 300),
        ("live_turn_start_timeout_seconds", 2, 30),
        ("live_turn_max_seconds", 3, 60),
    ):
        value = current[key]
        if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
            raise ValueError(f"{key} must be an integer between {minimum} and {maximum}.")
    if current["live_barge_in_enabled"]:
        raise ValueError(
            "live_barge_in_enabled is not supported by this build; "
            "disable it until microphone echo cancellation and interruption acceptance are available."
        )
    if current["live_intent_uncertain_policy"] != "ignore":
        raise ValueError("live_intent_uncertain_policy currently supports only 'ignore'.")

    byok_defaults = {
        "byok_enabled": False,
        "byok_provider_id": "openai",
        "byok_model_id": "gpt-6-luna",
        "byok_daily_limit_microusd": 1_000_000,
        "byok_monthly_limit_microusd": 5_000_000,
        "byok_per_request_limit_microusd": 100_000,
    }
    for key, default in byok_defaults.items():
        if key not in current:
            current[key] = default
            changed = True
    if not isinstance(current["byok_enabled"], bool):
        raise ValueError("byok_enabled must be true or false in config.json.")
    if current["byok_provider_id"] != "openai":
        raise ValueError("This build enables BYOK only for the reviewed OpenAI provider.")
    if current["byok_model_id"] != "gpt-6-luna":
        raise ValueError("This build enables only the reviewed gpt-6-luna pricing entry.")
    for key in ("byok_daily_limit_microusd", "byok_monthly_limit_microusd", "byok_per_request_limit_microusd"):
        value = current[key]
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"{key} must be a positive integer micro-USD amount.")
    if current["byok_per_request_limit_microusd"] > current["byok_daily_limit_microusd"] or current["byok_daily_limit_microusd"] > current["byok_monthly_limit_microusd"]:
        raise ValueError("BYOK spending limits must satisfy per-request <= daily <= monthly.")

    gateway_defaults = {
        "ai_mode": "local",
        "private_mode_enabled": False,
        "freellmapi_enabled": False,
        "freellmapi_port": 31415,
    }
    for key, default in gateway_defaults.items():
        if key not in current:
            current[key] = default
            changed = True
    if not isinstance(current["ai_mode"], str) or current["ai_mode"] not in {"local", "freellmapi", "openai"}:
        raise ValueError("ai_mode must be 'local', 'freellmapi' or 'openai'.")
    for key in ("private_mode_enabled", "freellmapi_enabled"):
        if not isinstance(current[key], bool):
            raise ValueError(f"{key} must be true or false in config.json.")
    if current["private_mode_enabled"] and current["ai_mode"] != "local":
        current["ai_mode"] = "local"
        changed = True
    port = current["freellmapi_port" ]
    if isinstance(port, bool) or not isinstance(port, int) or not 1024 <= port <= 65535:
        raise ValueError("freellmapi_port must be an integer between 1024 and 65535.")


    # Explicit wake detector defaults; preserve custom selections and paths.
    wake_defaults = {
        "wake_word_engine": "sherpa",
        "wake_word_candidate_model_path": "",
        "wake_word_openwakeword_melspec_path": "",
        "wake_word_openwakeword_embedding_path": "",
        "wake_word_candidate_threshold": None,
        "wake_word_candidate_patience": 2,
    }
    for key, default in wake_defaults.items():
        if key not in current:
            current[key] = default
            changed = True
    if current["wake_word_engine"] not in {"sherpa", "openwakeword", "microwakeword"}:
        raise ValueError("wake_word_engine must be sherpa, openwakeword, or microwakeword.")
    for key in ("wake_word_candidate_model_path", "wake_word_openwakeword_melspec_path", "wake_word_openwakeword_embedding_path"):
        if not isinstance(current[key], str):
            raise ValueError(f"{key} must be a string path.")
    threshold = current["wake_word_candidate_threshold"]
    if threshold is not None and (isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not 0.0 < threshold < 1.0):
        raise ValueError("wake_word_candidate_threshold must be null or a number between 0 and 1.")
    patience = current["wake_word_candidate_patience"]
    if isinstance(patience, bool) or not isinstance(patience, int) or not 1 <= patience <= 30:
        raise ValueError("wake_word_candidate_patience must be an integer between 1 and 30.")

    prompt_version = current.get("system_prompt_schema_version", 0)
    if isinstance(prompt_version, bool) or not isinstance(prompt_version, int) or prompt_version < 0:
        raise ValueError("system_prompt_schema_version must be a non-negative integer.")
    if prompt_version > PROMPT_SCHEMA_VERSION:
        raise ValueError(
            f"System prompt schema {prompt_version} is newer than this VICE build supports "
            f"({PROMPT_SCHEMA_VERSION}); refusing to downgrade it."
        )
    if prompt_version < PROMPT_SCHEMA_VERSION:
        # Preserve the user's saved system_prompt exactly. Current mandatory
        # policy is layered at runtime rather than replacing custom text.
        current["system_prompt_schema_version"] = PROMPT_SCHEMA_VERSION
        changed = True
    # Consolidate legacy response preferences into one canonical settings object.
    preferences = current.get("vice_ui_personalization")
    if not isinstance(preferences, dict):
        preferences = {}
    preferences = dict(preferences)
    migrated_preferences = False
    for legacy_key, canonical_key in (
        ("response_style", "style"),
        ("custom_instructions", "instructions"),
        ("auto_speak_responses", "auto_speak"),
    ):
        if legacy_key in current:
            legacy_value = current.pop(legacy_key)
            if canonical_key not in preferences:
                preferences[canonical_key] = legacy_value
            migrated_preferences = True
    if migrated_preferences:
        current["vice_ui_personalization"] = preferences
        changed = True

    if version < CONFIG_SCHEMA_VERSION:
        # Schema upgrades are additive and only change values covered by an
        # explicit migration above; all other user and extension values survive.
        current["config_schema_version"] = CONFIG_SCHEMA_VERSION
        changed = True
    return current, changed


def load_config():
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        cfg = json.load(f)
    cfg, migrated = _migrate_config(cfg)
    if migrated:
        with _CONFIG_UPDATE_LOCK:
            # Re-read under the write lock so concurrent settings are not lost.
            with CONFIG_PATH.open("r", encoding="utf-8") as f:
                latest = json.load(f)
            latest, latest_migrated = _migrate_config(latest)
            if latest_migrated:
                _write_config_atomic(latest)
            cfg = latest
    configured_roots = [
        Path(os.path.expandvars(p)).expanduser()
        for p in cfg.get("search_roots", [])
    ]

    # Older generated configs shipped with Documents as the sole default.
    # Expand that unchanged default to the user's standard data folders, but
    # never broaden an explicitly customized root list.
    legacy_documents = (Path.home() / "Documents").resolve(strict=False)
    is_legacy_default = (
        len(configured_roots) == 1
        and configured_roots[0].resolve(strict=False) == legacy_documents
    )
    if not configured_roots or is_legacy_default:
        cfg["search_roots"] = _default_user_search_roots()
    else:
        cfg["search_roots"] = [
            str(_resolve_standard_known_folder_alias(path))
            for path in configured_roots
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
    if "config_schema_version" in updates:
        raise ValueError("config_schema_version is managed by VICE migrations.")
    with _CONFIG_UPDATE_LOCK:
        try:
            with CONFIG_PATH.open("r", encoding="utf-8") as stream:
                current = json.load(stream)
        except FileNotFoundError:
            current = {}
        current, _ = _migrate_config(current)
        current.update(updates)
        current["config_schema_version"] = CONFIG_SCHEMA_VERSION
        _write_config_atomic(current)
        return current
