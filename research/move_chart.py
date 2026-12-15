"""Public, offline figure of hypothetical moves starting from each station."""
import csv
from html import escape
from pathlib import Path

SUMMARY = Path(__file__).resolve().parent / "summary"
MARGINS = (0, 1, 2, 3, 5)
PANELS = ("favorite", "other")


def select(rows):
    data = {}
    for r in rows:
        if r["group"] != "all" or r["method"] != "land":
            continue
        key = r["origin"], int(r["margin_mph"])
        n, moves, helped, hurt, tied = (int(r[k]) for k in ("n", "moves", "helped", "hurt", "tied"))
        if (key in data or n != 22 or tied or min(helped, hurt) < 0
                or moves > n or moves != helped + hurt):
            raise ValueError("Inconsistent move counts")
        data[key] = helped, hurt, float(r["net_mph"])
    if data.keys() != {(start, m) for start in PANELS for m in MARGINS}:
        raise ValueError("Incomplete station scenarios")
    return data


def draw(data):
    ink, gray, teal, rust = "#133935", "#405e5e", "#006556", "#a24316"
    h1, w1, _ = data["favorite", 2]
    h2, w2, _ = data["other", 2]
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="410" height="574" viewBox="0 0 410 574" '
        'font-family="Arial,sans-serif" role="img" aria-labelledby="title desc">',
        '<title id="title">How often did moving reduce wind?</title>',
        '<desc id="desc">The same 22 November station comparisons from each starting point. '
        f'At a forecast gain over 2 mph, moving from the usual favorite helped in {h1} and hurt in {w1}. '
        f'Moving from the other station helped in {h2} and hurt in {w2}. '
        'Net savings include stays. No travel cost.</desc>',
        '<rect width="410" height="574" fill="#fbfcfa"/>'
    ]

    def label(x, y, s, size=14, color=ink, bold=False, anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
                     f'font-weight="{700 if bold else 400}" fill="{color}">{escape(s)}</text>')

    label(16, 24, "BAJA WIND    /    NOV 2026    /    STATION REPLAY", 12, teal, True)
    label(16, 54, "When did moving help?", 24, ink, True)
    label(16, 78, "Move if predicted wind drops by more than the margin.", 14, gray)
    for i, heading in enumerate(("Start at the usually calmer station", "Start at the other station")):
        y = 112 + i * 196
        label(16, y, heading, 18, ink, True)
        for x, title, color in [(16, "Margin", gray), (88, "22 decisions", gray),
                                (249, "Helped", teal), (303, "Hurt", rust), (393, "Net mph", gray)]:
            label(x, y+24, title, 13, color, True, "end" if x == 393 else "start")
        for j, margin in enumerate(MARGINS):
            h, w, saved = data[PANELS[i], margin]
            line = y + 49 + j * 26
            if margin == 2:
                parts.append(f'<rect x="9" y="{line-17}" width="392" height="24" rx="4" fill="#e3efed"/>')
            label(16, line, f"{margin} mph", 14, ink, margin == 2)
            for k in range(22):
                x = 88 + 7 * k
                if k < h:
                    parts.append(f'<rect x="{x}" y="{line-12}" width="5" height="13" fill="{teal}"/>')
                elif k < h + w:
                    parts.append(f'<rect x="{x}" y="{line-9}" width="5" height="7" fill="{rust}"/>')
                else:
                    parts.append(f'<circle cx="{x+2.5}" cy="{line-5.5}" r="2" fill="#8ea6a1"/>')
            label(270, line, str(h), 15, teal, True, "middle")
            label(316, line, str(w), 15, rust, True, "middle")
            label(393, line, f"{saved:+.2f}".replace("-", "−"), 15, ink, margin == 2, "end")
    label(16, 500, "Tall bars helped. Short bars hurt. Dots show stays.", 14, gray)
    label(16, 521, "Positive net mph means less wind on average across", 14, gray)
    label(16, 540, "all 22 comparisons. No driving cost included.", 14, gray)
    label(16, 562, "ECMWF IFS land via Open-Meteo   ·   SMN, CONAGUA", 12, gray)
    return "\n".join(parts+["</svg>", ""])


def build():
    with (SUMMARY / "move_study.csv").open(encoding="utf-8", newline="") as handle:
        return draw(select(csv.DictReader(handle)))


if __name__ == "__main__":
    (SUMMARY / "move_study.svg").write_text(build(), encoding="utf-8", newline="\n")
