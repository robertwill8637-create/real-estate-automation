#!/usr/bin/env python3
"""Phase 0 source verification helper (spec section 5).

Run this from a NORMAL connection (home/office — not a datacenter/VPN; OSCN
and county sites commonly block those). It:

  1. Fetches robots.txt for every host and reports what is allowed.
  2. Hits each hypothesized endpoint ONCE, politely, and reports what came
     back (status, size, whether it looks like a search form / results /
     JSON).
  3. Saves every raw response under fixtures/phase0/ so scraper development
     never re-hits the live sites.
  4. Prints a findings checklist to paste into docs/SOURCES.md.

It makes at most ~12 requests total, ~3 seconds apart. It does NOT crawl.

What it cannot automate (do these by hand in a browser, spec section 5):
  - Cleveland Spatialest: open devtools -> Network -> XHR, run one owner
    search, and record the JSON endpoint + a sample response.
  - Oklahoma ArcGIS Hub: browse the hub for a parcel layer and record the
    FeatureServer query URL and its field names.
  - Read each site's terms-of-use page.
  - Eyeball daily PB/CJ volumes by running one manual OSCN search per county.

Usage:  python scripts/verify_sources.py [--yesterday MM/DD/YYYY]
"""
from __future__ import annotations

import argparse
import sys
import time
import urllib.robotparser
from datetime import date, timedelta
from pathlib import Path

import httpx

UA = "FelixHomeBuyers-LeadWatcher/0.1 (+contact: robertwill8637@icloud.com)"
FIXTURES = Path("fixtures/phase0")
PAUSE = 3.0

OSCN = "https://www.oscn.net"
COUNTIES = ["oklahoma", "cleveland", "canadian"]

OTHER_TARGETS = [
    ("oklahoma-arcgis-hub", "https://ok-county-gis-hub-ok-co.hub.arcgis.com/"),
    ("oklahoma-assessorwp5", "https://docs.oklahomacounty.org/AssessorWP5/DefaultSearch.asp"),
    ("cleveland-spatialest", "https://property.spatialest.com/ok/cleveland/"),
    ("canadian-property-search", "https://www.canadiancounty.org/919/Property-Search"),
]


def sniff(body: str) -> str:
    lowered = body[:6000].lower()
    hints = []
    if lowered.lstrip().startswith("{") or lowered.lstrip().startswith("["):
        hints.append("JSON")
    if "<form" in lowered:
        hints.append("has <form>")
    if "getcaseinformation" in lowered:
        hints.append("OSCN results links present")
    if "featureserver" in lowered or "arcgis" in lowered:
        hints.append("mentions ArcGIS")
    if "captcha" in lowered or "cloudflare" in lowered or "just a moment" in lowered:
        hints.append("BOT-BLOCK SUSPECTED")
    if "<noscript" in lowered and "enable javascript" in lowered:
        hints.append("JS-required")
    return ", ".join(hints) or "plain HTML"


def main() -> int:
    parser = argparse.ArgumentParser()
    default_day = (date.today() - timedelta(days=1)).strftime("%m/%d/%Y")
    parser.add_argument("--yesterday", default=default_day,
                        help="filed date to search (default: yesterday)")
    args = parser.parse_args()

    FIXTURES.mkdir(parents=True, exist_ok=True)
    client = httpx.Client(headers={"User-Agent": UA}, timeout=30, follow_redirects=True)
    findings: list[str] = []

    def fetch(name: str, url: str) -> None:
        host = httpx.URL(url).host
        rp = urllib.robotparser.RobotFileParser()
        robots_url = f"https://{host}/robots.txt"
        try:
            r = client.get(robots_url)
            rp.parse(r.text.splitlines() if r.status_code == 200 else [])
            (FIXTURES / f"robots-{host}.txt").write_text(r.text if r.status_code == 200 else f"(HTTP {r.status_code})")
        except Exception as exc:
            findings.append(f"- **{name}**: robots.txt fetch failed ({exc}) — investigate before crawling")
            return
        time.sleep(PAUSE)
        if not rp.can_fetch(UA, url):
            findings.append(f"- **{name}**: robots.txt DISALLOWS {url} — do not automate; note and move on")
            return
        try:
            r = client.get(url)
        except Exception as exc:
            findings.append(f"- **{name}**: fetch failed ({exc})")
            return
        out = FIXTURES / f"{name}.html"
        out.write_text(r.text)
        findings.append(f"- **{name}**: HTTP {r.status_code}, {len(r.text)} bytes, {sniff(r.text)} -> saved {out}")
        time.sleep(PAUSE)

    day = args.yesterday
    for county in COUNTIES:
        url = (f"{OSCN}/dockets/Results.aspx?db={county}&dcct=PB"
               f"&FiledDateL={day}&FiledDateH={day}")
        fetch(f"oscn-{county}-pb-results", url)
    # One CJ search (Oklahoma) is enough to validate the parameter set.
    fetch("oscn-oklahoma-cj-results",
          f"{OSCN}/dockets/Results.aspx?db=oklahoma&dcct=CJ&FiledDateL={day}&FiledDateH={day}")

    for name, url in OTHER_TARGETS:
        fetch(name, url)

    print("\n===== PASTE INTO docs/SOURCES.md =====\n")
    print(f"Phase 0 probe run {date.today().isoformat()}, searched filed date {day}:\n")
    for f in findings:
        print(f)
    print("\nRemaining manual steps (browser + devtools):")
    print("  1. If an OSCN results fixture has result links: open one case, save the")
    print("     detail page HTML to fixtures/phase0/, and note daily PB/CJ counts.")
    print("  2. Cleveland Spatialest: capture the XHR JSON search endpoint + sample.")
    print("  3. Oklahoma ArcGIS Hub: find the parcel FeatureServer query URL + fields.")
    print("  4. Read each site's terms of use; record verdicts in SOURCES.md.")
    print("  5. Flip `verified: true` per source in config/counties.yaml ONLY after")
    print("     the above is recorded.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
