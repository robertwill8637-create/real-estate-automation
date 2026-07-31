"""Name normalization and person->parcel match scoring (spec section 6.1).

The join between a court case and an assessor record is a human name.
Normalize aggressively, score with a similarity ratio, and never decide
alone: everything below CONFIDENT_THRESHOLD is flagged NEEDS REVIEW, and
nothing is dropped.
"""
from __future__ import annotations

import re

from rapidfuzz import fuzz

# Above this, a match goes to the sheet without a review flag.
CONFIDENT_THRESHOLD = 0.85
# Below this, the parcel is considered unrelated and not emitted as a match
# (the case itself still produces an unmatched row upstream).
FLOOR_THRESHOLD = 0.55

_SUFFIXES = {"JR", "SR", "II", "III", "IV", "V", "MD", "DDS", "ESQ", "DECEASED"}

_ESTATE_PATTERNS = [
    # IN THE MATTER OF THE ESTATE OF JOHN Q SMITH, DECEASED
    re.compile(r"ESTATE\s+OF\s+(?P<name>.+?)(?:,?\s*(?:DECEASED|AN?\s+INCAPACITAT.*|A\s+MINOR).*)?$", re.I),
    # IN RE: SMITH, JOHN Q
    re.compile(r"IN\s+RE:?\s+(?P<name>.+)$", re.I),
]


def parse_probate_caption(style: str) -> str:
    """Pull the decedent's name out of a probate case caption. Returns the
    raw (un-normalized) name, or the original style if no wrapper matched."""
    text = style.strip()
    for pat in _ESTATE_PATTERNS:
        m = pat.search(text)
        if m:
            return m.group("name").strip(" ,.")
    return text


def normalize_name(name: str) -> str:
    """Uppercase, strip punctuation, drop suffixes and middle initials,
    convert LAST, FIRST to FIRST LAST. Output: 'FIRST [MIDDLE] LAST'."""
    text = name.upper().strip()
    # LAST, FIRST [MIDDLE] -> FIRST [MIDDLE] LAST. Only the first comma is a
    # name-order comma; later ones are suffix separators handled below.
    if "," in text:
        last, _, rest = text.partition(",")
        text = f"{rest.strip()} {last.strip()}"
    text = re.sub(r"[^A-Z0-9\s]", " ", text)
    tokens = [t for t in text.split() if t not in _SUFFIXES]
    # Drop single-letter middle initials (keep first and last token).
    if len(tokens) > 2:
        tokens = [tokens[0]] + [t for t in tokens[1:-1] if len(t) > 1] + [tokens[-1]]
    return " ".join(tokens)


def score_match(case_name: str, owner_name: str) -> float:
    """Similarity between a case party and an assessor owner, 0.0-1.0.

    token_sort_ratio handles residual ordering differences; token_set_ratio
    handles the assessor listing 'SMITH JOHN & JANE' against one spouse.
    Take the max: assessor records are messier than court captions.
    """
    a, b = normalize_name(case_name), normalize_name(owner_name)
    if not a or not b:
        return 0.0
    sort = fuzz.token_sort_ratio(a, b) / 100.0
    subset = fuzz.token_set_ratio(a, b) / 100.0
    # A pure subset match (one name contained in the other) is real signal
    # but weaker than a full match; blend rather than trusting it outright.
    return max(sort, 0.6 * subset + 0.4 * sort)


def classify_confidence(score: float) -> str:
    if score >= CONFIDENT_THRESHOLD:
        return "confident"
    if score >= FLOOR_THRESHOLD:
        return "needs_review"
    return "reject"
