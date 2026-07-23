"""Minimal dependency-free PDF writer — enough for a clean one-page letter.
Coordinates are PDF points (72/inch), origin bottom-left, US Letter 612x792."""

PAGE_W, PAGE_H = 612, 792
FONTS = {  # name -> PDF base-14 font
    "roman": "Times-Roman", "bold": "Times-Bold", "italic": "Times-Italic",
    "sans": "Helvetica", "sansbold": "Helvetica-Bold",
}
# Approx char widths (per 1pt) for wrapping; Times avg ~0.5, Helvetica ~0.52
_AVG = {"roman":0.50,"bold":0.52,"italic":0.50,"sans":0.52,"sansbold":0.55}

def _esc(s):
    return s.replace("\\","\\\\").replace("(","\\(").replace(")","\\)")

def text_width(s, font, size):
    return len(s) * _AVG[font] * size

def wrap(s, font, size, max_w):
    words, lines, cur = s.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if text_width(t, font, size) <= max_w:
            cur = t
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    return lines or [""]

class PDF:
    def __init__(self):
        self.ops = []
    def _c(self, r,g,b): self.ops.append(f"{r:.3f} {g:.3f} {b:.3f} rg")
    def text(self, x, y, s, font="roman", size=11, color=(0,0,0)):
        self._c(*color)
        self.ops.append(f"BT /{font} {size} Tf {x:.2f} {y:.2f} Td ({_esc(s)}) Tj ET")
    def rule(self, x, y, w, h=1.2, color=(0,0,0)):
        self._c(*color)
        self.ops.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re f")
    def build(self):
        stream = "\n".join(self.ops).encode("latin-1", "replace")
        objs = []
        objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
        objs.append(b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
        fkeys = "".join(f"/{k} {5+i} 0 R " for i,k in enumerate(FONTS))
        objs.append(("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] "
                     "/Resources << /Font << %s>> >> /Contents 4 0 R >>"
                     % (PAGE_W, PAGE_H, fkeys)).encode())
        objs.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        for k, base in FONTS.items():
            objs.append(("<< /Type /Font /Subtype /Type1 /BaseFont /%s >>" % base).encode())
        out = b"%PDF-1.4\n"
        offs = []
        for i, o in enumerate(objs, 1):
            offs.append(len(out))
            out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
        xref = len(out)
        out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs)+1)
        for off in offs:
            out += b"%010d 00000 n \n" % off
        out += (b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF"
                % (len(objs)+1, xref))
        return out
    def save(self, path):
        with open(path, "wb") as f:
            f.write(self.build())
