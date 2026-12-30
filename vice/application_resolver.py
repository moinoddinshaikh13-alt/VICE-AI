"""Shared inventory-driven resolver for installed applications and games."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from difflib import SequenceMatcher
import hashlib
import re
import unicodedata

_UNSAFE_LABEL = re.compile(
    r"\b(?:uninstall(?:er)?|unins\d*|uninst|remove|repair|setup|install(?:er)?|update(?:r)?|maintenance(?:tool)?)\b", re.I
)
_UNSAFE_EXECUTABLE = re.compile(
    r"^(?:unins\d*|uninstall(?:er)?|uninst|setup|install(?:er)?|repair|"
    r".*update(?:r)?|maintenance(?:tool)?|crashpad_handler|crashreporter|"
    r"werfault|wermgr|.*(?:updater|crashreporter)|claude-ssh-askpass|"
    r"windowsPackageManagerServer|winget|msoadfsb|msoasb|msoxmled|"
    r"sdxhelper|skypeserver|xboxpcappadminserver)\.exe$", re.I
)
_ALIAS_PATTERN = re.compile(r"^[\w][\w .+'()&-]{0,63}$", re.UNICODE)

DEFAULT_APPLICATION_ALIASES = {
    "visual studio code": ("vs code", "vscode", "code", "this code"),
    "google chrome": ("chrome", "google browser", "chrome browser"),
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
            f"{label} · ID {application_identity_token(item.application)[:6]}"
            if counts[label.casefold()] > 1 else label
            for item, label in zip(self.matches, labels)
        )

_SPOKEN_TEENS = {
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19,
}
_SPOKEN_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
_SPOKEN_UNITS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9,
}


def normalize_application_query(value):
    """Normalize Unicode, spoken letter names and bounded spoken numbers for inventory matching."""
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    raw_tokens = re.findall(r"[^\W_]+", text, flags=re.UNICODE)
    tokens = []
    index = 0
    while index < len(raw_tokens):
        token = raw_tokens[index]
        if len(token) == 1 and token.isalpha():
            end = index
            letters = []
            while end < len(raw_tokens) and len(raw_tokens[end]) == 1 and raw_tokens[end].isalpha():
                letters.append(raw_tokens[end])
                end += 1
            tokens.append("".join(letters) if len(letters) > 1 else letters[0])
            index = end
            continue
        tokens.append(token)
        index += 1

    normalized = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token in _SPOKEN_TENS:
            number = _SPOKEN_TENS[token]
            if index + 1 < len(tokens):
                unit_token = tokens[index + 1]
                if unit_token in _SPOKEN_UNITS:
                    number += _SPOKEN_UNITS[unit_token]
                    index += 1
                elif unit_token.isdecimal() and 0 <= int(unit_token) <= 9:
                    number += int(unit_token)
                    index += 1
            normalized.append(str(number))
        elif token in _SPOKEN_TEENS:
            normalized.append(str(_SPOKEN_TEENS[token]))
        else:
            normalized.append(token)
        index += 1
    return " ".join(normalized)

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

def application_identity_token(record):
    """Return a non-reversible stable token for one discovered launch identity."""
    identity = _stable_identity(record)
    return hashlib.sha256(identity.encode("utf-8", errors="replace")).hexdigest()


def resolve_application_identity(identity_token, inventory):
    """Resolve a previously displayed candidate only if it still exists in the live inventory."""
    token = str(identity_token or "").strip().casefold()
    if not re.fullmatch(r"[a-f0-9]{64}", token):
        return ApplicationResolution("not_found")
    records = build_application_records(inventory if isinstance(inventory, (Mapping, list, tuple)) else [])
    for record in records:
        if _is_safe_application(record) and application_identity_token(record) == token:
            item = dict(record)
            return ApplicationResolution("matched", item, (ApplicationCandidate(item, 1.0, "stable_identity"),))
    return ApplicationResolution("not_found")


def resolve_application_choice(request, pending, inventory):
    """Resolve a short answer against a stored candidate list, revalidating each identity."""
    if not isinstance(pending, Mapping) or pending.get("kind") != "application_selection":
        return ApplicationResolution("not_found")
    stored = pending.get("candidates")
    if not isinstance(stored, (list, tuple)) or not 1 <= len(stored) <= 5:
        return ApplicationResolution("stale")
    candidates = []
    for item in stored:
        if not isinstance(item, Mapping):
            return ApplicationResolution("stale")
        token = str(item.get("identity") or "").strip().casefold()
        label = str(item.get("label") or "").strip()
        if not re.fullmatch(r"[a-f0-9]{64}", token) or not label:
            return ApplicationResolution("stale")
        candidates.append({"identity": token, "label": label})

    records = build_application_records(inventory if isinstance(inventory, (Mapping, list, tuple)) else [])
    current = {}
    for record in records:
        if not _is_safe_application(record):
            continue
        token = application_identity_token(record)
        if token in {item["identity"] for item in candidates}:
            current.setdefault(token, dict(record))
    if any(item["identity"] not in current for item in candidates):
        return ApplicationResolution("stale")

    answer = str(request or "").strip().strip(".!?")
    if not answer or len(answer) > 120 or re.search(r"\b(?:what|which|why|how|explain|tell me)\b", answer, re.I):
        return ApplicationResolution("not_found")
    answer = re.sub(
        r"^(?:(?:no|not that)[, ]+)?(?:please\s+)?(?:(?:i\s+(?:mean|meant|choose|want)|"
        r"i was referring to|actually|rather|instead|choose|select|open|launch|start|use)[, ]+)+",
        "", answer, flags=re.I,
    ).strip()
    answer = re.sub(r"^(?:the|option)\s+", "", answer, flags=re.I).strip()

    ordinal = re.fullmatch(
        r"(first|1st|1|one|second|2nd|2|two|third|3rd|3|three|fourth|4th|4|four|fifth|5th|5|five)"
        r"(?:\s+(?:one|option|app|application))?",
        answer, re.I,
    )
    ordinal_values = {
        "first": 0, "1st": 0, "1": 0, "one": 0,
        "second": 1, "2nd": 1, "2": 1, "two": 1,
        "third": 2, "3rd": 2, "3": 2, "three": 2,
        "fourth": 3, "4th": 3, "4": 3, "four": 3,
        "fifth": 4, "5th": 4, "5": 4, "five": 4,
    }
    selected = []
    if ordinal:
        index = ordinal_values[ordinal.group(1).casefold()]
        if index < len(candidates):
            selected = [candidates[index]]
    else:
        answer = re.sub(r"\s+(?:one|option|app|application)$", "", answer, flags=re.I).strip()
        query_tokens = normalize_application_query(answer).split()
        ignored = {"the", "one", "option", "app", "application", "please", "i", "mean", "meant", "choose", "select"}
        query_tokens = [token for token in query_tokens if token not in ignored]
        if not query_tokens:
            return ApplicationResolution("not_found")
        for candidate in candidates:
            record = current[candidate["identity"]]
            descriptor = " ".join(
                [candidate["label"]]
                + [str(record.get(field) or "") for field in (
                    "name", "id", "publisher", "version", "package_id",
                    "executable", "shortcut_path", "source",
                )]
            )
            descriptor_tokens = set(normalize_application_query(descriptor).split())
            if all(token in descriptor_tokens for token in query_tokens):
                selected.append(candidate)
    if len(selected) != 1:
        return ApplicationResolution("ambiguous" if len(selected) > 1 else "not_found")
    record = current[selected[0]["identity"]]
    item = dict(record)
    return ApplicationResolution("matched", item, (ApplicationCandidate(item, 1.0, "clarification"),))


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

def _ordered_token_score(query_tokens, candidate_tokens, *, allow_exact_token_prefix=False):
    # Do not let an exact app-name prefix silently select a distinct variant
    # such as "Notepad (old)". Familiar generic suffixes remain acceptable.
    generic_suffixes = {"desktop", "app", "application", "launcher", "browser"}
    if (
        len(query_tokens) == 1 and len(query_tokens[0]) >= 4
        and len(candidate_tokens) > 1
        and candidate_tokens[0] == query_tokens[0]
        and not set(candidate_tokens[1:]).issubset(generic_suffixes)
        and not allow_exact_token_prefix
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
    # Publisher, version, package IDs, paths and discovery-source labels are
    # descriptive metadata, never names a user means when asking to open an app.
    # Matching these fields caused "open Microsoft Store" to match every app
    # published by Microsoft Store and made metadata fragments accidental aliases.
    # Launch commands are execution data, not natural-language aliases.
    texts.extend((x, "saved_alias") for x in user_aliases.get(identity, ()))
    record_aliases = record.get("aliases", ())
    if isinstance(record_aliases, str):
        record_aliases = (record_aliases,)
    if isinstance(record_aliases, (list, tuple, set)):
        texts.extend((str(value), "inventory_alias") for value in record_aliases if str(value).strip())
    # Discovery can merge several Start Menu/registry display labels into
    # one launch identity. Apply built-in aliases to every retained label,
    # not only the first label chosen as the primary display name. Otherwise
    # a secondary "Calculator" label loses its "calc" alias and the raw
    # executable name can compete with unrelated Calc-prefixed applications.
    canonical_labels = {normalize_application_query(name)}
    canonical_labels.update(
        normalize_application_query(value)
        for value in record_aliases
        if str(value or "").strip()
    )
    for canonical_name, aliases in DEFAULT_APPLICATION_ALIASES.items():
        if normalize_application_query(canonical_name) in canonical_labels:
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
        executable = re.split(r"[\\\\/]", str(parts[0]))[-1]
        if _UNSAFE_EXECUTABLE.fullmatch(executable):
            return False
        # Libraries, drivers, control-panel modules and installer packages
        # are supporting material, not user-launchable application records.
        suffix = re.search(r"(\.[a-z0-9]{1,8})$", executable, re.I)
        if suffix and suffix.group(1).casefold() in {
            ".dll", ".sys", ".ocx", ".mui", ".cpl", ".msi", ".msp",
            ".manifest", ".pak", ".dat",
        }:
            return False
    return True

def _resolve_application_legacy(query, inventory, *, aliases=None, min_score=0.84, ambiguity_margin=0.07):
    """Resolve by exact name/alias priority, then bounded fuzzy matching.

    Exact installed names outrank aliases; saved and inventory aliases outrank
    built-in aliases; all exact matches outrank fuzzy lookalikes. Ties at the
    same priority remain ambiguous rather than choosing by inventory order.
    """
    target = normalize_application_query(query)
    if not target:
        return ApplicationResolution("not_found")
    aliases = get_application_aliases() if aliases is None else aliases
    if not isinstance(aliases, Mapping):
        aliases = {}
    records = build_application_records(inventory if isinstance(inventory, (Mapping, list, tuple)) else [])
    target_tokens, target_compact = target.split(), _compact(target)
    priority_by_source = {
        "name": 6,
        "saved_alias": 5,
        "inventory_alias": 5,
        "default_alias": 4,
    }
    # If a short brand/product token is shared by multiple installed app
    # names (for example, "OMEN"), do not discard the candidate where that
    # token happens to be the first word. Doing so made the resolver silently
    # choose a different product whose name contained the same token later.
    exact_token_identities = set()
    if len(target_tokens) == 1:
        for record in records:
            identity, texts = _record_texts(record, aliases)
            if any(
                target_tokens[0] in normalize_application_query(value).split()
                for value, source in texts
                if source in {"name", "saved_alias", "inventory_alias", "default_alias"}
            ):
                exact_token_identities.add(identity)
    allow_exact_token_prefix = len(exact_token_identities) > 1

    scored, seen = [], set()
    for record in records:
        if not _is_safe_application(record):
            continue
        identity, texts = _record_texts(record, aliases)
        if identity in seen:
            continue
        seen.add(identity)
        best_priority, best_score, matched_on = -1, 0.0, ""
        for value, source in texts:
            normalized = normalize_application_query(value)
            if not normalized:
                continue
            compact = _compact(normalized)
            if normalized == target:
                score, priority = 1.0, priority_by_source.get(source, 2)
            elif compact == target_compact:
                score, priority = 0.99, priority_by_source.get(source, 2)
            elif len(target_compact) >= 3 and compact.endswith(target_compact):
                score, priority = 0.96, 1
            else:
                score = _ordered_token_score(
                    target_tokens, normalized.split(),
                    allow_exact_token_prefix=allow_exact_token_prefix,
                )
                priority = 0 if score >= float(min_score) else -1
            if score >= float(min_score) and (priority, score) > (best_priority, best_score):
                best_priority, best_score, matched_on = priority, score, source
        if best_priority >= 0:
            scored.append((best_priority, ApplicationCandidate(dict(record), best_score, matched_on)))
    if not scored:
        return ApplicationResolution("not_found")
    scored.sort(key=lambda item: (
        -item[0],
        -item[1].score,
        str(item[1].application.get("name") or item[1].application.get("id") or "").casefold(),
    ))
    highest_priority = scored[0][0]
    top = [candidate for priority, candidate in scored if priority == highest_priority]
    matches = tuple(top[:5])
    # Fuzzy evidence is not strong enough to choose between distinct installed identities.
    # Even when one typo score is numerically higher, a second fuzzy candidate
    # must be shown to the user rather than silently launched.
    if len(top) > 1 and (
        highest_priority == 0
        or top[0].score - top[1].score < float(ambiguity_margin)
    ):
        return ApplicationResolution("ambiguous", matches=matches)
    return ApplicationResolution("matched", dict(top[0].application), matches)



def resolve_application(query, inventory, *, aliases=None, min_score=0.84, ambiguity_margin=0.07):
    """Compatibility adapter over the canonical app catalogue.

    The public legacy signature and result dataclasses remain stable. Default
    resolution is delegated to app_catalog so runtime and compatibility callers
    share one matching/alias policy. Non-default tuning arguments retain the
    historical resolver behavior for callers that explicitly depend on them.
    """
    if float(min_score) != 0.84 or float(ambiguity_margin) != 0.07:
        return _resolve_application_legacy(
            query, inventory, aliases=aliases,
            min_score=min_score, ambiguity_margin=ambiguity_margin,
        )

    from vice.app_catalog import (
        BUILTIN_ALIASES, resolve_application as resolve_canonical,
    )

    user_aliases = get_application_aliases() if aliases is None else aliases
    if not isinstance(user_aliases, Mapping):
        user_aliases = {}
    records = build_application_records(
        inventory if isinstance(inventory, (Mapping, list, tuple)) else []
    )
    canonical_records = []
    for record in records:
        if not _is_safe_application(record):
            continue
        item = dict(record)
        identity = _stable_identity(item)
        saved = user_aliases.get(identity, ())
        if isinstance(saved, str):
            saved = (saved,)
        existing = item.get("aliases", ())
        if isinstance(existing, str):
            existing = (existing,)
        canonical_name = normalize_application_query(item.get("name"))
        builtins = ()
        for label, values in BUILTIN_ALIASES.items():
            if normalize_application_query(label) == canonical_name:
                builtins = tuple(values)
                break
        legacy_builtins = DEFAULT_APPLICATION_ALIASES.get(canonical_name, ())
        item["aliases"] = list(dict.fromkeys(
            [str(value) for value in existing if str(value).strip()]
            + [str(value) for value in builtins if str(value).strip()]
            + [str(value) for value in legacy_builtins if str(value).strip()]
            + [str(value) for value in saved if str(value).strip()]
        ))
        canonical_records.append(item)

    result = resolve_canonical(query, canonical_records)
    if result.status == "not_found":
        # Preserve bounded legacy ASR token-joining and secondary-label alias
        # behavior where the canonical catalog intentionally uses stricter
        # direct token matching.
        compatible = _resolve_application_legacy(
            query, records, aliases=user_aliases,
        )
        if compatible.status != "not_found":
            return compatible
        return ApplicationResolution("not_found")

    if result.status == "matched" and result.application:
        probe_identity, probe_texts = _record_texts(result.application, user_aliases)
        if not any(
            normalize_application_query(value) == normalize_application_query(query)
            for value, _source in probe_texts
        ):
            compatible = _resolve_application_legacy(
                query, records, aliases=user_aliases,
            )
            if compatible.status == "ambiguous":
                return compatible

    if result.status not in {"matched", "ambiguous"}:
        return ApplicationResolution(result.status)

    selected = (
        [result.application] if result.status == "matched" and result.application
        else list(result.matches)
    )
    candidates = []
    target = normalize_application_query(query)
    for item in selected:
        record = dict(item)
        identity, texts = _record_texts(record, user_aliases)
        matched_on = "fuzzy"
        score = 0.90
        for value, source in texts:
            if normalize_application_query(value) != target:
                continue
            matched_on = source
            score = 1.0
            break
        labels = [record.get("name"), *(record.get("aliases") or ())]
        for label in labels:
            canonical_label = normalize_application_query(label)
            default_aliases = DEFAULT_APPLICATION_ALIASES.get(canonical_label, ())
            if any(normalize_application_query(value) == target for value in default_aliases):
                matched_on = "default_alias"
                break
        candidates.append(ApplicationCandidate(record, score, matched_on))
    return ApplicationResolution(
        result.status,
        candidates[0].application if result.status == "matched" and candidates else None,
        tuple(candidates),
    )


def rank_application_entries(query, entries, *, aliases=None):
    records = [dict(x) for x in (entries or ()) if isinstance(x, Mapping)]
    if not str(query or "").strip():
        return records
    result = resolve_application(query, records, aliases=aliases)
    if result.matches:
        return [dict(x.application) for x in result.matches]
    needle = normalize_application_query(query)
    return [
        x for x in records
        if needle and needle in normalize_application_query(" ".join(
            [str(x.get("name") or "")]
            + [str(value) for value in (x.get("aliases") or ())]
        ))
    ]
