# Real Estate Automation — On-Market LOI Pipeline

Automates the daily grind of making on-market offers: take a **Propwire CSV
export**, rank it by seller motivation, let you **visually vet each house**, then
generate a **Letter of Intent PDF** per approved property and draft an email to
the listing agent. Target: **5 offers a day** with a human approving each one.

```
Propwire export  ->  rank  ->  REVIEW BOARD (you Keep/Pass)  ->  LOI PDFs  ->  Gmail drafts  ->  you send  ->  tracking log
```

## The offer formula

Suggested offer = **71% of list price**, rounded to the nearest $500 (configurable
in `config.json`). Only listings with status **ACTIVE** are used — anything
`Pending` / under contract / blank is skipped automatically, so you never offer on
a house that's already spoken for.

## Setup

```bash
cp config.example.json config.json      # your buyer info + terms already filled in
```

`config.json` holds your standard terms (edit anytime):

| Field | Value |
|-------|-------|
| Buyer entity | Felix Investments LLC |
| Phone / email | 405-570-3398 / homes@felixinvestments.net |
| Offer | 71% of list price |
| Earnest money | $500 |
| Closing | 25 days |
| Inspection period | 7 days |
| Financing | Cash |
| LOI expiration | 2 days |

The core pipeline (rank, board, LOI PDFs) uses **only the Python standard
library** — nothing to install. Gmail drafting is optional (see below).

## Daily use

1. **Export** today's on-market list from Propwire and drop the CSV(s) into
   `data/exports/`. Multiple files are combined and deduped by address.

2. **Rank, build the board, and write the pick sheet:**
   ```bash
   python src/run.py all
   ```
   Produces `output/ranked.csv`, `output/review.html`, and `output/picks.csv`.

3. **Pick your houses on Zillow** — use *either* method (both feed step 4):

   **A) Pick sheet (go down a list).** Open `output/picks.csv` in Excel or Google
   Sheets. Every row has a **Zillow link**. Click through them, and put `Y` in the
   **OFFER?** column for the ones you want. Edit **YourOffer** if you want a price
   other than the 71% default. Save. *(Re-running the pipeline keeps your marks.)*

   **B) Review board (visual cards).** Open `output/review.html`, click **Keep**
   or **Pass** on each card (adjust price with ±$5k), then **Copy Keeps** and
   paste into `output/keeps.txt`.

4. **Generate LOIs for your picks:**
   ```bash
   python src/run.py lois
   ```
   Reads your picks (from `picks.csv` and/or `keeps.txt`), pulls the agent email
   and details it already has, writes a PDF LOI per house into `output/lois/`, and
   logs each offer to `output/tracking.csv` with status `Draft`.

5. **Email the agents.** Either attach each PDF manually, or use the Gmail
   drafting helper (below) to create review-ready drafts automatically.

Why this works: **the system already holds the agent email, list price, and your
71% offer for every house in the pull.** Zillow is just your eyes — the only thing
that travels back from your review is *which addresses you picked*.

## Tracking

`output/tracking.csv` is your offer log — every LOI with date, property, agent,
offer price, and a **Status** column. Update it as replies come in:

```
Draft -> Sent -> Pending -> Countered / Accepted / Rejected / No-response
```

That's your dashboard for "did I hit 5 today?" and "what's owed a follow-up?"

## Optional: Gmail drafts

`src/email_drafts.py` creates a **Gmail draft** per offer (not auto-send — you
review each before sending). One-time setup:

```bash
pip install google-api-python-client google-auth-httplib2 google-auth-oauthlib
# Google Cloud Console: enable Gmail API, create a Desktop OAuth client,
# download credentials.json into the project root.
python src/email_drafts.py     # first run authorizes in your browser
```

## Files

| Path | Purpose |
|------|---------|
| `src/rank.py` | Ingest exports, dedupe, filter ACTIVE, score motivation, rank |
| `src/board.py` | Build the visual Keep/Pass review board |
| `src/loi.py` | Render a Letter of Intent PDF from a property + your terms |
| `src/pdfgen.py` | Tiny dependency-free PDF writer |
| `src/run.py` | Orchestrator (`rank` / `board` / `lois` / `all`) |
| `src/email_drafts.py` | Optional Gmail draft creation |
| `config.example.json` | Buyer info, offer formula, standard terms |
| `templates/board_template.html` | Review-board UI |

## Notes & guardrails

- **Estimated value is an automated AVM.** Big "under value" spreads on cheap,
  old houses usually mean the house needs heavy work, not free equity. The review
  board exists so you eyeball condition before offering.
- **A CSV export is a snapshot.** Re-export fresh each day so pending listings
  stay out of the pipeline.
- **Agent emails / owner data are PII** — `data/exports/` and all generated
  output are gitignored so they don't get committed.
