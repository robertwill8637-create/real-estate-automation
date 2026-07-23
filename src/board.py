"""Render the visual Offer Review Board (output/review.html) from ranked data.
Open it in a browser to vet each house (Zillow / Street View) and mark Keep/Pass."""
import os, json
from rank import rank, load_config, ROOT, OUT

TEMPLATE = os.path.join(ROOT, "templates", "board_template.html")
TOP_N = 40  # how many top-ranked cards to load onto the board


def build_board(props=None, top_n=TOP_N):
    props = props if props is not None else rank(load_config())
    cards = props[:top_n]
    with open(TEMPLATE) as f:
        tpl = f.read()
    html = tpl.replace("__DATA__", json.dumps(cards))
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, "review.html")
    with open(out, "w") as f:
        f.write(html)
    return out


if __name__ == "__main__":
    out = build_board()
    print(f"Review board -> {out}")
    print("Open it in your browser, vet each house, then click 'Copy Keeps' "
          "and paste the addresses into output/keeps.txt (one per line).")
