"""Conservative adaptive selection among already-installed local Ollama models."""
from __future__ import annotations

import re

_COMPLEX = re.compile(
    r"\b(analy[sz]e|architecture|debug|compare|design|investigate|multi[- ]step|"
    r"optimi[sz]e|reasoning|review|security audit|trade[- ]off|write a report|"
    r"step[- ]by[- ]step|root cause|deep dive|comprehensive)\b", re.I
)
_COMPLEX_PLAN = re.compile(r"\b(make|create|build|design)\s+(?:a\s+)?plan\b|\bplan\s+(?:how|a|the)\b", re.I)


def is_complex_request(request: str) -> bool:
    """Return whether a request merits the slower reasoning path in Auto mode."""
    text = str(request or "").strip()
    return bool(
        _COMPLEX.search(text)
        or _COMPLEX_PLAN.search(text)
        or len(text) > 650
        or text.count("?") >= 3
        or len(re.findall(r"\b(and|then|also)\b", text, re.I)) >= 5
    )


def should_use_think(request: str, mode: str = "auto") -> bool:
    selected = str(mode or "auto").lower()
    if selected == "think":
        return True
    if selected == "quick":
        return False
    return is_complex_request(request)


def response_mode_for_think_toggle(enabled: bool) -> str:
    """Map the binary Think control to an explicit non-adaptive mode."""
    return "think" if bool(enabled) else "quick"


def select_model_for_request(
    request: str, config: dict, client, think_enabled: bool = False, mode: str | None = None
) -> str:
    """Choose an installed local model; explicit Quick/Think/Auto modes are respected.

    Quick always uses the fast model. Think always prefers the reasoning model.
    Auto uses a conservative complexity signal. No model is downloaded automatically.
    """
    default = str(config.get("model", client.model)).strip() or str(client.model)
    fast = str(config.get("fast_model", default)).strip() or default
    reasoning = str(config.get("reasoning_model", default)).strip() or default
    selected_mode = str(mode or ("think" if think_enabled else "auto")).lower()
    if selected_mode not in {"quick", "auto", "think"}:
        selected_mode = "auto"

    if selected_mode == "quick":
        desired = fast
    elif selected_mode == "think":
        desired = reasoning
    else:
        desired = reasoning if is_complex_request(request) else fast

    fallback = str(config.get("fallback_model", "")).strip()
    if desired in {default, client.model} and not fallback:
        return desired

    try:
        installed = {str(name).strip() for name in (client.available_models() or []) if str(name).strip()}
    except Exception:
        # Discovery failure must not block the configured default-model path.
        return default
    if desired in installed:
        return desired
    # Prefer the explicitly configured fallback before any secondary routing
    # target. This keeps a missing default model from producing a dead request.
    if fallback and fallback in installed:
        return fallback
    if fast in installed:
        return fast
    if default in installed:
        return default
    # Preserve the default name so the normal Ollama error path explains that
    # no configured model is available; never download one automatically.
    return default
