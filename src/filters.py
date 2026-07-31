"""CJ docket foreclosure classification (spec section 6.2).

CJ is the general civil-over-$10k docket; most of it is debt collection and
tort. Layered filters:
  1. plaintiff-name keyword match (config/lender_keywords.txt)
  2. docket/description text match (FORECLOS*, MORTGAGE, ...)
Positive confirmation (case also matched a parcel) happens downstream in
run.py and raises match confidence; it is not this module's job.

Every decision is returned with its reasons so store.py can log it and the
keyword list can be tuned against real misses (weekly false-negative check).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

DOCKET_TERMS = [
    "FORECLOSURE",
    "FORECLOSE",
    "PETITION TO FORECLOSE",
    "MORTGAGE",
    "NOTE AND MORTGAGE",
]


@dataclass
class FilterDecision:
    case_number: str
    plaintiff: str
    is_foreclosure: bool
    plaintiff_hit: str | None = None  # which keyword matched, if any
    docket_hits: list[str] = field(default_factory=list)
    reason: str = ""


def load_lender_keywords(path: str | Path = "config/lender_keywords.txt") -> list[str]:
    keywords = []
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            keywords.append(line.upper())
    return keywords


def classify_cj_case(
    case_number: str,
    plaintiff: str,
    docket_text: str,
    keywords: list[str],
) -> FilterDecision:
    plaintiff_upper = plaintiff.upper()
    docket_upper = docket_text.upper()

    plaintiff_hit = next((kw for kw in keywords if kw in plaintiff_upper), None)
    docket_hits = [t for t in DOCKET_TERMS if t in docket_upper]

    # Either strong signal admits the case; requiring both would silently
    # drop foreclosures whose early docket text is sparse (clerks often file
    # just "PETITION" on day one). The sheet's NEEDS REVIEW flag and the
    # docket link make a false positive cheap; a false negative is invisible.
    is_foreclosure = bool(plaintiff_hit) or bool(docket_hits)

    if plaintiff_hit and docket_hits:
        reason = f"plaintiff keyword '{plaintiff_hit}' + docket terms {docket_hits}"
    elif plaintiff_hit:
        reason = f"plaintiff keyword '{plaintiff_hit}' only"
    elif docket_hits:
        reason = f"docket terms {docket_hits} only (plaintiff '{plaintiff}' matched no keyword)"
    else:
        reason = "no lender keyword, no foreclosure docket terms"

    return FilterDecision(
        case_number=case_number,
        plaintiff=plaintiff,
        is_foreclosure=is_foreclosure,
        plaintiff_hit=plaintiff_hit,
        docket_hits=docket_hits,
        reason=reason,
    )
