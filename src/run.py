"""Daily driver for the on-market LOI workflow.

Usage:
  python src/run.py rank      # ingest exports, rank, write output/ranked.csv
  python src/run.py board     # build output/review.html to vet houses
  python src/run.py lois      # generate LOI PDFs for approved keeps (output/keeps.txt)
  python src/run.py all       # rank + board (then you vet, then run 'lois')

Flow:
  1. Drop today's Propwire CSV export(s) into data/exports/
  2. `python src/run.py all`  -> ranks + opens-ready review board
  3. Open output/review.html, vet each house, click "Copy Keeps",
     paste the kept addresses into output/keeps.txt (one per line)
  4. `python src/run.py lois` -> writes a PDF LOI per kept house into output/lois/
     and appends every offer to output/tracking.csv
  5. Attach each LOI to an email to the listing agent (see src/email_drafts.py),
     review, and send.
"""
import os, sys, csv, datetime
from rank import rank, load_config, ROOT, OUT
from board import build_board
from loi import make_loi

KEEPS = os.path.join(OUT, "keeps.txt")
LOI_DIR = os.path.join(OUT, "lois")
TRACKING = os.path.join(OUT, "tracking.csv")


def _slug(p):
    return (p["addr"].replace(" ", "_").replace("/", "-") + "_" + p["zip"])


def load_keeps():
    if not os.path.exists(KEEPS):
        return None
    with open(KEEPS) as f:
        return f.read().upper()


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


def generate_lois(props, cfg):
    keeps = load_keeps()
    if keeps is None:
        raise SystemExit(
            "No output/keeps.txt found. Build the board first (python src/run.py board), "
            "vet the houses, then paste your approved addresses into output/keeps.txt."
        )
    os.makedirs(LOI_DIR, exist_ok=True)
    chosen = [p for p in props if p["addr"].upper() in keeps]
    if not chosen:
        raise SystemExit("None of the ranked addresses matched output/keeps.txt.")
    bcfg = buyer_cfg(cfg)
    made = []
    for p in chosen:
        prop = {"address": p["addr"].title(), "city": p["city"], "state": p["state"],
                "zip": p["zip"], "offer": p["offer"],
                "agent_first": p["agent_first"], "agent_last": p["agent_last"]}
        out = os.path.join(LOI_DIR, _slug(p) + ".pdf")
        make_loi(prop, bcfg, out)
        made.append(p)
        print(f"  LOI -> {os.path.basename(out)}  ({p['agent']} <{p['email']}>  ${p['offer']:,})")
    append_tracking(made)
    print(f"\nGenerated {len(made)} LOI(s) in output/lois/  |  logged to output/tracking.csv")
    return made


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    cfg = load_config()
    if cmd in ("rank", "all", "board", "lois"):
        props = rank(cfg)
        print(f"Ranked {len(props)} ACTIVE listings -> output/ranked.csv")
    if cmd in ("board", "all"):
        out = build_board(props)
        print(f"Review board -> {out}  (open in a browser to vet houses)")
    if cmd == "lois":
        generate_lois(props, cfg)
    if cmd == "all":
        print("\nNext: open output/review.html, Keep/Pass each house, then paste "
              "approved addresses into output/keeps.txt and run: python src/run.py lois")


if __name__ == "__main__":
    main()
