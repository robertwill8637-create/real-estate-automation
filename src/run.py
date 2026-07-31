"""Daily run orchestration.

Flow per county (spec sections 6-8):
  1. OSCN search: PB (probate, take all) and CJ (civil, filter to
     foreclosure) over a rolling filed-date window.
  2. For each admitted case, fetch detail, extract the subject name.
  3. Enrich via the county assessor; score name matches; one row per parcel.
     Uncertain matches are flagged NEEDS REVIEW, never dropped. A case with
     no parcel candidates still becomes one unenriched row.
  4. SQLite dedupe on (county, case_number, parcel_id); only new keys are
     appended to the sheet.
  5. Per-county time budget: a county that blows it is skipped and reported;
     the others still deliver.

Usage:
  python -m src.run                          # full run, all configured counties
  python -m src.run --county oklahoma --probate-only --dry-run
  python -m src.run --offline                # cache/fixtures only, no network
"""
from __future__ import annotations

import argparse
import logging
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import yaml

from . import filters, match
from .models import CaseDetail, Lead, LeadType, Parcel
from .net import PoliteClient, RobotsDisallowed
from .sheets import CsvSheetWriter, make_writer, run_log_summary
from .sources.assessor_base import AssessorAdapter, UnverifiedSourceError
from .sources.assessor_canadian import CanadianAssessor
from .sources.assessor_cleveland import ClevelandAssessor
from .sources.assessor_oklahoma import OklahomaAssessor
from .sources.oscn import OSCNClient
from .store import Store

log = logging.getLogger("leadwatcher")

ADAPTERS = {
    "oklahoma": OklahomaAssessor,
    "cleveland": ClevelandAssessor,
    "canadian": CanadianAssessor,
}


def load_config(path: str | Path = "config/counties.yaml") -> dict:
    return yaml.safe_load(Path(path).read_text())


def build_lead(
    detail: CaseDetail,
    lead_type: LeadType,
    subject_name: str,
    co_party: str,
    plaintiff: str,
    parcel: Parcel | None,
    confidence: float,
    today: date,
) -> Lead:
    absentee = False
    if parcel and parcel.property_address and parcel.owner_mailing_address:
        norm = lambda s: " ".join(s.upper().split())
        absentee = norm(parcel.property_address) != norm(parcel.owner_mailing_address)
    needs_review = (parcel is None) or confidence < match.CONFIDENT_THRESHOLD
    return Lead(
        date_found=today,
        county=detail.county,
        lead_type=lead_type,
        case_number=detail.case_number,
        case_filed_date=detail.filed_date,
        case_url=detail.detail_url,
        subject_name=subject_name,
        co_party_name=co_party,
        plaintiff=plaintiff,
        parcel_id=parcel.parcel_id if parcel else "",
        property_address=parcel.property_address if parcel else "",
        owner_mailing_address=parcel.owner_mailing_address if parcel else "",
        absentee_flag=absentee,
        assessed_value=parcel.assessed_value if parcel else None,
        year_built=parcel.year_built if parcel else None,
        match_confidence=round(confidence, 2),
        needs_review=needs_review,
    )


def enrich_case(
    detail: CaseDetail,
    lead_type: LeadType,
    subject_name: str,
    co_party: str,
    plaintiff: str,
    assessor: AssessorAdapter | None,
    today: date,
) -> list[Lead]:
    """One case -> one or more leads (one per matched parcel; spec 6.1)."""
    parcels: list[Parcel] = []
    if assessor is not None and subject_name:
        try:
            candidates = assessor.search_by_owner(match.normalize_name(subject_name))
            scored = [(match.score_match(subject_name, p.owner_name), p) for p in candidates]
            parcels = [(s, p) for s, p in scored if s >= match.FLOOR_THRESHOLD]
            parcels.sort(key=lambda sp: sp[0], reverse=True)
        except UnverifiedSourceError as exc:
            log.warning("[%s] assessor unavailable: %s", detail.county, exc)
            parcels = []
        except Exception:
            log.exception("[%s] assessor lookup failed for %s", detail.county, subject_name)
            parcels = []

    if not parcels:
        return [build_lead(detail, lead_type, subject_name, co_party, plaintiff,
                           parcel=None, confidence=0.0, today=today)]
    return [
        build_lead(detail, lead_type, subject_name, co_party, plaintiff,
                   parcel=p, confidence=s, today=today)
        for s, p in parcels
    ]


