"""Shared inventory-driven resolver for installed applications and games."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from difflib import SequenceMatcher
import re
import unicodedata

_UNSAFE_LABEL = re.compile(
    r"\b(?:uninstall(?:er)?|unins\d*|uninst|remove|repair|setup|install(?:er)?|update(?:r)?|maintenance(?:tool)?)\b", re.I
)
_UNSAFE_EXECUTABLE = re.compile(
    r"^(?:unins\d*|uninstall(?:er)?|uninst|setup|install(?:er)?|repair|update(?:r)?|maintenance(?:tool)?)\.exe$", re.I
)
_ALIAS_PATTERN = re.compile(r"^[\w][\w .+'()&-]{0,63}$", re.UNICODE)

DEFAULT_APPLICATION_ALIASES = {
    "visual studio code": ("vs code", "vscode", "code"),
    "calculator": ("calc",),
    "command prompt": ("cmd",),
    "file explorer": ("files", "explorer"),
    "recycle bin": ("trash", "deleted files", "where deleted files go", "thing where deleted files go", "the thing where deleted files go"),
    "downloads": ("my downloads", "download folder"),
    "documents": ("my documents", "documents folder", "document folder"),
    "pictures": ("my pictures", "pictures folder", "photos folder"),
    "videos": ("my videos", "videos folder", "video folder"),
    "desktop": ("my desktop", "desktop folder"),
    "windows settings": ("windows setting",),
}

@dataclass(frozen=True)
class ApplicationCandidate:
    application: dict
    score: float
    matched_on: str

@dataclass(frozen=True)
class ApplicationResolution:
    status: str
    application: dict | None = None
    matches: tuple[ApplicationCandidate, ...] = ()

    @property
    def candidate_names(self):
        return tuple(str(x.application.get("name") or x.application.get("id") or "") for x in self.matches)

    @property
    def candidate_labels(self):
        labels = [_candidate_label(item.application) for item in self.matches]
        counts = {}
        for label in labels:
            counts[label.casefold()] = counts.get(label.casefold(), 0) + 1
        return tuple(
            f"{label} · {str(item.application.get('candidate_id') or item.application.get('id') or index)[-6:]}"
            if counts[label.casefold()] > 1 else label
            for index, (item, label) in enumerate(zip(self.matches, labels), 1)
        )

def normalize_application_query(value):
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    return " ".join(re.findall(r"[^\W_]+", text, flags=re.UNICODE))

def _compact(value):
    return re.sub(r"[\W_]+", "", normalize_application_query(value), flags=re.UNICODE)


def _candidate_label(record):
    """Return a concise, non-secret differentiator for duplicate display names."""
    name = str(record.get("name") or record.get("id") or "Installed application").strip()
    details = []
    for field in ("publisher", "version"):
        value = str(record.get(field) or "").strip()
        if value:
            details.append(("v" if field == "version" else "") + value[:60])
    package_id = str(record.get("package_id") or "").strip()
    if package_id:
        details.append("package " + package_id.split("!")[-1][:48])
    executable = str(record.get("executable") or "").strip()
    shortcut = str(record.get("shortcut_path") or "").strip()
    for value in (executable, shortcut):
        if value:
            leaf = re.split(r"[\\/]", value.rstrip("\\/"))[-1]
            if leaf:
                details.append(leaf[:64])
                break
    source = str(record.get("source") or "").replace("_", " ").strip()
    if source and not details:
        details.append(source[:60])
    return name if not details else f"{name} — {' · '.join(details)}"

def _stable_identity(record):
    if record.get("command"):
        try:
            from vice.supplied_ui.game_library import game_launch_identity
            return game_launch_identity(record)
        except Exception:
            pass
    if record.get("cmd") or record.get("command"):
        try:
            from vice.supplied_ui.application_library import application_launch_identity
            return application_launch_identity(record)
        except Exception:
            pass
    return "name:" + unicodedata.normalize("NFKC", str(record.get("name") or record.get("id") or "")).casefold().strip()

def build_application_records(inventory, metadata=None, game_names=()):
    metadata = metadata if isinstance(metadata, Mapping) else {}
    game_names = {str(x).casefold() for x in (game_names or ())}
    if isinstance(inventory, Mapping):
        source_items = inventory.items()
    elif isinstance(inventory, (list, tuple)):
        source_items = ((None, x) for x in inventory)
    else:
        source_items = ()
    records = []
    for key, value in source_items:
        if key is None and isinstance(value, Mapping):
            record = dict(value)
            name = str(record.get("name") or record.get("id") or "").strip()
        elif key is None:
            name = str(value or "").strip()
            record = {"name": name, "id": name}
        else:
            name = str(key or "").strip()
            record = {"name": name, "id": name}
            if isinstance(value, Mapping):
                record.update(dict(value))
            elif isinstance(value, (list, tuple)):
                record["cmd"] = list(value)
            else:
                record["cmd"] = [str(value)] if value else []
        if not name:
            continue
        record["name"] = str(record.get("name") or name)
        record["id"] = str(record.get("id") or name)
        if "cmd" not in record and "command" in record:
            record["cmd"] = record["command"]
        record.setdefault("cmd", [])
        extra = metadata.get(name.casefold(), {})
        if isinstance(extra, Mapping):
            for field, field_value in extra.items():
                if field_value and not record.get(field):
                    record[field] = field_value
        parts = record.get("cmd")
        if isinstance(parts, str):
            parts = [parts]
        elif isinstance(parts, (list, tuple)):
            parts = [str(x).strip() for x in parts if str(x).strip()]
        else:
            parts = []
        record["cmd"] = parts
        if parts:
            first = str(parts[0]).strip()
            if not record.get("executable") and first.casefold().endswith(".exe"):
                record["executable"] = first
            if not record.get("shortcut_path") and first.casefold().endswith(".lnk"):
                record["shortcut_path"] = first
            if not record.get("package_id"):
                for part in parts[1:]:
                    match = re.search(r"shell:AppsFolder\\(.+)$", str(part), re.I)
                    if match:
                        record["package_id"] = match.group(1)
                        break
        record["is_game"] = bool(record.get("is_game") or name.casefold() in game_names)
        record.setdefault("category", "Installed game" if record["is_game"] else "Installed application")
        records.append(record)
    return records

def get_application_aliases(config=None):
    if config is None:
        try:
            from vice.config import load_config
            config = load_config()
        except Exception:
            config = {}
    raw = config.get("vice_app_aliases", {}) if isinstance(config, Mapping) else {}
    if not isinstance(raw, Mapping):
        return {}
    result = {}
    for identity, values in raw.items():
        if not isinstance(identity, str) or not identity.strip():
            continue
        if isinstance(values, str):
            values = [values]
        if not isinstance(values, (list, tuple)):
            continue
        clean = []
        for value in values:
            alias = str(value or "").strip()
            if _ALIAS_PATTERN.fullmatch(alias) and len(normalize_application_query(alias)) >= 2:
                clean.append(alias)
        if clean:
            result[identity] = tuple(dict.fromkeys(clean))
    return result

def add_application_alias(application, alias):
    record = dict(application) if isinstance(application, Mapping) else {"name": str(application or "")}
    alias = str(alias or "").strip()
    if not _ALIAS_PATTERN.fullmatch(alias) or len(normalize_application_query(alias)) < 2:
        raise ValueError("Alias must be 2–64 characters and contain only a readable application name.")
    identity = _stable_identity(record)
    if not identity or identity == "name:":
        raise ValueError("The application has no stable inventory identity.")
    from vice.config import load_config, save_config_updates
    aliases = get_application_aliases(load_config())
    normalized = normalize_application_query(alias)
    for other_identity, values in aliases.items():
        if other_identity != identity and any(normalize_application_query(x) == normalized for x in values):
            raise ValueError("That alias is already assigned to another installed item.")
    current = list(aliases.get(identity, ()))
    if normalized not in {normalize_application_query(x) for x in current}:
        current.append(alias)
    aliases[identity] = tuple(current)
    save_config_updates({"vice_app_aliases": {k: list(v) for k, v in aliases.items()}})
    return True

def remove_application_alias(application, alias):
    record = dict(application) if isinstance(application, Mapping) else {"name": str(application or "")}
    identity = _stable_identity(record)
    normalized = normalize_application_query(alias)
    from vice.config import load_config, save_config_updates
    aliases = get_application_aliases(load_config())
    current = [x for x in aliases.get(identity, ()) if normalize_application_query(x) != normalized]
    if len(current) == len(aliases.get(identity, ())):
        return False
    if current:
        aliases[identity] = tuple(current)
    else:
        aliases.pop(identity, None)
    save_config_updates({"vice_app_aliases": {k: list(v) for k, v in aliases.items()}})
    return True

def _query_forms(tokens):
    forms = [list(tokens)]
    for i in range(len(tokens) - 1):
        forms.append(tokens[:i] + [tokens[i] + tokens[i + 1]] + tokens[i + 2:])
    return forms

def _token_similarity(query, candidate):
    if query == candidate:
        return 1.0
    if min(len(query), len(candidate)) < 3:
        return 0.0
    ratio = SequenceMatcher(None, query, candidate).ratio()
    # Permit a short, bounded ASR truncation (e.g. "note" -> "Notepad"),
    # but do not let a broader product name collapse to a shorter one
    # (e.g. "Chrome" -> "Chromebook").
    if candidate.startswith(query) and len(candidate) - len(query) <= 3:
        return max(ratio, 0.91)
    return ratio if ratio >= 0.82 else 0.0

def _ordered_token_score(query_tokens, candidate_tokens):
    # Do not let an exact app-name prefix silently select a distinct variant
    # such as "Notepad (old)". Familiar generic suffixes remain acceptable.
    generic_suffixes = {"desktop", "app", "application", "launcher", "browser"}
    if (
        len(query_tokens) == 1 and len(query_tokens[0]) >= 4
        and len(candidate_tokens) > 1
        and candidate_tokens[0] == query_tokens[0]
        and not set(candidate_tokens[1:]).issubset(generic_suffixes)
    ):
        return 0.0
    best = 0.0
    for form in _query_forms(query_tokens):
        if not form:
            continue
        positions, scores, cursor = [], [], 0
        for token in form:
            match = None
            for i in range(cursor, len(candidate_tokens)):
                score = _token_similarity(token, candidate_tokens[i])
                if score >= 0.82:
                    match = (i, score)
                    break
            if match is None:
                break
            positions.append(match[0])
            scores.append(match[1])
            cursor = match[0] + 1
        else:
            gaps = sum(max(0, positions[i] - positions[i - 1] - 1) for i in range(1, len(positions)))
            extras = max(0, len(candidate_tokens) - len(form))
            score = sum(scores) / len(scores) + 0.015 - min(gaps, 4) * 0.02 - min(extras, 5) * 0.012
            best = max(best, score)
    return max(0.0, min(1.0, best))

def _record_texts(record, user_aliases):
    name = str(record.get("name") or record.get("id") or "").strip()
    identity = _stable_identity(record)
    texts = [(name, "name")]
    for field in ("publisher", "version", "executable", "package_id", "shortcut_path", "install_location", "source"):
        value = str(record.get(field) or "").strip()
        if value:
            texts.append((value, field))
            if field in {"executable", "shortcut_path"}:
                base = re.split(r"[\\/]", value)[-1]
                texts.append((re.sub(r"\.[^.]+$", "", base), field))
    parts = record.get("cmd", record.get("command", []))
    if isinstance(parts, str):
        parts = [parts]
    for part in parts if isinstance(parts, (list, tuple)) else ():
        value = str(part or "").strip()
        if value:
            texts.append((value, "command"))
            base = re.split(r"[\\/]", value)[-1]
            texts.append((re.sub(r"\.[^.]+$", "", base), "command"))
    texts.extend((x, "saved_alias") for x in user_aliases.get(identity, ()))
    record_aliases = record.get("aliases", ())
    if isinstance(record_aliases, str):
        record_aliases = (record_aliases,)
    if isinstance(record_aliases, (list, tuple, set)):
        texts.extend((str(value), "inventory_alias") for value in record_aliases if str(value).strip())
    canonical = normalize_application_query(name)
    for canonical_name, aliases in DEFAULT_APPLICATION_ALIASES.items():
        if canonical == normalize_application_query(canonical_name):
            texts.extend((x, "default_alias") for x in aliases)
    return identity, texts

def _is_safe_application(record):
    name = str(record.get("name") or record.get("id") or "").strip()
    if not name or len(name) > 160 or _UNSAFE_LABEL.search(name):
        return False
    parts = record.get("cmd", record.get("command", []))
    if isinstance(parts, str):
        parts = [parts]
    if isinstance(parts, (list, tuple)) and parts:
        executable = re.split(r"[\\/]", str(parts[0]))[-1]
        if _UNSAFE_EXECUTABLE.fullmatch(executable):
            return False
    return True

def resolve_application(query, inventory, *, aliases=None, min_score=0.84, ambiguity_margin=0.07):
    target = normalize_application_query(query)
    if not target:
        return ApplicationResolution("not_found")
    aliases = get_application_aliases() if aliases is None else aliases
    if not isinstance(aliases, Mapping):
        aliases = {}
    records = build_application_records(inventory if isinstance(inventory, (Mapping, list, tuple)) else [])
    target_tokens, target_compact = target.split(), _compact(target)
    scored, seen = [], set()
    for record in records:
        if not _is_safe_application(record):
            continue
        identity, texts = _record_texts(record, aliases)
        if identity in seen:
            continue
        seen.add(identity)
        best_score, matched_on = 0.0, ""
        for value, source in texts:
            normalized = normalize_application_query(value)
            if not normalized:
                continue
            compact = _compact(normalized)
            if normalized == target:
                score = 1.0
            elif compact == target_compact:
                score = 0.99
            elif len(target_compact) >= 3 and compact.endswith(target_compact):
                score = 0.96
            else:
                score = _ordered_token_score(target_tokens, normalized.split())
            if score > best_score:
                best_score, matched_on = score, source
        if best_score >= float(min_score):
            scored.append(ApplicationCandidate(dict(record), best_score, matched_on))
    scored.sort(key=lambda x: (-x.score, str(x.application.get("name") or x.application.get("id") or "").casefold()))
    if not scored:
        return ApplicationResolution("not_found")
    matches = tuple(scored[:5])
    if len(scored) > 1 and scored[0].score - scored[1].score < float(ambiguity_margin):
        return ApplicationResolution("ambiguous", matches=matches)
    return ApplicationResolution("matched", dict(scored[0].application), matches)

def rank_application_entries(query, entries, *, aliases=None):
    records = [dict(x) for x in (entries or ()) if isinstance(x, Mapping)]
    if not str(query or "").strip():
        return records
    result = resolve_application(query, records, aliases=aliases)
    if result.matches:
        return [dict(x.application) for x in result.matches]
    needle = normalize_application_query(query)
    return [x for x in records if needle and needle in normalize_application_query(" ".join(
        str(x.get(field) or "") for field in ("name", "category", "publisher", "executable", "package_id")
    ))]
