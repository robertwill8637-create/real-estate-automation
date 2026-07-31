"""Common interface for the three county assessor adapters."""
from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import Parcel


class AssessorAdapter(ABC):
    """Search parcels by owner name. One adapter per county (spec 4.2)."""

    county: str
    verified: bool = False

    @abstractmethod
    def search_by_owner(self, owner_name: str) -> list[Parcel]:
        """Return every parcel whose owner name resembles `owner_name`.
        Fuzzy scoring happens in the caller; adapters should search broadly
        (e.g. by last name) and return candidates."""


class UnverifiedSourceError(Exception):
    """Raised when an adapter's source is still marked verified: false in
    counties.yaml and --allow-unverified was not passed. Complete Phase 0
    (scripts/verify_sources.py + docs/SOURCES.md) first."""
