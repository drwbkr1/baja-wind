"""Render the network timing comparison using only public weekly counts."""
import argparse
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "summary"
OUTPUT = ROOT / "meter_networks.svg"
LABELS = {"SMN": "SMN", "SEMAR": "SEMAR", "IEM": "Airports"}


def totals(rows):
    result = {}
    if len(rows) != 108:
        raise ValueError("Check station weeks")
    for name in LABELS:
        sites = {r["station"] for r in rows if r["network"] == name}
        if len(sites) != 6:
            raise ValueError("Expected six sites per network")
        for mark in ("40", "45"):
            group = [r for r in rows if r["network"] == name and r["mark"] == mark]
            if {(r["station"], r["week"]) for r in group} != {
                    (k, f"2026-12-{d:02d}") for d in (1, 8, 15) for k in sites}:
                raise ValueError("Missing date")
            for r in group:
                if not (int(r["hours"]) == 40 and 0 <= int(r["exact"]) <= int(r["strict"]) <=
                        int(r["matched"]) <= 40 and 0 <= int(r["stable"]) <= int(r["matched"]) and
                        int(r["preset"]) == int(mark == ("40" if name == "SMN" else "45"))):
                    raise ValueError("Inconsistent timing counts")
            result[name, mark] = tuple(sum(int(r[k]) for r in group)
                                       for k in ("matched", "exact", "stable", "equidistant"))
    if result["SMN", "45"][3] != 683 or result["IEM", "45"][0] != 668:
        raise ValueError("Review figure description")
    return result


def render():
    with (ROOT / "network_hours.csv").open(encoding="utf8", newline="") as f:
        counts = totals(list(csv.DictReader(f)))
    ink, muted, teal, light = "#173d42", "#435f61", "#12675c", "#8fcbbf"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 534" role="img" aria-labelledby="t d">',
           '<title id="t">Two reading times across three Baja reporting networks</title>',
           '<desc id="d">At :45, SMN reports tied in 683 hours, while airports had 668 matches. '
           'At :40, the SMN matches were exact. SEMAR aligned exactly at :45.</desc>',
           '<rect width="900" height="534" rx="12" fill="#f6f9f7"/>', '<g font-family="Arial, sans-serif">']

    def text(x, y, value, size=16, color=ink, weight=400):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'fill="{color}">{escape(str(value))}</text>')

    def bar(x, y, width, color):
        if width:
            out.append(f'<rect x="{x}" y="{y}" width="{width:.3f}" height="17" fill="{color}" rx="1"/>')

    text(24, 39, "Which time lines up more often, :40 or :45?", 26, weight=700)
    text(24, 68, "December 2026    /    720 daytime hours per network    /    Six stations each", 17, muted)
    bar(24, 94, 17, teal)
    text(50, 108, "Exact printed minute", 15)
    bar(233, 94, 17, light)
    text(260, 108, "Other unique matches within five minutes", 15)
    for x, title in ((24, "Network"), (130, "Minute"), (234, "Matched hours"), (636, "Total"),
                     (715, "Exact"), (798, "Stable")):
        text(x, 153, title, 16, ink, 700)
    for i, ((name, mark), (n, exact, stable, ties)) in enumerate(counts.items()):
        y = 190 + (i//2)*93 + (i%2)*34
        if not i%2:
            text(24, y, LABELS[name], 17, weight=700)
        chosen = mark == ("40" if name == "SMN" else "45")
        text(132, y, ":"+mark+(" auto" if chosen else ""), 16, teal if chosen else muted, 700 if chosen else 400)
        bar(234, y-14, 378, "#e0e7e4")
        bar(234, y-14, 378*n/720, light)
        bar(234, y-14, 378*exact/720, teal)
        for x, value in ((636, n), (715, exact), (798, stable)):
            text(x, y, value, 16, ink, 700 if chosen else 400)
    text(24, 457, "Stable means every tap within two whole minutes of the target found the same report.", 16, muted)
    text(24, 485, "At :45, 683 SMN hours had two equally close reports. The study rejected both.", 16, ink, 700)
    text(24, 511, "A timing match cannot tell us how well a station represents a campsite.", 16, muted)
    return "\n".join([*out, "</g></svg>", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    body = render()
    if args.verify:
        if OUTPUT.read_text(encoding="utf8") != body:
            raise ValueError("Network timing chart changed")
    else:
        OUTPUT.write_text(body, encoding="utf8", newline="")
