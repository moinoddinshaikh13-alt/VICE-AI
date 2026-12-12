"""Convert assistant text into readable conversational speech without changing chat text."""
from __future__ import annotations
import re
import unicodedata


def prepare_speech_text(value: str) -> str:
    """Normalize common rich-text content for TTS while preserving spoken meaning."""
    text = str(value or "").strip()
    if not text:
        return ""
    text = re.sub(r"```[^\n]*\n[\s\S]*?```", " Code example is shown in the chat. ", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\((?:https?://)[^)]+\)", r"\1", text)
    text = re.sub(r"https?://\S+", " link shown in the chat ", text)
    text = re.sub(r"(?<=\d)\s*%", " percent", text)
    # Speak arithmetic operators before Markdown cleanup can interpret * as emphasis.
    text = re.sub(r"(?<=\d)\s*\*\s*(?=\d)", " times ", text)
    text = re.sub(r"(?<=\d)\s*\+\s*(?=\d)", " plus ", text)
    text = re.sub(r"(?<=\d)\s*[-−]\s*(?=\d)", " minus ", text)
    text = re.sub(r"(?<=\d)\s*/\s*(?=\d)", " divided by ", text)
    text = text.replace("＋", " plus ").replace("−", " minus ")
    for symbol, spoken in (("₹", " rupees "), ("$", " dollars "), ("€", " euros "), ("£", " pounds "),
                           ("&", " and "), ("≥", " greater than or equal to "), ("≤", " less than or equal to "),
                           ("≠", " not equal to "), ("≈", " approximately "), ("→", " then "),
                           ("⇒", " therefore "), ("×", " times "), ("÷", " divided by "), ("=", " equals ")):
        text = text.replace(symbol, spoken)
    text = text.replace("—", ", ").replace("–", " to ").replace("…", ". ")
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.M)
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"(?<!\*)\*(.*?)\*(?!\*)", r"\1", text)
    text = re.sub(r"(?<!_)_(.*?)_(?!_)", r"\1", text)
    cleaned = []
    for char in text:
        category = unicodedata.category(char)
        if category in {"So", "Sk"} or char in {"\ufe0f", "\u200d"}:
            continue
        if category == "Cc" and char not in "\n\t":
            continue
        cleaned.append(char)
    text = "".join(cleaned)
    text = re.sub(r"(?m)^\s*[-*•]+\s*", "", text)
    # SAPI voices can literally announce question/exclamation punctuation in some configurations.
    # Use sentence boundaries and intonation rather than speaking those glyphs.
    text = text.replace("?", ".").replace("!", ".")
    text = re.sub(r"\s*([,.;:])\s*", r"\1 ", text)
    text = re.sub(r"[^\w\s,.;:%'-]", " ", text, flags=re.UNICODE)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{2,}", ". ", text)
    text = re.sub(r"\s*\n\s*", ". ", text)
    text = re.sub(r"(?:\.\s*){2,}", ". ", text)
    result = text.strip(" .")
    return result + ("." if result else "")
