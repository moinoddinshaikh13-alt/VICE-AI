"""Conservative adaptive selection among already-installed local Ollama models."""
from __future__ import annotations
import re

_COMPLEX = re.compile(
    r"\b(analy[sz]e|architecture|debug|compare|design|investigate|multi[- ]step|"
    r"optimi[sz]e|plan|reason|review|security audit|trade[- ]off|write a report)\b", re.I
)


def select_model_for_request(request: str, config: dict, client) -> str:
    default = str(config.get("model", client.model))
    fast = str(config.get("fast_model", default)).strip() or default
    reasoning = str(config.get("reasoning_model", default)).strip() or default
    text = str(request)
    complex_request = bool(_COMPLEX.search(text)) or len(text) > 650 or text.count("?") >= 3 or len(re.findall(r"\b(and|then|also)\b", text, re.I)) >= 5
    desired = reasoning if complex_request else fast
    if desired == default or desired == client.model:
        return desired
    installed = client.available_models()
    return desired if desired in installed else default
