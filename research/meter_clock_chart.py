"""Make the airport clock sensitivity figure from grouped counts with the standard library."""
import argparse
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "summary"
OUTPUT = ROOT / "meter_clock.svg"
STATIONS = {"MMLP": "La Paz", "MMLT": "Loreto", "MMML": "Mexicali", "MMSD": "San José del Cabo",
            "MMSL": "Cabo San Lucas", "MMTJ": "Tijuana"}


def data(minutes, taps):
    rows = [r for r in minutes if r["phase"] == "check" and r["chosen"] == "1"]
    shifts = [r for r in taps if r["phase"] == "check"]
    expected = {(f"2026-11-{day:02}", k) for k in STATIONS for day in (9, 16, 23)}
    if (len(rows) != 18 or {(r["issue"], r["station"]) for r in rows} != expected or
        len(shifts) != 90 or {(r["issue"], r["station"], int(r["shift"])) for r in shifts} !=
        {(d, k, m) for d, k in expected for m in range(-2, 3)}):
        raise ValueError("Incomplete station weeks")
    if any(r["hours"] != "40" or r["mark"] != "45" or not 0 <= int(r["matched"]) <= 40
           for r in rows + shifts):
        raise ValueError("Wrong mark or denominator")
    by_site = {k: tuple(sum(int(r[field]) for r in rows if r["station"] == k)
                        for field in ("matched", "stable", "exact")) for k in STATIONS}
    by_shift = {d: sum(int(r["matched"]) for r in shifts if int(r["shift"]) == d)
                for d in range(-2, 3)}
    if (tuple(map(sum, zip(*by_site.values()))) != (655, 347, 63) or by_shift[0] != 655
            or by_shift[1] != 429 or any(not 0 <= s <= n or not 0 <= e <= n for n, s, e in by_site.values())):
        raise ValueError("Check caption and bar lengths")
    return by_site, by_shift


def render():
    def read(key):
        with (ROOT / f"meter_{key}.csv").open(encoding="utf8", newline="") as f:
            return list(csv.DictReader(f))
    counts, taps = data(read("minutes"), read("taps"))
    ink, muted, teal, rust = "#173d42", "#465e60", "#11695c", "#aa4625"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 504" role="img" aria-labelledby="t d">',
           '<title id="t">Airport report times and the planned meter minute</title>',
           '<desc id="d">655 of 720 station hours had a report within five printed minutes of :45. '
           'At :46 the count fell to 429. Only 347 retained the same report across all five tap minutes.</desc>',
           '<rect width="900" height="504" rx="12" fill="#f6f9f7"/>', '<g font-family="Arial, sans-serif">']

    def text(x, y, label, size=16, color=ink, weight=400):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'fill="{color}">{escape(str(label))}</text>')

    def bar(x, y, width, color):
        out.append(f'<rect x="{x}" y="{y}" width="{width:.2f}" height="17" fill="{color}" rx="2"/>')

    text(25, 39, "A minute later, 226 fewer hours had a nearby report", 26, weight=700)
    text(25, 69, "Six Baja airports  /  15 daytime dates in November 2026  /  Within five printed minutes", 17, muted)
    text(25, 118, "At 45 past the hour", 19, weight=700)
    text(25, 144, "120 opportunities per airport", 15, muted)
    text(566, 118, "What if the tap comes early or late?", 17, weight=700)
    text(566, 144, "720 opportunities at each minute", 15, muted)
    for i, (k, label) in enumerate(STATIONS.items()):
        n, stable, _ = counts[k]
        y = 183 + i*37
        text(25, y, label)
        bar(174, y-14, 240, "#e0e7e4")
        bar(174, y-14, 2*n, "#89c9b9")
        bar(174, y-14, 2*stable, teal)
        text(426, y, f"{stable} / {n}", 15, ink)
    for i, (shift, n) in enumerate(taps.items()):
        y = 183 + i*37
        text(566, y, f":{45+shift}", 17, ink, 700 if not shift else 400)
        bar(609, y-14, 210, "#e0e7e4")
        bar(609, y-14, 210*n/720, teal if not shift else rust if shift > 0 else "#749492")
        text(829, y, n, 16, ink, 700 if not shift else 400)
    bar(25, 393, 17, teal)
    text(51, 407, "Same report at every minute from :43 to :47", 15)
    bar(398, 393, 17, "#89c9b9")
    text(423, 407, "Other matches at :45", 15)
    text(25, 445, "Of 655 matches at :45, only 347 kept the same report across all five tap times.", 17, ink, 700)
    text(25, 475, "Times describe historical reporting schedules. No campsite meter was used.", 16, muted)
    return "\n".join([*out, "</g></svg>", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    body = render()
    if args.verify:
        if OUTPUT.read_text(encoding="utf8") != body:
            raise ValueError("Clock chart differs")
    else:
        OUTPUT.write_text(body, encoding="utf8", newline="")