def process_county(
    county: str,
    county_cfg: dict,
    oscn: OSCNClient,
    assessor: AssessorAdapter | None,
    store: Store,
    keywords: list[str],
    window_days: int,
    deadline: float,
    counts: dict,
    errors: list[str],
    probate_only: bool = False,
) -> list[Lead]:
    today = date.today()
    filed_from = today - timedelta(days=window_days)
    db = county_cfg["oscn_db"]
    new_leads: list[Lead] = []

    feeds = [("PB", LeadType.PROBATE)]
    if not probate_only:
        feeds.append(("CJ", LeadType.FORECLOSURE))

    for case_type, lead_type in feeds:
        if time.monotonic() > deadline:
            errors.append(f"{county}: time budget exceeded before {case_type} feed")
            return new_leads
        try:
            stubs = oscn.search(db, case_type, filed_from, today)
        except RobotsDisallowed as exc:
            errors.append(f"{county}/{case_type}: robots.txt disallows {exc}; skipped (do not work around)")
            continue
        except Exception as exc:
            errors.append(f"{county}/{case_type}: search failed: {exc}")
            continue

        log.info("[%s] %s feed: %d cases in window", county, case_type, len(stubs))
        counts["cases_seen"] += len(stubs)

        for stub in stubs:
            if time.monotonic() > deadline:
                errors.append(f"{county}: time budget exceeded mid-{case_type}; remaining cases deferred to next run")
                return new_leads
            # A case processed on a prior run needs no detail fetch — the
            # rolling window guarantees overlap and the DB absorbs it. The
            # authoritative per-(case, parcel) check still runs below.
            if store.case_seen(county, stub.case_number):
                continue

            try:
                detail = oscn.get_case_detail(db, stub.case_number, style_hint=stub.style)
                if detail.filed_date is None:
                    detail.filed_date = stub.filed_date
            except Exception as exc:
                errors.append(f"{county}/{stub.case_number}: detail fetch failed: {exc}")
                continue

            if lead_type is LeadType.FORECLOSURE:
                plaintiff_names = oscn.plaintiffs(detail)
                plaintiff = "; ".join(plaintiff_names)
                decision = filters.classify_cj_case(
                    stub.case_number, plaintiff or detail.style, detail.docket_text + " " + detail.style, keywords
                )
                store.log_filter_decision(county, stub.case_number, plaintiff,
                                          decision.is_foreclosure, decision.reason)
                if not decision.is_foreclosure:
                    counts["cases_filtered_out"] += 1
                    continue
                defendants = oscn.defendants(detail)
                subject = defendants[0] if defendants else ""
                co_party = defendants[1] if len(defendants) > 1 else ""
            else:
                plaintiff = ""
                subject = match.parse_probate_caption(detail.style or stub.style)
                co_party = ""

            leads = enrich_case(detail, lead_type, subject, co_party, plaintiff, assessor, today)
            for lead in leads:
                if lead.parcel_id:
                    counts["matched"] += 1
                else:
                    counts["unmatched"] += 1
                if store.is_new(county, lead.case_number, lead.parcel_id):
                    store.mark_seen(county, lead.case_number, lead.parcel_id, lead_type.value)
                    new_leads.append(lead)
    return new_leads


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OKC metro distress lead watcher")
    parser.add_argument("--county", action="append", help="limit to county (repeatable)")
    parser.add_argument("--probate-only", action="store_true", help="skip the CJ foreclosure feed")
    parser.add_argument("--dry-run", action="store_true", help="print leads, write nothing")
    parser.add_argument("--offline", action="store_true", help="serve only from cache/, no network")
    parser.add_argument("--allow-unverified", action="store_true",
                        help="run against sources still marked verified:false in counties.yaml")
    parser.add_argument("--db", default="leadwatcher.db")
    parser.add_argument("--config", default="config/counties.yaml")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = load_config(args.config)
    started = datetime.now(timezone.utc)
    t0 = time.monotonic()

    client = PoliteClient(
        user_agent=cfg["user_agent"],
        min_interval=float(cfg.get("min_seconds_between_requests", 2.5)),
        offline=args.offline,
    )
    oscn_cfg = cfg["oscn"]
    if not oscn_cfg.get("verified") and not args.allow_unverified:
        log.error(
            "OSCN source is marked verified:false — Phase 0 has not confirmed the "
            "URL structure. Run scripts/verify_sources.py from an unblocked "
            "connection, update docs/SOURCES.md and counties.yaml, or pass "
            "--allow-unverified to proceed anyway."
        )
        return 2

    oscn = OSCNClient(client, oscn_cfg["base_url"], oscn_cfg["search_path"], oscn_cfg["detail_path"])
    store = Store(args.db)
    keywords = filters.load_lender_keywords()
    writer = CsvSheetWriter("out/dry-run") if args.dry_run else make_writer()

    counties = args.county or list(cfg["counties"].keys())
    window = int(cfg.get("filed_date_window_days", 3))
    budget = float(cfg.get("county_timeout_seconds", 600))

    counts = {"cases_seen": 0, "cases_filtered_out": 0, "matched": 0, "unmatched": 0, "new_rows": 0}
    errors: list[str] = []
    run_id = store.start_run()

    all_new: dict[LeadType, list[Lead]] = {LeadType.PROBATE: [], LeadType.FORECLOSURE: []}
    for county in counties:
        county_cfg = cfg["counties"].get(county)
        if not county_cfg:
            errors.append(f"unknown county '{county}' (not in {args.config})")
            continue
        adapter_cls = ADAPTERS[county_cfg["assessor"]["adapter"]]
        assessor = adapter_cls(client, county_cfg["assessor"], allow_unverified=args.allow_unverified)
        deadline = time.monotonic() + budget
        log.info("=== %s county ===", county)
        try:
            leads = process_county(county, county_cfg, oscn, assessor, store, keywords,
                                   window, deadline, counts, errors, args.probate_only)
        except Exception as exc:
            log.exception("county %s failed", county)
            errors.append(f"{county}: {exc}")
            continue
        for lead in leads:
            all_new[lead.lead_type].append(lead)

    for lead_type, leads in all_new.items():
        if leads:
            counts["new_rows"] += writer.append_leads(lead_type.value, leads)
            for lead in leads:
                log.info("NEW %s %s %s conf=%.2f %s", lead.county, lead.case_number,
                         lead.subject_name, lead.match_confidence,
                         "NEEDS REVIEW" if lead.needs_review else "")

    counts["duration_seconds"] = round(time.monotonic() - t0, 1)
    summary = run_log_summary(started, counts, errors)
    writer.append_run_log(summary)
    store.finish_run(run_id, cases_seen=counts["cases_seen"],
                     cases_filtered_out=counts["cases_filtered_out"],
                     matched=counts["matched"], unmatched=counts["unmatched"],
                     new_rows=counts["new_rows"], errors="; ".join(errors))
    client.close()
    store.close()

    log.info("run complete: %s", summary)
    if errors:
        log.error("run finished with %d error(s): %s", len(errors), "; ".join(errors))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
