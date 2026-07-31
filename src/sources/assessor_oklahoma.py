"""Oklahoma County assessor adapter.

Preferred path (spec 4.2): a parcel FeatureServer on the county's ArcGIS Hub.
If Phase 0 finds one, set `arcgis_featureserver_query_url` and
`arcgis_field_map` in config/counties.yaml and this adapter queries it as a
plain documented REST API — no scraping. Until then the adapter refuses to
run (UnverifiedSourceError) rather than guessing at the legacy ASP site's
form parameters.

The AssessorWP5 fallback is intentionally NOT implemented until Phase 0
confirms the Hub has no parcel layer; building the scrape first would invert
the spec's priority.
"""
from __future__ import annotations

import json
import logging

from ..models import Parcel
from ..net import PoliteClient
from .assessor_base import AssessorAdapter, UnverifiedSourceError

log = logging.getLogger(__name__)


class OklahomaAssessor(AssessorAdapter):
    county = "oklahoma"

    def __init__(self, client: PoliteClient, config: dict, allow_unverified: bool = False):
        self.client = client
        self.config = config
        self.verified = bool(config.get("verified"))
        self.allow_unverified = allow_unverified
        self.query_url = config.get("arcgis_featureserver_query_url")
        self.field_map = config.get("arcgis_field_map") or {}

    def search_by_owner(self, owner_name: str) -> list[Parcel]:
        if not self.verified and not self.allow_unverified:
            raise UnverifiedSourceError(
                "oklahoma assessor source not verified (Phase 0 pending); "
                "run scripts/verify_sources.py and update config/counties.yaml"
            )
        if not self.query_url:
            raise UnverifiedSourceError(
                "no ArcGIS FeatureServer query URL configured for Oklahoma County; "
                "find the parcel layer on the ArcGIS Hub during Phase 0"
            )
        owner_field = self.field_map.get("owner_name")
        if not owner_field:
            raise UnverifiedSourceError("arcgis_field_map.owner_name not configured")

        # Search by last name for breadth; caller scores the candidates.
        last = owner_name.split()[-1].replace("'", "''") if owner_name.split() else ""
        params = {
            "where": f"UPPER({owner_field}) LIKE '%{last.upper()}%'",
            "outFields": "*",
            "f": "json",
            "resultRecordCount": 200,
        }
        body = self.client.get(self.query_url, params=params)
        data = json.loads(body)
        parcels = []
        for feat in data.get("features", []):
            attrs = feat.get("attributes", {})
            parcels.append(self._to_parcel(attrs))
        return parcels

    def _to_parcel(self, attrs: dict) -> Parcel:
        fm = self.field_map

        def get(key: str, default=""):
            field = fm.get(key)
            return attrs.get(field, default) if field else default

        def get_int(key: str):
            val = get(key, None)
            try:
                return int(float(val)) if val not in (None, "") else None
            except (TypeError, ValueError):
                return None

        return Parcel(
            county=self.county,
            parcel_id=str(get("parcel_id")),
            owner_name=str(get("owner_name")),
            property_address=str(get("property_address")),
            owner_mailing_address=str(get("mailing_address")),
            assessed_value=get_int("assessed_value"),
            year_built=get_int("year_built"),
        )
