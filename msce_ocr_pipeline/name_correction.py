"""OCR text correction helpers tuned for Indian (Marathi/English) names.

Tesseract's error modes on scanned Devanagari-adjacent English transliterations
are fairly consistent. This module encodes the common ones as a rule-based
pass, then optionally fuzzy-matches against a reference name/school list
(e.g. a known school roster, or the set of names already parsed from other
pages of the same document) to catch what the rules miss.
"""

from __future__ import annotations

import re

from rapidfuzz import fuzz, process

# Character-level substitutions for glyphs Tesseract routinely confuses in
# scanned tabular ledgers -- most stem from serif/dot-matrix print artifacts
# rather than genuine ambiguity, so they're safe to apply unconditionally
# within alphabetic name tokens.
CHAR_SUBSTITUTIONS: dict[str, str] = {
    "0": "O",   # zero misread inside a name token (never a real digit there)
    "1": "I",
    "5": "S",
    "8": "B",
    "|": "I",
    "vv": "w",
    "rn": "m",  # classic "rn" -> "m" merge in low-DPI scans
}

# Common OCR word-level slips for frequent Indian name particles/tokens.
WORD_CORRECTIONS: dict[str, str] = {
    "Kum ari": "Kumari",
    "Kum an": "Kumar",
    "Chandr a": "Chandra",
    "Vidyaiaya": "Vidyalaya",
    "Vidyalava": "Vidyalaya",
    "Vidyala5a": "Vidyalaya",
    "Havell": "Haveli",
    "Havel1": "Haveli",
    "Havell1": "Haveli",
}


def apply_char_substitutions(token: str) -> str:
    """Apply digit/glyph substitutions only within alphabetic name tokens.

    Guarded to alphabetic-looking tokens so numeric columns (marks, seat
    numbers, ranks) are never touched by this pass.
    """
    if not re.search(r"[A-Za-z]", token):
        return token
    corrected = token
    for bad, good in CHAR_SUBSTITUTIONS.items():
        corrected = corrected.replace(bad, good)
    return corrected


def apply_word_corrections(text: str) -> str:
    corrected = text
    for bad, good in WORD_CORRECTIONS.items():
        corrected = re.sub(re.escape(bad), good, corrected, flags=re.IGNORECASE)
    return corrected


def clean_ocr_text(raw: str) -> str:
    """Full rule-based correction pass for a single OCR'd field or line."""
    text = apply_word_corrections(raw)
    tokens = text.split()
    tokens = [apply_char_substitutions(t) for t in tokens]
    return " ".join(tokens)


def fuzzy_match_name(
    candidate: str, reference_names: list[str], score_cutoff: float = 80.0
) -> str | None:
    """Fuzzy-match a noisy OCR'd name against a known reference list.

    `reference_names` might come from a school's admission register, a
    prior year's merit list, or simply the deduplicated set of names seen
    across all pages of the same document (typos rarely repeat identically).
    Returns the best match above `score_cutoff`, else None.
    """
    if not reference_names:
        return None
    match = process.extractOne(
        candidate, reference_names, scorer=fuzz.token_sort_ratio, score_cutoff=score_cutoff
    )
    return match[0] if match else None


def fuzzy_contains(haystack: str, needle: str, threshold: float = 75.0) -> bool:
    """Fuzzy 'contains' check for filtering (e.g. school-name matching).

    Plain substring matching fails when OCR drops/merges a character in
    "Mahatma Gandhi" (e.g. "Mahatrna Gandhi", "Mahatma Gandhl"). Partial
    ratio tolerates that without requiring an exact substring.
    """
    return fuzz.partial_ratio(haystack.lower(), needle.lower()) >= threshold
