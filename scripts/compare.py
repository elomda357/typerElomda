"""Generate phone-sized proof books from a completed src.review directory."""

import argparse
import json
from pathlib import Path
from PIL import Image
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


W, H = 540, 756
ink = "#13273D"
teal = "#006B64"
muted = "#456074"
line = "#E4EFEE"
orange = "#A6441F"


class Book:
    def __init__(self, path, title, label):
        for name, suffix in (("Normal", ""), ("Strong", "-Bold")):
            pdfmetrics.registerFont(
                TTFont(
                    name,
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans" + suffix + ".ttf",
                )
            )
        self.c = Canvas(str(path), pagesize=(W, H), pageCompression=1)
        self.c.setTitle(label + "  /  " + title)
        self.c.setAuthor("TypeR automation")
        self.label = label
        self.title = title

    def rect(self, x, y, w, h, color):
        self.c.setFillColor(HexColor(color))
        self.c.rect(x, H - y - h, w, h, fill=1, stroke=0)

    def text(self, x, y, t, size=12, color=ink, bold=False, right=False, maxw=None):
        font = "Strong" if bold else "Normal"
        if maxw:
            size = min(
                size, size * maxw / max(1, pdfmetrics.stringWidth(t, font, size))
            )
        self.c.setFont(font, size)
        self.c.setFillColor(HexColor(color))
        (self.c.drawRightString if right else self.c.drawString)(x, H - y, t)

    def header(self, section):
        self.rect(0, 0, W, 6, teal)
        self.text(24, 31, self.label.upper() + "   /   PHASE 2", 10, teal, True)
        self.text(W - 24, 31, section, 10, muted, True, True)
        self.text(24, 69, self.title, 24, ink, True, maxw=W - 50)

    def end(self):
        self.rect(24, H - 41, W - 48, 1, line)
        self.text(24, H - 19, "PRIVATE PROOF    /    TYPER STUDIO", 9, muted, True)
        self.text(W - 24, H - 19, f"{self.c.getPageNumber():02}", 10, teal, True, True)
        self.c.showPage()

    def pair(self, root, item, y, space):
        n, i = item["page"], item["entry"]
        fit = item["fit"]
        self.rect(24, y, 492, 27, line)
        self.text(
            33,
            y + 18,
            f"P{n:02}   /   {i:02}      {item['font']}",
            10,
            ink,
            True,
            maxw=290,
        )
        state = "Shape " + str(fit["rank"]) if fit.get("rank") else "Paragraph"
        self.text(
            506,
            y + 18,
            f"{state}     {item['before']:g} → {item['after']:g}",
            11,
            teal,
            True,
            True,
        )
        path = root / f"{n:02}" / f"{i:02}.png"
        with Image.open(path) as im:
            scale = min(492 / im.width, (space - 38) / im.height)
            w, h = im.width * scale, im.height * scale
        mid = y + 31 + (space - 36) / 2
        self.c.drawImage(str(path), (W - w) / 2, H - mid - h / 2, w, h)
        self.rect(W / 2 - 0.5, mid - h / 2, 1, h, line)

    def labels(self):
        self.text(24, 98, "Previous export", 13, muted, True)
        self.text(278, 98, "Phase 2 export", 13, teal, True)

    def examples(self, root, entries, mode):
        for item in entries:
            self.header(f"PAGE {item['page']:02}    /    ENTRY {item['entry']:02}")
            self.labels()
            self.pair(root, item, 112, 314)
            f = item["fit"]
            if mode == "shape":
                self.text(24, 458, "TextShapeR candidates evaluated", 16, ink, True)
                self.text(
                    24,
                    482,
                    "Slashes show line breaks. Only the selected layout was exported.",
                    11,
                    muted,
                )
                for j, c in enumerate(f["candidates"]):
                    y = 514 + j * 63
                    rank = c["rank"]
                    name = f"Rank {rank}" if rank else "Native paragraph"
                    state = (
                        "Selected"
                        if rank == f["rank"]
                        else "Alternative"
                        if c["safe"]
                        else "Outside fit limits"
                    )
                    self.text(24, y, name, 11, ink, True)
                    self.text(
                        516,
                        y,
                        f"{state}     /     Size {c['size']:g}",
                        11,
                        teal if rank == f["rank"] else muted,
                        True,
                        True,
                    )
                    self.text(24, y + 21, "  /  ".join(c["lines"]), 12, ink, maxw=490)
            else:
                self.text(24, 458, "Fit at the selected shape", 16, ink, True)
                change = (item["after"] / item["before"] - 1) * 100
                for j, (k, v) in enumerate(
                    [
                        ("Profile size", f"{item['before']:g}"),
                        ("Final size", f"{item['after']:g}   ({change:+.1f}%)"),
                        ("Required padding", f"{f['padding']:.1f} px"),
                        ("Minimum extra clearance", f"{f['finalSlack']:.1f} px"),
                        (
                            "TextShapeR rank",
                            str(f["rank"]) if f["rank"] else "Native paragraph",
                        ),
                    ]
                ):
                    self.text(24, 497 + 33 * j, k, 13, muted)
                    self.text(516, 497 + 33 * j, v, 13, teal, True, True)
                self.text(
                    24,
                    688,
                    "Clearance uses Studio’s measured ink bands inside the detected contour.",
                    10,
                    muted,
                )
            self.end()
        self.c.save()


def generate(root, label):
    entries = json.loads((root / "comparison.json").read_text())["entries"]
    out = root / "archives"
    book = Book(
        out / f"{label}-Before-After.pdf", "Previous and updated layouts", label
    )
    for n in sorted({v["page"] for v in entries}):
        page = [v for v in entries if v["page"] == n]
        for i in range(0, len(page), 2):
            book.header(f"PAGE {n:02}")
            book.labels()
            for j, item in enumerate(page[i : i + 2]):
                book.pair(root, item, 112 + j * 298, 291)
            book.end()
    book.c.save()
    shapes = [e for e in entries if e["fit"].get("rank") and e["old"] != e["new"]]
    fits = [e for e in entries if e["fit"] and e["before"] != e["after"]]
    if shapes:
        shapes.sort(key=lambda e: (e["fit"]["rank"] == 1, e["page"], e["entry"]))
        Book(out / f"{label}-AutoShape-Comparisons.pdf", "Auto Shape", label).examples(
            root, shapes, "shape"
        )
    if fits:
        fits.sort(key=lambda e: e["after"] / e["before"], reverse=True)
        Book(out / f"{label}-AutoFit-Comparisons.pdf", "Auto Fit", label).examples(
            root, fits, "fit"
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--label", default="Chapter")
    args = p.parse_args()
    if Path(args.label).name != args.label:
        p.error("use a filename label")
    generate(args.root, args.label)
