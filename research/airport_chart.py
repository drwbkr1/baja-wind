"""Build the public three-day coverage figure from the four matching summaries."""
import csv
from html import escape
from pathlib import Path

FOLDER = Path(__file__).with_name("summary")
PAIRS = {"MMLP": ("TODOSSANTOS_EMA", "La Paz airport and Todos Santos"),
         "MMLT": ("STA_ROSALIA", "Loreto airport and Santa Rosalía")}


def counts(rows):
    result = {}
    for row in rows:
        key = row["airport"], row["halfway"]
        n, full = int(row["windows"]), int(row["complete"])
        if (key in result or key[0] not in PAIRS or row["station"] != PAIRS[key[0]][0]
                or not 0 <= full <= n <= 16):
            raise ValueError("Invalid window counts or pair")
        result[key] = n, full
    if set(result) != {(a, policy) for a in PAIRS for policy in ("earlier", "drop")}:
        raise ValueError("Missing or unexpected clock comparison")
    return result


def build():
    with (FOLDER / "airport_matches.csv").open(encoding="utf-8", newline="") as f:
        data = counts(csv.DictReader(f))
    ink, teal, gray = "#153934", "#006456", "#415e61"
    palette = (teal, "#d99347", "#d8e2df")
    details = []
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="408" height="412" viewBox="0 0 408 412" '
           'role="img" aria-labelledby="title desc" font-family="Arial,sans-serif">',
           '<title id="title">How complete are the wind comparisons?</title>',
           '<rect width="408" height="412" fill="#fbfcfa"/>']

    def label(x, y, s, size=14, color=ink, bold=False):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                   f'font-weight="{700 if bold else 400}">{escape(s)}</text>')

    label(16, 24, "BAJA WIND    /    AUTUMN 2026    /    16 WINDOWS", 12, teal, True)
    label(16, 53, "Three days of paired wind reports", 21, ink, True)
    label(16, 77, "Each block represents one three-day comparison.", 14, gray)
    for i, (x, name) in enumerate([(16,"All 24 hours"), (131,"Pass, missing data"), (293,"Falls short")]):
        svg.append(f'<rect x="{x}" y="94" width="12" height="12" fill="{palette[i]}"/>')
        label(x+18, 105, name, 13)
    for i, (airport, (_, title)) in enumerate(PAIRS.items()):
        top = 142 + 110*i
        label(16, top, title, 17, ink, True)
        for j, (method, name) in enumerate([("earlier", "Keep ties"), ("drop", "Drop ties")]):
            n, full = data[airport, method]
            y = top + 28 + 31*j
            details.append(f"{title}. {name}. {n} qualify and {full} are complete.")
            label(16, y, name)
            for k in range(16):
                fill = palette[0 if k < full else 1 if k < n else 2]
                svg.append(f'<rect x="{92+11*k}" y="{y-13}" width="9" height="15" fill="{fill}"/>')
            label(277, y, f"{n} pass, {full} full", 14, teal, True)
    label(16, 347, "For an airport report halfway between two readings,", 14, gray)
    label(16, 367, "keep the earlier match or drop the report. Blocks", 14, gray)
    label(16, 387, "are grouped by coverage, in no particular date order.", 14, gray)
    label(16, 405, "Iowa Environmental Mesonet   ·   SMN, CONAGUA", 12, gray)
    svg.insert(2, '<desc id="desc">' + escape(" ".join(details)) + '</desc>')
    return "\n".join(svg + ["</svg>", ""])


if __name__ == "__main__":
    (FOLDER / "airport_matches.svg").write_text(build(), encoding="utf-8", newline="\n")
