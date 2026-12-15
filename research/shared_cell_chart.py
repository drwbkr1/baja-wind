"""Draw a report-gap figure using only the two published aggregate tables."""
import csv
from pathlib import Path

ROOT = Path(__file__).with_name("summary")
LABELS = {"shared": "Shared forecast", "both": "Terrain and ocean", "opposite": "Opposite bearing",
          "constant": "Local average", "hour": "Local average by hour"}


def read(name):
    with (ROOT/("shared_" + name + ".csv")).open(encoding="utf-8") as stream:
        return [r for r in csv.DictReader(stream) if r["week"] == "all" and r["targets"] == "1"]


def build():
    clocks = ("scheduled", "exact")
    obs, scores = read("observed"), read("scores")
    reports = {r["clock"]: r for r in obs}
    errors = {(r["clock"], r["method"]): float(r["mae"]) for r in scores}
    if len(obs) != 2 or len(scores) != 10 or set(reports) != set(clocks) or len(errors) != 10:
        raise ValueError("Review pooled hourly tables")
    ink, sea, rust, muted = "#173937", "#056758", "#9e472d", "#465d60"
    items = []
    desc = []
    def label(x, y, content, size=16, weight=400, color=ink, anchor="start"):
        items.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" '
                     f'text-anchor="{anchor}">{content}</text>')

    def rect(x, y, width, height, color):
        items.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="{color}"/>')

    rect(0, 0, 760, 524, "#faf9f4")
    label(24, 31, "LA PAZ    /    NOVEMBER 9–29, 2026    /    ONE FORECAST POINT", 13, 700, sea)
    label(24, 68, "How far apart were the wind reports?", 27, 700)
    for x, color, title in ((24, rust, "SMN higher by 2+ mph"), (258, "#d4dfdb", "Less than 2 mph apart"),
                             (484, sea, "Airport higher by 2+ mph")):
        rect(x, 90, 14, 14, color)
        label(x+21, 103, title, 15, 500)
    for i, clock in enumerate(clocks):
        y = 122 + i*43
        row = reports[clock]
        n, smn, airport = (int(row[k]) for k in ("paired", "smn_by_2", "airport_by_2"))
        if min(smn, n-airport-smn, airport) <= 0:
            raise ValueError("Review gap bins")
        title = ["Within 5 min", "Same minute"][i]
        label(24, y+21, f"{title}  ·  {n}", 16, 600)
        desc.append(f"{title}, {n} pairs. SMN higher by 2 mph or more in {smn}, airport in {airport}.")
        x = 193
        for count, color in ((smn, rust), (n-airport-smn, "#d4dfdb"), (airport, sea)):
            w = round(540*count/n, 2)
            rect(x, y, w, 30, color)
            label(x+w/2, y+21, count, 16, 700, "white" if color in (sea, rust) else ink, "middle")
            x += w
    label(24, 239, "How well could we predict the difference?", 23, 700)
    label(24, 265, "Mean absolute error in mph. Lower is better.", 16, 400, muted)
    for j, title in enumerate(("Within 5 min", "Same minute")):
        label(247+j*256, 298, title, 16, 700, sea)
    for i, (key, title) in enumerate(LABELS.items()):
        y = 311 + 31*i
        label(24, y+15, title, 16)
        values = [errors[clock, key] for clock in clocks]
        desc.append(f"{title} had errors of {values[0]:.3f} and {values[1]:.3f} mph.")
        for j, value in enumerate(values):
            if not 0 <= value <= 2.5:
                raise ValueError("Review axis bounds")
            x = 247+j*256
            rect(x, y+2, 172, 14, "#e4e9e4")
            rect(x, y+2, round(172*value/2.5, 2), 14, sea if i > 2 else "#537681")
            label(x+182, y+15, f"{value:.3f}", 16, 700)
    rect(24, 473, 710, 1, "#b7cec5")
    label(24, 500, "The two local averages require past readings at both sites. All rows use the same pair.", 15, 400, muted)
    return "\n".join(['<svg xmlns="http://www.w3.org/2000/svg" width="760" height="524" viewBox="0 0 760 524" '
                      'font-family="Arial,sans-serif" role="img" aria-labelledby="title desc">',
                      '<title id="title">One La Paz forecast point, two wind reports</title>',
                      '<desc id="desc">'+" ".join(desc)+'</desc>', *items, "</svg>", ""])


if __name__ == "__main__":
    (ROOT/"shared_cell.svg").write_text(build(), encoding="utf-8", newline="\n")
