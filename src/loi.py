"""Generate a Letter of Intent PDF from a property record + buyer config."""
from pdfgen import PDF, wrap, text_width, PAGE_W

MARGIN = 72
CW = PAGE_W - 2 * MARGIN            # content width
ACCENT = (0.05, 0.43, 0.43)        # teal
GREY = (0.33, 0.33, 0.33)

def _money(n):
    try: return "$" + format(int(round(float(n))), ",d")
    except: return str(n)

def make_loi(prop, cfg, out_path):
    """prop: dict with address, city, zip, offer, agent_first, agent_last.
       cfg:  dict with entity, phone, email, emd, closing_days, inspection_days, expire_days."""
    p = PDF()
    y = 720
    cx = PAGE_W / 2

    def center(s, font, size, color=(0,0,0)):
        nonlocal y
        p.text(cx - text_width(s, font, size)/2, y, s, font, size, color)

    def para(s, font="roman", size=11, gap=15, color=(0,0,0), lead=15):
        nonlocal y
        for ln in wrap(s, font, size, CW):
            p.text(MARGIN, y, ln, font, size, color); y -= lead
        y -= (gap - lead)

    # Header
    center("LETTER OF INTENT TO PURCHASE", "sansbold", 15, ACCENT); y -= 20
    center(cfg["entity"], "bold", 13); y -= 14
    center(f'{cfg["phone"]}   |   {cfg["email"]}', "sans", 9.5, GREY); y -= 12
    p.rule(MARGIN, y, CW, 1.4, ACCENT); y -= 26

    addr = f'{prop["address"]}, {prop["city"]}, {prop["state"]} {prop["zip"]}'
    agent = f'{prop.get("agent_first","")} {prop.get("agent_last","")}'.strip() or "Listing Agent"
    p.text(MARGIN, y, f'Date: {cfg["date"]}', "roman", 11); y -= 18
    p.text(MARGIN, y, f'To: {agent}, Listing Agent', "roman", 11); y -= 16
    para(f'Re: Proposed purchase of {addr}', "bold", 11, gap=20)

    para(f'Dear {agent},', gap=16)
    para(f'Please accept this non-binding Letter of Intent from {cfg["entity"]} '
         f'("Buyer") expressing our interest in purchasing the above-referenced '
         f'property on the following terms:', gap=18)

    terms = [
        ("Property Address", addr),
        ("Purchase Price", _money(prop["offer"])),
        ("Earnest Money", f'{_money(cfg["emd"])}, within 3 business days of an executed contract'),
        ("Financing", "All cash - no financing or appraisal contingency"),
        ("Closing", f'On or before {cfg["closing_days"]} days from contract acceptance'),
        ("Inspection Period", f'{cfg["inspection_days"]}-day due diligence period from acceptance'),
        ("Title & Closing", "Buyer's choice of title company; Seller to convey marketable title"),
        ("Offer Expiration", f'This Letter of Intent expires {cfg["expire_days"]} days from the date above'),
    ]
    label_w = 150
    for k, v in terms:
        row_y = y
        p.text(MARGIN, row_y, k, "sansbold", 10, GREY)
        big = "bold" if k == "Purchase Price" else "roman"
        bsz = 12 if k == "Purchase Price" else 11
        vlines = wrap(v, big, bsz, CW - label_w)
        for i, ln in enumerate(vlines):
            p.text(MARGIN + label_w, y, ln, big, bsz, ACCENT if k=="Purchase Price" else (0,0,0))
            y -= 15
        p.rule(MARGIN, y + 4, CW, 0.4, (0.8,0.8,0.8))
        y -= 8

    y -= 6
    para(f'{cfg["entity"]} is a cash purchaser able to close quickly and reliably. '
         f'We welcome the opportunity to move forward promptly upon acceptance, and '
         f'are glad to discuss terms at your convenience.', gap=16)
    para('This Letter of Intent is a non-binding expression of interest only and '
         'creates no legal obligation on either party. Any binding agreement will be '
         'set forth in a definitive purchase contract executed by both parties.',
         font="italic", size=9.5, gap=22, color=GREY, lead=13)

    p.text(MARGIN, y, "Sincerely,", "roman", 11); y -= 26
    p.text(MARGIN, y, cfg["entity"], "bold", 11); y -= 15
    p.text(MARGIN, y, f'{cfg["phone"]}   |   {cfg["email"]}', "sans", 9.5, GREY)
    p.save(out_path)
    return out_path


if __name__ == "__main__":
    cfg = {
        "entity": "Felix Investments LLC", "phone": "405-570-3398",
        "email": "homes@felixinvestments.net", "date": "July 23, 2026",
        "emd": 500, "closing_days": 25, "inspection_days": 7, "expire_days": 2,
    }
    prop = {
        "address": "1534 NW 32nd St", "city": "Oklahoma City", "state": "OK",
        "zip": "73118", "offer": 142000, "agent_first": "Brent", "agent_last": "Carter",
    }
    make_loi(prop, cfg, "loi_sample.pdf")
    print("wrote loi_sample.pdf")
