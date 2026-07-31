"""End-to-end pipeline test: fixture-backed OSCN + fake assessor -> leads,
dedupe, CSV output. No network anywhere (spec section 10)."""
import time
from datetime import date

import pytest

from src import filters, run
from src.models import Parcel
from src.sheets import CsvSheetWriter
from src.sources.assessor_base import AssessorAdapter
from src.sources.oscn import OSCNClient
from src.store import Store

from .conftest import load_fixture

COUNTY_CFG = {"oscn_db": "oklahoma"}
KEYWORDS = filters.load_lender_keywords("config/lender_keywords.txt")


class FakeHttp:
    """Stands in for PoliteClient; serves fixtures by URL pattern."""

    def get(self, url, params=None):
        if "Results.aspx" in url:
            if (params or {}).get("dcct") == "PB" or "dcct=PB" in url:
                return load_fixture("oscn-pb-results.html")
            return load_fixture("oscn-cj-results.html")
        if "PB-2026-1101" in url:
            return load_fixture("oscn-pb-case.html")
        if "PB-2026-1102" in url:
            return load_fixture("oscn-pb-case.html").replace("MARGARET ANN WILLIAMSON", "ROBERT LEE TISDALE JR")
        if "CJ-2026-4501" in url:
            return load_fixture("oscn-cj-case-foreclosure.html")
        if "CJ-2026-4502" in url:
            return load_fixture("oscn-cj-case-debt.html")
        raise AssertionError(f"unexpected fetch: {url}")


class FakeAssessor(AssessorAdapter):
    county = "oklahoma"
    verified = True

    def __init__(self, parcels):
        self.parcels = parcels

    def search_by_owner(self, owner_name):
        return self.parcels


PARCELS = [
    Parcel(county="oklahoma", parcel_id="R100", owner_name="WILLIAMSON MARGARET ANN",
           property_address="123 NW 10TH ST OKC", owner_mailing_address="123 NW 10TH ST OKC",
           assessed_value=150000, year_built=1962),
    Parcel(county="oklahoma", parcel_id="R200", owner_name="PRUETT HARLAN & DANA",
           property_address="9 ELM AVE MOORE", owner_mailing_address="PO BOX 5 TULSA",
           assessed_value=220000, year_built=1988),
    Parcel(county="oklahoma", parcel_id="R300", owner_name="ZBORNAK DOROTHY",
           property_address="1 MIAMI WAY", owner_mailing_address="1 MIAMI WAY"),
]


def run_county(tmp_path, probate_only=False):
    store = Store(tmp_path / "t.db")
    oscn = OSCNClient(FakeHttp())
    counts = {"cases_seen": 0, "cases_filtered_out": 0, "matched": 0, "unmatched": 0}
    errors = []
    leads = run.process_county(
        "oklahoma", COUNTY_CFG, oscn, FakeAssessor(PARCELS), store, KEYWORDS,
        window_days=3, deadline=time.monotonic() + 60, counts=counts,
        errors=errors, probate_only=probate_only,
    )
    return leads, counts, errors, store


def test_probate_lead_enriched_and_matched(tmp_path):
    leads, counts, errors, _ = run_county(tmp_path, probate_only=True)
    assert not errors
    williamson = [l for l in leads if l.case_number == "PB-2026-1101"]
    assert len(williamson) == 1
    lead = williamson[0]
    assert lead.parcel_id == "R100"
    assert lead.match_confidence >= 0.85
    assert not lead.needs_review
    assert not lead.absentee_flag  # mailing == property


def test_unmatched_probate_still_emitted_flagged(tmp_path):
    leads, counts, _, _ = run_county(tmp_path, probate_only=True)
    tisdale = [l for l in leads if l.case_number == "PB-2026-1102"]
    assert len(tisdale) == 1  # no parcel matched but the row exists
    assert tisdale[0].parcel_id == ""
    assert tisdale[0].needs_review
    assert counts["unmatched"] >= 1


def test_foreclosure_admitted_and_debt_filtered(tmp_path):
    leads, counts, errors, store = run_county(tmp_path)
    assert not errors
    case_numbers = {l.case_number for l in leads}
    assert "CJ-2026-4501" in case_numbers
    assert "CJ-2026-4502" not in case_numbers
    assert counts["cases_filtered_out"] == 1
    # Filter decision was logged for tuning.
    rows = store.conn.execute("SELECT case_number, is_foreclosure FROM filter_decisions").fetchall()
    assert ("CJ-2026-4501", 1) in rows and ("CJ-2026-4502", 0) in rows


def test_foreclosure_lead_fields(tmp_path):
    leads, *_ = run_county(tmp_path)
    lead = next(l for l in leads if l.case_number == "CJ-2026-4501")
    assert lead.plaintiff == "MIDFIRST BANK"
    assert lead.subject_name == "PRUETT, HARLAN J"
    assert lead.co_party_name == "PRUETT, DANA M"
    assert lead.parcel_id == "R200"
    assert lead.absentee_flag  # PO BOX mailing != property address


def test_second_run_is_fully_deduped(tmp_path):
    store = Store(tmp_path / "t.db")
    oscn = OSCNClient(FakeHttp())
    args = dict(county="oklahoma", county_cfg=COUNTY_CFG, oscn=oscn,
                assessor=FakeAssessor(PARCELS), store=store, keywords=KEYWORDS,
                window_days=3)
    first = run.process_county(**args, deadline=time.monotonic() + 60,
                               counts={"cases_seen": 0, "cases_filtered_out": 0, "matched": 0, "unmatched": 0},
                               errors=[])
    assert first
    second = run.process_county(**args, deadline=time.monotonic() + 60,
                                counts={"cases_seen": 0, "cases_filtered_out": 0, "matched": 0, "unmatched": 0},
                                errors=[])
    assert second == []


def test_expired_deadline_reports_and_returns(tmp_path):
    store = Store(tmp_path / "t.db")
    oscn = OSCNClient(FakeHttp())
    errors = []
    leads = run.process_county(
        "oklahoma", COUNTY_CFG, oscn, FakeAssessor(PARCELS), store, KEYWORDS,
        window_days=3, deadline=time.monotonic() - 1,
        counts={"cases_seen": 0, "cases_filtered_out": 0, "matched": 0, "unmatched": 0},
        errors=errors,
    )
    assert leads == []
    assert any("time budget" in e for e in errors)
