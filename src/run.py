"""Daily driver for the on-market LOI workflow.

Usage:
  python src/run.py rank      # ingest exports, rank, write output/ranked.csv
  python src/run.py board     # build output/review.html to vet houses
  python src/run.py picks     # (re)write output/picks.csv - the go-down-the-list pick sheet
  python src/run.py lois      # generate LOI PDFs for your picks
  python src/run.py all       # rank + board + picks sheet

Two ways to pick which houses get offers (use whichever you like - both feed 'lois'):

  A) PICK SHEET (go down a list on Zillow):
     Open output/picks.csv in Excel/Google Sheets. Every row has a Zillow link.
     Click through, put 'Y' in the OFFER? column for the ones you want (edit the
     YourOffer price if you like). Save. Then run `python src/run.py lois`.

  B) REVIEW BOARD (visual cards):
     Open output/review.html, Keep/Pass each house, click "Copy Keeps", paste into
     output/keeps.txt. Then run `python src/run.py lois`.

Full flow:
  1. Drop today's Propwire CSV export(s) into data/exports/
  2. `python src/run.py all`
  3. Pick your houses (A or B above)
  4. `python src/run.py lois`  -> PDF LOI per picked house + logged to tracking.csv
  5. Email the agents (manually, or see src/email_drafts.py)
"""
import os, re, sys, csv, datetime
from rank import rank, load_config, ROOT, OUT
from board import build_board
from loi import make_loi

KEEPS = os.path.join(OUT, "keeps.txt")
PICKS = os.path.join(OUT, "picks.csv")
LOI_DIR = os.path.join(OUT, "lois")
TRACKING = os.path.join(OUT, "tracking.csv")
YES = {"y", "yes", "x", "1", "true", "✓", "offer"}


def _slug(p):
    return (p["addr"].replace(" ", "_").replace("/", "-") + "_" + p["zip"])


def parse_keeps():
    """Read output/keeps.txt. Each line is an address, optionally followed by a
    '| $offer |' override from the review board's price adjuster. Returns a list
    of (ADDRESS_UPPER, override_offer_or_None)."""
    if not os.path.exists(KEEPS):
        return None
    entries = []
    for line in open(KEEPS):
        line = line.strip()
        if not line:
            continue
        parts = line.split("|")
        addr = parts[0].strip().upper()
        override = None
        if len(parts) > 1:
            digits = re.sub(r"[^\d]", "", parts[1])
            if digits:
                override = int(digits)
        entries.append((addr, override))
    return entries


def write_picks_sheet(props, force=False):
    """Write output/picks.csv - the go-down-the-list pick sheet with a Zillow link
    on every row and an OFFER? column to mark. Won't clobber your marks unless
    force=True (only rows with no existing pick data are ever lost)."""
    if os.path.exists(PICKS) and not force:
        return PICKS  # keep the user's in-progress marks
    with open(PICKS, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["OFFER? (Y)", "YourOffer", "Rank", "Score", "Address", "City",
                    "Zip", "List", "DOM", "Beds", "Baths", "SqFt", "Year",
                    "Agent", "AgentEmail", "AgentPhone", "Zillow"])
        for i, p in enumerate(props, 1):
            w.writerow(["", p["offer"], i, p["score"], p["addr"], p["city"], p["zip"],
                        p["lp"], p["dom"] if p["dom"] is not None else "", p["beds"],
                        p["baths"], p["sqft"] or "", p["yr"], p["agent"], p["email"],
                        p["phone"], p["zillow"]])
    return PICKS


def picks_from_sheet():
    """Read output/picks.csv; return list of (ADDRESS_UPPER, override_offer_or_None)
    for rows where the OFFER? column is marked."""
    if not os.path.exists(PICKS):
        return []
    out = []
    with open(PICKS, newline="") as f:
        for r in csv.DictReader(f):
            flag = (r.get("OFFER? (Y)") or "").strip().lower()
            if flag in YES:
                addr = (r.get("Address") or "").strip().upper()
                digits = re.sub(r"[^\d]", "", r.get("YourOffer") or "")
                out.append((addr, int(digits) if digits else None))
    return out


