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

2. **Rank + build the review board:**
   ```bash
   python src/run.py all
   ```
   Produces `output/ranked.csv` (all listings) and `output/review.html`.

3. **Vet the houses.** Open `output/review.html` in a browser. Each card has the
   numbers plus one-click **Zillow** and **Map / Street View** links. Click
   **Keep** or **Pass** on each. When done, click **Copy Keeps** and paste the
   addresses into `output/keeps.txt` (one per line).

4. **Generate LOIs for your keeps:**
   ```bash
   python src/run.py lois
   ```
   Writes a PDF LOI per kept house into `output/lois/` and appends each offer to
   `output/tracking.csv` with status `Draft`.

5. **Email the agents.** Either attach each PDF manually, or use the Gmail
   drafting helper (below) to create review-ready drafts automatically.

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
