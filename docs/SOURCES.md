# Phase 0 — Source Verification Findings

> Spec section 5 requires every source below to be manually confirmed before
> its scraper is trusted. **Status: BLOCKED IN THE BUILD ENVIRONMENT, PENDING
> OPERATOR RUN.** Nothing here is verified yet, and the pipeline enforces
> that: every source in `config/counties.yaml` is marked `verified: false`,
> and `python -m src.run` refuses to hit an unverified source unless
> `--allow-unverified` is passed explicitly.

## Why Phase 0 could not be completed during the build

The build ran in a sandboxed cloud environment whose outbound network policy
is deny-by-default (only package registries are reachable). Every probe of
the sources below — OSCN, the ArcGIS Hub, Spatialest, county sites, even
`example.com` — was rejected at the proxy with HTTP 403 before reaching the
target. **These 403s are the sandbox, not the sites.** No conclusion can be
drawn about whether the sites allow automated access, and per the spec's own
guardrail ("do not route around a block"), no workaround was attempted.

Separate caveat for later: OSCN is widely reported to reject requests from
datacenter/cloud IP ranges. Verification (and eventually the daily run)
should happen from a normal residential/office connection.

## How to complete Phase 0 (operator, ~20 minutes)

1. From a normal connection: `python scripts/verify_sources.py`
   It fetches robots.txt for every host, hits each hypothesized endpoint
   once (~3s apart, no crawling), saves raw responses to `fixtures/phase0/`,
   and prints findings formatted for this file.
2. Do the four manual browser steps the script prints (OSCN case detail
   sample, Spatialest XHR endpoint, ArcGIS parcel layer, terms-of-use
   review).
3. Paste results into the per-source sections below, fill in the discovered
   endpoints/field names in `config/counties.yaml`, and flip
   `verified: true` per source.
4. Replace the synthetic fixtures in `fixtures/synthetic/` with real
   captures and re-run `pytest` — parser tests are designed to be pointed at
   real fixtures.

## Checklist per source (spec section 5)

For each source record: (1) does the search work + exact parameters,
(2) JSON endpoint behind it?, (3) real response sample saved to fixtures/,
(4) robots.txt + terms-of-use verdict, (5) rough PB/CJ cases per day.

---

## 1. OSCN — Oklahoma County (PB + CJ)      — status: UNVERIFIED
Hypothesis: `https://www.oscn.net/dockets/Results.aspx?db=oklahoma&dcct=PB&FiledDateL=MM/DD/YYYY&FiledDateH=MM/DD/YYYY`
- [ ] Search works, exact params confirmed
- [ ] JSON endpoint? (unlikely; expect server-rendered HTML)
- [ ] Sample saved: `fixtures/phase0/oscn-oklahoma-pb-results.html`, one case detail page
- [ ] robots.txt / terms verdict
- [ ] Daily volume: PB ≈ ?, CJ ≈ ?

## 2. OSCN — Cleveland County               — status: UNVERIFIED
Same as above with `db=cleveland`.
- [ ] All five checklist items

## 3. OSCN — Canadian County                — status: UNVERIFIED
Same as above with `db=canadian`. Confirm Canadian County is actually served
by OSCN and not on-demand-only (some smaller counties use OCIS/ODCR instead).
- [ ] All five checklist items

## 4. Oklahoma County assessor              — status: UNVERIFIED
Check first: ArcGIS Hub `https://ok-county-gis-hub-ok-co.hub.arcgis.com/` —
look for a parcel layer; record the FeatureServer query URL and field names
into `counties.yaml` (`arcgis_featureserver_query_url`, `arcgis_field_map`).
Fallback: `https://docs.oklahomacounty.org/AssessorWP5/DefaultSearch.asp`
(form-post scrape — only if the Hub has no parcel layer).
- [ ] Parcel FeatureServer found? URL + fields recorded
- [ ] Sample GeoJSON/JSON saved to fixtures/
- [ ] robots.txt / terms verdict

## 5. Cleveland County assessor (Spatialest) — status: UNVERIFIED
`https://property.spatialest.com/ok/cleveland/` — JS app. Capture the XHR
JSON search endpoint from devtools and record it as `json_search_url` in
`counties.yaml`; the adapter's response-shape mapping in
`src/sources/assessor_cleveland.py` must then be corrected against the real
sample.
- [ ] JSON endpoint captured + sample saved
- [ ] robots.txt / terms verdict

## 6. Canadian County assessor              — status: UNVERIFIED, ADAPTER STUBBED
`https://www.canadiancounty.org/919/Property-Search` — identify the backing
platform first. The adapter is a stub that reports itself loudly rather than
guessing.
- [ ] Platform identified
- [ ] Endpoint + sample recorded

## Backstop sources (build later, if at all — spec 4.3)
Not probed. Revisit only if OSCN is unusable:
- Cleveland sheriff sale PDF: https://www.ccso-ok.us/150/Sheriff-Sale
- Oklahoma County sheriff sales: https://www.bid4assets.com/OKCSheriff
- okcountyrecords.com lis pendens (paid, ~$12/mo)

## Fixture provenance

`fixtures/synthetic/` contains **hand-written sample pages that imitate the
expected OSCN structure** so the parsers and pipeline are testable at all.
They are clearly named `synthetic-*` and must be replaced with real captures
before any output is trusted. `fixtures/phase0/` is reserved for real
captures from `verify_sources.py`.
