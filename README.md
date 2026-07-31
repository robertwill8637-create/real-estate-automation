# OKC Metro Daily Distress Lead Watcher

Daily job that checks OSCN district-court dockets for **newly filed probate
(PB) and mortgage-foreclosure (CJ) cases** in Oklahoma, Cleveland, and
Canadian counties, enriches each with county assessor parcel data, and
appends only genuinely new rows to a Google Sheet. The operator works the
sheet by hand (Skip Genie, calls, Podio). Full brief: the build spec; Phase 0
findings: `docs/SOURCES.md`.

## Status

**Phase 0 (source verification) is PENDING — see `docs/SOURCES.md`.** The
build environment could not reach any external site (deny-by-default proxy),
so every endpoint in `config/counties.yaml` is a hypothesis marked
`verified: false`, and the runner refuses to crawl unverified sources.
The pipeline itself is complete and tested against fixtures.

### Complete Phase 0 first (operator, ~20 min, from a home/office connection)

```bash
pip install -e ".[dev]"
python scripts/verify_sources.py   # polite one-shot probes; saves fixtures/phase0/
```

Then follow the manual checklist it prints (and in `docs/SOURCES.md`):
capture the Spatialest JSON endpoint, find the Oklahoma County ArcGIS parcel
layer, read each site's terms, record findings in `docs/SOURCES.md`, fill in
the discovered endpoints in `config/counties.yaml`, and flip
`verified: true` per source. **Note:** OSCN reportedly blocks datacenter
IPs — run this (and the daily job) from a normal connection.

## Running

```bash
python -m src.run                              # all counties, both feeds
python -m src.run --county oklahoma --probate-only --dry-run   # milestone 2 slice
python -m src.run --offline                    # cache only, never hits network
```

Without `GOOGLE_SHEET_KEY` + `GOOGLE_SERVICE_ACCOUNT_FILE` env vars set,
output goes to CSVs under `out/` with the identical schema — use that for
the milestone 4 hand-checking period.

Exit codes: 0 clean, 1 finished with errors (also written to the RUN_LOG
tab), 2 refused to start (unverified sources).

## Scheduling (milestone 7)

Cron, weekday mornings at 6:30 local:

```cron
30 6 * * 1-5 cd /path/to/real-estate-automation && python -m src.run >> logs/run.log 2>&1
```

The job queries a rolling 3-day filed-date window; SQLite dedupe
(`leadwatcher.db`, key `(county, case_number, parcel_id)`) makes the overlap
free and decides what is new — never the sheet, which the operator edits
freely. The job **appends only**: it has no code path that can touch the
operator-owned `status`/`notes` columns.

## Layout

```
src/sources/oscn.py      OSCN search + case detail client/parsers
src/sources/assessor_*.py  per-county assessor adapters (one interface)
src/match.py             name normalization + match scoring (0-1 confidence)
src/filters.py           CJ -> foreclosure classification, decisions logged
src/store.py             SQLite dedupe + run log + filter-decision log
src/sheets.py            append-only Sheets writer (CSV fallback)
src/run.py               orchestration: window, per-county time budget, RUN_LOG
config/                  counties.yaml, lender_keywords.txt (tune weekly)
docs/SOURCES.md          Phase 0 findings + verification checklist
fixtures/synthetic/      hand-written test pages — replace with real captures
scripts/verify_sources.py  Phase 0 probe helper
```

## Guardrails baked in

- robots.txt honored per host (fail-closed offline); disallowed paths are
  reported, never worked around.
- One request per 2.5s per host, single-threaded, exponential backoff on
  429/5xx, honest User-Agent with contact email.
- Every response cached to `cache/`; development runs never re-hit live sites.
- Uncertain matches are flagged `NEEDS REVIEW`, never dropped; every CJ
  filter decision is logged in SQLite for weekly keyword tuning.
- This data concerns recently deceased people and families in distress:
  keep the DB and sheet access-restricted; do not redistribute.

## Tests

```bash
python -m pytest   # fixture-based, zero network
```
