"""Render the autumn timing comparison from the public table alone."""
import csv
from pathlib import Path

ROOT = Path(__file__).with_name("summary")
LABELS = {"raw": "Unadjusted IFS", "direction": "Direction model",
          "both": "Direction + geography", "offset": "Local bias correction",
          "station_hour": "Local mean by hour", "never": "Never predict a spell"}


def counts(row):
    n, y, p, hit, close, missed, false, clear = (
        int(row[k]) for k in ("n", "observed", "predicted", "both", "within_one", "missed", "false_call", "clear"))
    if (n != 85 or y != 33 or not 0 <= close <= hit <= y or hit+missed != y or hit+false != p
            or not 0 <= false <= n-y or false+clear != n-y):
        raise ValueError("Unexpected event counts")
    return close, hit-close, missed, false


def build():
    with (ROOT/"spells.csv").open(encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if (r["days"], r["panel"], r["reference"], r["subset"])
                == ("1", "six", "nominal", "all")]
    data = {r["method"]: counts(r) for r in rows}
    if len(rows) != len(LABELS) or data.keys() != LABELS.keys():
        raise ValueError("Missing or duplicate daily method")
    desc = []
    for key, label in LABELS.items():
        close, far, missed, false = data[key]
        desc.append(f"{label} had {close} starts within one hour, {far} farther off, {missed} misses and {false} false calls.")
    ink, muted = "#193836", "#465f5d"
    colors = ("#12675f", "#f4c572", "#d5dfdf", "#a14832")
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="758" height="508" viewBox="0 0 758 508" '
           'font-family="Arial,sans-serif" role="img" aria-labelledby="title desc">',
           '<title id="title">Timing the first windy stretch across 85 station days</title>',
           '<desc id="desc">33 days had a stretch. 52 did not. '+" ".join(desc)+'</desc>',
           '<rect width="758" height="508" fill="#faf9f4"/>']

    def text(x, y, label, size=15, weight=400, color=ink, anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}">{label}</text>')

    def bar(x, y, w, color, height=28):
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{height}" fill="{color}"/>')

    text(22, 28, "BAJA    /    NOVEMBER 2026    /    SIX STATIONS", 13, 700, colors[0])
    text(22, 64, "Did the forecast catch the first windy stretch?", 27, 700)
    text(22, 93, "A stretch starts with two consecutive hourly readings above 9 mph.", 17)
    for x, color, name in zip((22, 204, 429, 564), colors,
                              ("Within one hour", "Over one hour off", "Missed", "False call"), strict=True):
        bar(x, 117, 14, color, 14)
        text(x+21, 130, name, 15, 600)
    text(217, 166, "33 days with a stretch", 16, 700)
    text(560, 166, "52 days without", 16, 700)
    for i, (method, label) in enumerate(LABELS.items()):
        y = 179 + i*42
        text(22, y+20, label, 16, 500)
        x = 217
        for j, count in enumerate(data[method][:3]):
            if count:
                width = count*9
                bar(x, y, width, colors[j])
                text(x+width/2, y+20, count, 15, 700, ink if j else "white", "middle")
                x += width
        false = data[method][3]
        bar(560, y, 156, "#ede7de")
        bar(560, y, false*3, colors[3])
        text(570+false*3, y+20, false, 15, 700)
    bar(22, 431, 694, "#ccd9d4", 1)
    text(22, 456, "Each bar covers the full count above it. Five of 90 station days lacked a complete record.", 15, 400, muted)
    text(22, 482, "Three issue weeks. Sustained speed only. Local models need history at the target station.", 15, 400, muted)
    return "\n".join([*svg, "</svg>", ""])


if __name__ == "__main__":
    (ROOT/"spells.svg").write_text(build(), encoding="utf-8", newline="\n")
