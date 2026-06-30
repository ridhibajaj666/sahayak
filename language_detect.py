"""
Unicode range-based script detection for Indic languages.

Maps characters to their script and determines the dominant language
in a given text sample.
"""
from __future__ import annotations

import re
from collections import Counter

# Unicode ranges for Indic scripts
SCRIPT_RANGES: list[tuple[int, int, str, str]] = [
    # (start, end, script_name, tesseract_lang_code)
    (0x0900, 0x097F, "Devanagari", "hin"),
    (0x0980, 0x09FF, "Bengali", "ben"),
    (0x0A00, 0x0A7F, "Gurmukhi", "pan"),
    (0x0A80, 0x0AFF, "Gujarati", "guj"),
    (0x0B00, 0x0B7F, "Odia", "ori"),
    (0x0B80, 0x0BFF, "Tamil", "tam"),
    (0x0C00, 0x0C7F, "Telugu", "tel"),
    (0x0C80, 0x0CFF, "Kannada", "kan"),
    (0x0D00, 0x0D7F, "Malayalam", "mal"),
]


def _classify_char(ch: str) -> str | None:
    """Return the Tesseract language code for a single character, or None."""
    code_point = ord(ch)

    # Check Indic ranges
    for start, end, _name, lang_code in SCRIPT_RANGES:
        if start <= code_point <= end:
            return lang_code

    # Latin letters
    if ch.isalpha() and code_point < 0x0250:
        return "eng"

    return None


def detect_script(text: str) -> str:
    """
    Detect the dominant script in *text* and return a Tesseract language code.

    Returns ``'hin'`` as the default if no Indic script is detected.
    """
    if not text or not text.strip():
        return "hin"

    counts: Counter[str] = Counter()
    for ch in text:
        lang = _classify_char(ch)
        if lang is not None:
            counts[lang] += 1

    if not counts:
        return "hin"

    # Return the language with the highest character count
    dominant = counts.most_common(1)[0][0]
    return dominant


def get_dominant_script(text: str) -> tuple[str, dict[str, float]]:
    """
    Analyse *text* and return ``(dominant_lang_code, percentages_dict)``.

    ``percentages_dict`` maps each detected language code to the percentage
    of classified characters belonging to that script.
    """
    if not text or not text.strip():
        return "hin", {"hin": 100.0}

    counts: Counter[str] = Counter()
    for ch in text:
        lang = _classify_char(ch)
        if lang is not None:
            counts[lang] += 1

    total = sum(counts.values()) or 1
    percentages = {lang: round(cnt / total * 100, 2) for lang, cnt in counts.items()}
    dominant = counts.most_common(1)[0][0] if counts else "hin"
    return dominant, percentages
