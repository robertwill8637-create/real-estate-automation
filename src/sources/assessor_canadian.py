"""Canadian County assessor adapter — STUB.

The platform behind https://www.canadiancounty.org/919/Property-Search is
unknown until Phase 0 identifies it (spec 4.2 says 'verify what platform
backs it'). This stub raises UnverifiedSourceError so the pipeline reports
the gap loudly instead of writing unenriched rows that look like failures
of the matcher.

Per the build order (section 11, step 6), Canadian County is added last
anyway — after the match rate is proven on Oklahoma County.
"""
from __future__ import annotations

from ..models import Parcel
from ..net import PoliteClient
from .assessor_base import AssessorAdapter, UnverifiedSourceError


class CanadianAssessor(AssessorAdapter):
    county = "canadian"

    def __init__(self, client: PoliteClient, config: dict, allow_unverified: bool = False):
        self.client = client
        self.config = config
        self.verified = bool(config.get("verified"))
        self.allow_unverified = allow_unverified

    def search_by_owner(self, owner_name: str) -> list[Parcel]:
        raise UnverifiedSourceError(
            "canadian assessor adapter not implemented: platform unknown until "
            "Phase 0 (docs/SOURCES.md) identifies what backs the county property search"
        )
