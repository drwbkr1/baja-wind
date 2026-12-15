"""Draw the Monday comparison using the two public weekly tables."""
import csv
from datetime import date, timedelta
from html import escape
from pathlib import Path

ROOT = Path(__file__).with_name("summary")


def monday(rows, settings):
    weeks = {}
    for row in rows:
        if row["starts"]!="mon" or row["radius_km"]!="100" or any(row[k]!=v for k,v in settings.items()):
            continue
        day = date.fromisoformat(row["week_utc"])
        if day in weeks:
            raise ValueError("Duplicate Monday")
        weeks[day] = {k:int(v) for k,v in row.items() if k not in ("week_utc", "starts")}
    if set(weeks)!={date(2026,10,5)+timedelta(weeks=i) for i in range(8)}:
        raise ValueError("Expected eight Mondays")
    return weeks


def build():
    with (ROOT/"drives.csv").open(encoding="utf-8") as source:
        main = monday(csv.DictReader(source), {"extra_km":"50", "setup":"12"})
    with (ROOT/"drive_detours.csv").open(encoding="utf-8") as source:
        paired = monday(csv.DictReader(source), {"lead_extra_km":"50", "other_extra_km":"50"})
    fields = ("move", "another", "other_pass", "other_repeat")
    for day, row in main.items():
        numbers = [row[k] for k in fields]
        pair = paired[day]
        if (row["origins"]!=23 or numbers!=sorted(numbers, reverse=True) or min(numbers)<0
                or pair["lead_short"]!=row["move"]-row["lead_pass"]
                or not 0<=pair["with_another"]<=min(pair["lead_short"], row["another"])):
            raise ValueError("Inconsistent Monday totals")
    totals = [sum(row[k] for row in main.values()) for k in fields]
    if not 1<=totals[0]<=64:
        raise ValueError("Move count outside the range for this chart")
    failed = sum(row["lead_short"] for row in paired.values())
    second = sum(row["with_another"] for row in paired.values())
    ink, teal, muted = "#153934", "#006456", "#415e61"
    labels = ["Wind favors a move", "Another camp passes the wind tests",
              "A second drive passes after travel", "That drive still passes 12 hours later"]
    desc = [f"{label}. {n} comparisons." for n, label in zip(totals, labels)]
    note = f"The leading drive fell short after travel in {failed} cases."
    detail = ("None had another camp that passed the wind tests." if second==0 else
              f"Of those, {second} had another camp that passed the wind tests.")
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="422" height="454" viewBox="0 0 422 454" '
           'role="img" aria-labelledby="title desc" font-family="Arial,sans-serif">',
           '<title id="title">How often is there a second drive?</title>',
           '<desc id="desc">'+escape(" ".join(desc+[note, detail]))+'</desc>',
           '<rect width="422" height="454" fill="#fbfcfa"/>']

    def label(y, text, size=14, color=ink, bold=False, x=18):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                   f'font-weight="{700 if bold else 400}">{escape(text)}</text>')

    label(24, "AUTUMN 2026    /    8 MONDAYS    /    100 KM RADIUS", 12, teal, True)
    label(55, "How often is there a second drive?", 21, ink, True)
    label(80, "Free camps, an extra 50 km and setup by noon.", 15, muted)
    label(102, "Each row narrows the same set of possible moves.", 15, muted)
    for i, (name, n) in enumerate(zip(labels, totals)):
        y = 140+i*55
        label(y, name, 15, ink, True)
        label(y, str(n), 18, teal, True, 379)
        step = 386 / totals[0]
        for j in range(totals[0]):
            color = teal if j<n else "#dbe5e1"
            svg.append(f'<rect x="{18+j*step:.2f}" y="{y+8}" width="{step-3:.2f}" height="14" fill="{color}"/>')
    label(365, note, 15, ink, True)
    label(387, detail, 15)
    label(419, "Simulated decisions at 23 camps. No observed trips.", 14, muted)
    label(440, "ECMWF IFS via Open-Meteo  ·  CC BY 4.0", 12, muted)
    return "\n".join(svg+["</svg>", ""])


if __name__=="__main__":
    (ROOT/"drives.svg").write_text(build(), encoding="utf-8", newline="\n")
