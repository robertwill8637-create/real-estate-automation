"""Ingest Propwire CSV export(s), dedupe, filter to ACTIVE listings, and rank
by seller-motivation signals. Writes output/ranked.csv and returns the list."""
import csv, glob, os, json, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXPORTS = os.path.join(ROOT, "data", "exports")
OUT = os.path.join(ROOT, "output")


def _num(x):
    try:
        if x is None or str(x).strip() == "":
            return None
        return float(x)
    except (ValueError, TypeError):
        return None


def load_config():
    path = os.path.join(ROOT, "config.json")
    if not os.path.exists(path):
        path = os.path.join(ROOT, "config.example.json")
    with open(path) as f:
        return json.load(f)


def score_row(r, cfg):
    """Return (score, reasons, offer) for a listing row, or None to skip."""
    lp = _num(r.get("Listing Price"))
    if not lp or lp <= 0:
        return None
    status = (r.get("Listing Status") or "").strip().upper()
    want = cfg["run"]["only_listing_status"].upper()
    if want and status != want:
        return None  # skip pending / sold / blank rows

    ev = _num(r.get("Estimated Value"))
    dom = _num(r.get("Days on Market"))
    eqp = _num(r.get("Estimated Equity Percent"))

    score, reasons = 0.0, []
    spread = (ev - lp) / ev if ev and ev > 0 else None
    if spread is not None:
        if spread >= 0.05:
            score += min(spread, 0.35) * 120
            reasons.append(f"{spread*100:.0f}% under value")
        elif spread <= -0.10:
            score -= 15
    if dom is not None:
        if dom >= 120: score += 25; reasons.append(f"{int(dom)}d on market")
        elif dom >= 90: score += 18; reasons.append(f"{int(dom)}d on market")
        elif dom >= 60: score += 12; reasons.append(f"{int(dom)}d on market")
        elif dom >= 30: score += 6

    own = (r.get("Owner Mailing Address") or "").strip().upper()
    prop = (r.get("Address") or "").strip().upper()
    if own and prop and own != prop and (r.get("Owner Occupied") or "").strip() != "1":
        score += 15; reasons.append("Absentee owner")
    if (r.get("Vacant?") or "").strip().lower() in ("1", "yes", "true"):
        score += 15; reasons.append("Vacant")
    if eqp is not None:
        if eqp >= 90: score += 10; reasons.append("High equity")
        elif eqp >= 60: score += 5
    o1 = (r.get("Owner 1 Last Name") or "").upper()
    otype = (r.get("Owner Type") or "").upper()
    if any(k in o1 for k in ("LLC", "TRUST", "PROPERTIES", "ENTERPRISES", "INC")) or "TRUST" in otype:
        score += 6; reasons.append("Entity owner")

    mult = cfg["offer"]["list_price_multiplier"]
    rnd = cfg["offer"]["round_to"]
    offer = round((lp * mult) / rnd) * rnd
    return round(score, 1), reasons, offer, lp, ev, dom, eqp, spread


def rank(cfg=None):
    cfg = cfg or load_config()
    files = sorted(glob.glob(os.path.join(EXPORTS, "*.csv")))
    if not files:
        raise SystemExit(f"No CSV exports found in {EXPORTS}. Drop your Propwire export(s) there.")
    rows = {}
    for f in files:
        with open(f, newline="", encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                key = ((r.get("Address") or "").strip().upper(), (r.get("Zip") or "").strip())
                if key[0]:
                    rows[key] = r

    props = []
    for r in rows.values():
        res = score_row(r, cfg)
        if not res:
            continue
        score, reasons, offer, lp, ev, dom, eqp, spread = res
        addr = (r.get("Address") or "").strip().upper()
        full = f'{addr}, {(r.get("City") or "").title()}, OK {r.get("Zip","")}'
        q = urllib.parse.quote(full)
        props.append({
            "score": score, "addr": addr, "city": (r.get("City") or "").title(),
            "state": r.get("State", "OK"), "zip": r.get("Zip", ""),
            "lp": int(lp), "ev": int(ev) if ev else None,
            "dom": int(dom) if dom is not None else None,
            "eqp": int(eqp) if eqp is not None else None,
            "spread": round(spread * 100) if spread is not None else None,
            "beds": (r.get("Bedrooms") or "").split(".")[0],
            "baths": (r.get("Bathrooms") or "").split(".")[0],
            "sqft": int(_num(r.get("Living Square Feet"))) if _num(r.get("Living Square Feet")) else None,
            "yr": (r.get("Year Built") or "").split(".")[0],
            "agent": r.get("Listing Agent Full Name", ""),
            "agent_first": r.get("Listing Agent First Name", ""),
            "agent_last": r.get("Listing Agent Last Name", ""),
            "email": r.get("Listing Agent Email", ""),
            "phone": r.get("Listing Agent Phone", ""),
            "offer": int(offer), "reasons": reasons,
            "zillow": "https://www.zillow.com/homes/" + q + "_rb/",
            "street": "https://www.google.com/maps/search/?api=1&query=" + q,
        })
    props.sort(key=lambda p: p["score"], reverse=True)

    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "ranked.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Rank", "Score", "Address", "City", "Zip", "ListPrice", "EstValue",
                    "SpreadPct", "DOM", "EquityPct", "Beds", "Baths", "SqFt", "Year",
                    "SuggestedOffer", "Agent", "AgentEmail", "AgentPhone", "Signals"])
        for i, p in enumerate(props, 1):
            w.writerow([i, p["score"], p["addr"], p["city"], p["zip"], p["lp"],
                        p["ev"] or "", p["spread"] if p["spread"] is not None else "",
                        p["dom"] if p["dom"] is not None else "",
                        p["eqp"] if p["eqp"] is not None else "", p["beds"], p["baths"],
                        p["sqft"] or "", p["yr"], p["offer"], p["agent"], p["email"],
                        p["phone"], " | ".join(p["reasons"])])
    return props


if __name__ == "__main__":
    ps = rank()
    print(f"Ranked {len(ps)} ACTIVE listings -> output/ranked.csv")
    for i, p in enumerate(ps[:5], 1):
        print(f"{i}. [{p['score']}] {p['addr']}, {p['city']} - list ${p['lp']:,} "
              f"offer ${p['offer']:,} - {p['agent']}")
