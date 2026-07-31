"""Cleveland County assessor adapter (Spatialest app).

Spatialest property apps are JS front-ends over a JSON search API. Phase 0
must capture the real endpoint and response shape from the devtools network
tab (spec 4.2); record the endpoint as `json_search_url` in
config/counties.yaml and a real sample in fixtures/. Until then the adapter
refuses to run rather than driving the UI blind.

The response-shape assumptions below (a `results`/`properties` list with
owner/address/parcel keys) are a placeholder to be corrected against the
real fixture during Phase 0.
"""
from __future__ import annotations

import json
import logging

from ..models import Parcel
from ..net import PoliteClient
from .assessor_base import AssessorAdapter, UnverifiedSourceError

log = logging.getLogger(__name__)


class ClevelandAssessor(AssessorAdapter):
    county = "cleveland"

    def __init__(self, client: PoliteClient, config: dict, allow_unverified: bool = False):
        self.client = client
        self.config = config
        self.verified = bool(config.get("verified"))
        self.allow_unverified = allow_unverified
        self.search_url = config.get("json_search_url")

    def search_by_owner(self, owner_name: str) -> list[Parcel]:
        if not self.verified and not self.allow_unverified:
            raise UnverifiedSourceError(
                "cleveland assessor source not verified (Phase 0 pending); "
                "capture the Spatialest JSON endpoint and update config/counties.yaml"
            )
        if not self.search_url:
            raise UnverifiedSourceError("no Spatialest JSON search URL configured for Cleveland County")

        last = owner_name.split()[-1] if owner_name.split() else owner_name
        body = self.client.get(self.search_url, params={"term": last, "type": "owner"})
        data = json.loads(body)
        records = data.get("results") or data.get("properties") or []
        return [self._to_parcel(rec) for rec in records]

    def _to_parcel(self, rec: dict) -> Parcel:
        def first(*keys, default=""):
            for k in keys:
                if rec.get(k) not in (None, ""):
                    return rec[k]
            return default

        assessed = first("assessed_value", "assessedValue", "total_value", default=None)
        year = first("year_built", "yearBuilt", default=None)
        return Parcel(
            county=self.county,
            parcel_id=str(first("parcel_id", "parcelId", "account", "id")),
            owner_name=str(first("owner", "owner_name", "ownerName")),
            property_address=str(first("address", "property_address", "situs")),
            owner_mailing_address=str(first("mailing_address", "mailingAddress", "mail_address")),
            assessed_value=int(assessed) if assessed not in (None, "") else None,
            year_built=int(year) if year not in (None, "") else None,
        )
