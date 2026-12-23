"""Small, deterministic Devanagari-to-Roman normalization for conversational Hindi.

This is script transliteration, not translation or language-model rewriting.
Unknown Hindi words are transliterated phonetically; Latin text and punctuation
are preserved. The ASR layer itself is deliberately unchanged.
"""
from __future__ import annotations

import re
import unicodedata


_TOKEN_RE = re.compile(r"[\w\u0900-\u097f]+|\s+|[^\w\u0900-\u097f\s]", re.UNICODE)
_DEVANAGARI_START = "\u0900"
_DEVANAGARI_END = "\u097f"
_VIRAMA = "\u094d"
_NUKTA = "\u093c"

_CONSONANTS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v",
    "श": "sh", "ष": "sh", "स": "s", "ह": "h",
    "क़": "q", "ख़": "kh", "ग़": "gh", "ज़": "z",
    "ड़": "r", "ढ़": "rh", "फ़": "f", "य़": "y",
}
_INDEPENDENT_VOWELS = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u",
    "ऊ": "oo", "ऋ": "ri", "ॠ": "ri", "ऌ": "li",
    "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au",
    "ऑ": "o", "ऍ": "e",
}
_MATRAS = {
    "ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo",
    "ृ": "ri", "ॄ": "ri", "े": "e", "ै": "ai", "ो": "o",
    "ौ": "au", "ॅ": "e", "ॉ": "o",
}
# Narrow contextual spellings for VICE's tested vocabulary. Unknown words
# continue through the general phonetic transliterator.
_WORD_OVERRIDES = {
    "हैलो": "Hello", "हेलो": "Hello",
    "वाइस": "VICE", "विच": "VICE",
    "मोइन": "Moin", "मॉइन": "Moin",
    "क्या": "kya", "कर": "kar", "रहे": "rahe", "हो": "ho",
    "मेरा": "mera", "नाम": "naam", "है": "hai", "और": "aur",
    "तुम": "tum", "मेरे": "mere", "दुनिया": "duniya",
    "नमस्ते": "namaste", "अभी": "abhi",
    "पर्सनल": "personal",
    "एसिस्टेंट": "assistant", "असिस्टेंट": "assistant",
    "असिस्टन्ट": "assistant", "असिस्टेन्ट": "assistant",
}


def _is_devanagari(char: str) -> bool:
    return len(char) == 1 and _DEVANAGARI_START <= char <= _DEVANAGARI_END


def _transliterate_word(word: str) -> str:
    normalized = unicodedata.normalize("NFC", word)
    override = _WORD_OVERRIDES.get(normalized)
    if override is not None:
        return override

    output: list[str] = []
    has_inherent_vowel = False
    for index, char in enumerate(normalized):
        if char in _CONSONANTS:
            output.append(_CONSONANTS[char])
            output.append("a")
            has_inherent_vowel = True
        elif char in _INDEPENDENT_VOWELS:
            output.append(_INDEPENDENT_VOWELS[char])
            has_inherent_vowel = False
        elif char in _MATRAS:
            if has_inherent_vowel and output and output[-1] == "a":
                output[-1] = _MATRAS[char]
            else:
                output.append(_MATRAS[char])
            has_inherent_vowel = False
        elif char == _VIRAMA:
            if has_inherent_vowel and output and output[-1] == "a":
                output.pop()
            has_inherent_vowel = False
        elif char in {"ं", "ँ"}:
            output.append("m" if index == len(normalized) - 1 else "n")
            has_inherent_vowel = False
        elif char == "ः":
            output.append("h")
            has_inherent_vowel = False
        elif char in {_NUKTA, "\u200c", "\u200d"}:
            continue
        elif char == "ऽ":
            output.append("'")
            has_inherent_vowel = False
        elif char == "।":
            output.append(".")
            has_inherent_vowel = False
        else:
            output.append(char)
            has_inherent_vowel = False

    # Hindi commonly suppresses the final inherent schwa in everyday speech.
    if has_inherent_vowel and output and output[-1] == "a":
        output.pop()
    return "".join(output)


def romanize_hindi_text(text: str) -> str:
    """Romanize Devanagari tokens while preserving existing English text."""
    value = str(text or "")
    if not any(_is_devanagari(char) for char in value):
        return value

    parts = []
    for token in _TOKEN_RE.findall(value):
        if any(_is_devanagari(char) for char in token):
            parts.append(_transliterate_word(token))
        else:
            parts.append(token)
    return "".join(parts)