def buyer_cfg(cfg):
    b, t = cfg["buyer"], cfg["terms"]
    return {
        "entity": b["entity"], "phone": b["phone"], "email": b["email"],
        "date": datetime.date.today().strftime("%B %-d, %Y"),
        "emd": t["emd"], "closing_days": t["closing_days"],
        "inspection_days": t["inspection_days"], "expire_days": t["expire_days"],
    }


def append_tracking(rows):
    new = not os.path.exists(TRACKING)
    with open(TRACKING, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["DateSent", "Address", "City", "Zip", "ListPrice", "Offer",
                        "Agent", "AgentEmail", "AgentPhone", "LOIFile", "Status"])
        for p in rows:
            w.writerow([datetime.date.today().isoformat(), p["addr"], p["city"],
                        p["zip"], p["lp"], p["offer"], p["agent"], p["email"],
                        p["phone"], _slug(p) + ".pdf", "Draft"])


def gather_picks():
    """Collect picks from BOTH the pick sheet (picks.csv) and the board (keeps.txt).
    Returns a list of (KEY_STRING, override_offer_or_None); a prop matches when its
    address appears in KEY_STRING."""
    picks = list(picks_from_sheet())          # OFFER?=Y rows in picks.csv
    picks += (parse_keeps() or [])            # addresses from the board's Copy Keeps
    return picks


def generate_lois(props, cfg):
    picks = gather_picks()
    if not picks:
        raise SystemExit(
            "No picks found. Choose houses first, either:\n"
            "  A) mark 'Y' in the OFFER? column of output/picks.csv, or\n"
            "  B) Keep houses on the board and paste them into output/keeps.txt,\n"
            "then run: python src/run.py lois"
        )
    os.makedirs(LOI_DIR, exist_ok=True)
    bcfg = buyer_cfg(cfg)
    made, seen = [], set()
    for p in props:
        pa = p["addr"].upper()
        match = next(((k, o) for (k, o) in picks if pa in k), None)
        if match is None or pa in seen:
            continue
        seen.add(pa)
        _, override = match
        baseline = p["offer"]
        if override:                       # price you set on the sheet or board
            p["offer"] = override
        prop = {"address": p["addr"].title(), "city": p["city"], "state": p["state"],
                "zip": p["zip"], "offer": p["offer"],
                "agent_first": p["agent_first"], "agent_last": p["agent_last"]}
        out = os.path.join(LOI_DIR, _slug(p) + ".pdf")
        make_loi(prop, bcfg, out)
        made.append(p)
        flag = f"  (adjusted from ${baseline:,})" if p["offer"] != baseline else ""
        print(f"  LOI -> {os.path.basename(out)}  ({p['agent']} <{p['email']}>  ${p['offer']:,}){flag}")
    if not made:
        raise SystemExit("Your picks didn't match any ranked address. Check the "
                         "addresses in picks.csv / keeps.txt against output/ranked.csv.")
    append_tracking(made)
    print(f"\nGenerated {len(made)} LOI(s) in output/lois/  |  logged to output/tracking.csv")
    return made


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    cfg = load_config()
    props = rank(cfg)
    print(f"Ranked {len(props)} ACTIVE listings -> output/ranked.csv")
    if cmd in ("board", "all"):
        out = build_board(props)
        print(f"Review board -> {out}  (open in a browser to vet houses)")
    if cmd in ("picks", "all"):
        forced = (cmd == "picks")
        existed = os.path.exists(PICKS)
        sheet = write_picks_sheet(props, force=forced)
        kept = "  (your existing marks kept)" if existed and not forced else ""
        print(f"Pick sheet   -> {sheet}  (open it, mark 'Y' in OFFER?){kept}")
    if cmd == "lois":
        generate_lois(props, cfg)
    if cmd == "all":
        print("\nNext: go down output/picks.csv on Zillow and mark 'Y' on the ones "
              "you want (or use the board), then run: python src/run.py lois")


if __name__ == "__main__":
    main()
