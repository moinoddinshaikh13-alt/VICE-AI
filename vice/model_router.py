"""Conservative adaptive selection among already-installed local Ollama models."""
from __future__ import annotations

import re

_COMPLEX = re.compile(
    r"\b(analy[sz]e|architecture|debug|compare|design|investigate|multi[- ]step|"
    r"optimi[sz]e|reasoning|review|security audit|trade[- ]off|write a report|"
    r"step[- ]by[- ]step|root cause|deep dive|comprehensive)\b", re.I
)
_COMPLEX_PLAN = re.compile(r"\b(make|create|build|design)\s+(?:a\s+)?plan\b|\bplan\s+(?:how|a|the)\b", re.I)


def select_model_for_request(
    request: str, config: dict, client, think_enabled: bool = False
) -> str:
    """Choose an installed local model; explicit Think always prefers reasoning.

    Short everyday requests stay on the fast model. Auto-routing uses a conservative
    complexity signal and never downloads or starts a model that is not installed.
    """
    default = str(config.get("model", client.model)).strip() or str(client.model)
    fast = str(config.get("fast_model", default)).strip() or default
    reasoning = str(config.get("reasoning_model", default)).strip() or default
    text = str(request or "").strip()

    complex_request = (
        bool(_COMPLEX.search(text))
        or bool(_COMPLEX_PLAN.search(text))
        or len(text) > 650
        or text.count("?") >= 3
        or len(re.findall(r"\b(and|then|also)\b", text, re.I)) >= 5
    )
    desired = reasoning if think_enabled or complex_request else fast

    if desired in {default, client.model}:
        return desired

    installed = client.available_models()
    if desired in installed:
        return desired
    # A missing fast or reasoning model must not prevent a response.
    if fast in installed:
        return fast
    return default
