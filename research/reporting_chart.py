"""Rebuild the clock and precision comparison from published counts alone."""
import csv
from pathlib import Path

ROOT = Path(__file__).with_name("summary")


def rows(name):
    with (ROOT / ("reporting_" + name + ".csv")).open(encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["clock"] == "scheduled"]


def counts():
    selected = [r for r in rows("observations") if r["targets"] == "1" and
                r["shift_min"] == "0" and r["subset"] == "common"]
    [joint] = [r for r in rows("joint") if r["mode"] == "both_steps"]
    by_mode = {r["mode"]: r for r in selected}
    if len(selected) != 2 or any(r["n"] != joint["paired"] for r in selected):
        raise ValueError("Changing comparison sample")
    airport, both = by_mode["code"], by_mode["both_steps"]
    n = int(joint["paired"])
    summary = [("Original reports", int(airport["gap_2"]), int(airport["split_9"]))]
    for title, r in (("Airport precision", airport), ("Both reporting steps", both),
                     ("Both steps and three times", joint)):
        summary.append((title, int(r["kept_2"]), int(r["kept_9"])))
    for col in (1, 2):
        values = [r[col] for r in summary]
        if not 0 < min(values) <= max(values) <= n or values != sorted(values, reverse=True):
            raise ValueError("Check nested counts")
    return n, summary


def build():
    n, summary = counts()
    ink, sea, rust, muted = "#173937", "#096b5a", "#a0472c", "#415f5a"
    parts = []
    def label(x, y, content, size=16, weight=400, color=ink):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}">{content}</text>')

    def rect(x, y, width, height, color):
        parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="{color}"/>')

    rect(0, 0, 780, 403, "#faf9f4")
    label(23, 31, "LA PAZ    /    NOVEMBER 9–29, 2026    /    ONE STATION PAIR", 13, 700, sea)
    label(23, 69, "Which differences hold up?", 29, 700)
    label(23, 98, f"Each row uses the same {n} matches. A difference must keep its direction at every step.", 17)
    label(23, 146, "Checks applied", 16, 700)
    label(274, 146, "Gap of at least 2 mph", 16, 700, sea)
    label(526, 146, "Only one above 9 mph", 16, 700, rust)
    rect(23, 157, 734, 1, "#c4d3ce")
    desc = []
    for i, (title, gaps, splits) in enumerate(summary):
        y = 173 + i*39
        label(23, y+16, title, 16, 700 if i == 3 else 400)
        desc.append(f"{title}, {gaps} gaps and {splits} threshold splits.")
        for x, color, amount in ((274, sea, gaps), (526, rust, splits)):
            rect(x, y, 184, 20, "#e0e7e2")
            rect(x, y, round(amount*184/n, 3), 20, color)
            label(x+196, y+16, amount, 17, 700)
    rect(23, 331, 734, 1, "#c4d3ce")
    label(23, 358, "The last row also checks the station readings ten minutes earlier and later.", 16, 400, muted)
    label(23, 382, "Each bar spans all matched hours. Both columns can include the same hour.", 16, 400, muted)
    return "\n".join(['<svg xmlns="http://www.w3.org/2000/svg" width="780" height="403" viewBox="0 0 780 403" '
                      'font-family="Arial,sans-serif" role="img" aria-labelledby="title desc">',
                      '<title id="title">La Paz wind differences under reporting and timing checks</title>',
                      f'<desc id="desc">Of {n} matched hours. '+" ".join(desc)+'</desc>', *parts, "</svg>", ""])


if __name__ == "__main__":
    (ROOT/"reporting.svg").write_text(build(), encoding="utf-8", newline="\n")
