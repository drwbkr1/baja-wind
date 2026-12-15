"""Draw the three-hour comparison from public counts alone."""
import csv
from pathlib import Path

ROOT = Path(__file__).with_name("summary")
LABELS = {"raw": "Unadjusted IFS", "direction": "Wind direction", "both": "Direction and geography",
          "offset": "Station bias correction", "station_hour": "Typical speed by hour",
          "frequency": "Past frequency by hour"}
OUTCOMES = [("Confirmed", "#00675c"), ("Lead under 3 h", "#f5cd78"),
            ("Wrong station", "#9b3c2c"), ("No call", "#dfe6e7")]


def counts(row):
    n, signals, confirmed, worse = (int(row[k]) for k in ("n", "signals", "confirmed", "worse"))
    if n != 14 or not (0 <= confirmed <= signals <= n and 0 <= worse <= signals - confirmed):
        raise ValueError("Unexpected signal counts")
    if int(row["reference_tie"]) or int(row["both_tie"]):
        raise ValueError("Tied references need a separate category")
    return confirmed, signals - confirmed - worse, worse, n - signals


def build():
    with (ROOT / "sampling_methods.csv").open(encoding="utf-8") as source:
        selected = [r for r in csv.DictReader(source) if r["panel"] == "six" and r["region"] == "all"
                    and r["support"] == "complete" and r["clock"] == "forward"]
    data = {r["method"]: counts(r) for r in selected}
    if len(selected) != len(LABELS) or data.keys() != LABELS.keys():
        raise ValueError("Missing or repeated forecasts")

    ink, muted = "#143938", "#435d61"
    descriptions = []
    for method, name in LABELS.items():
        right, short, wrong, none = data[method]
        descriptions.append(f"{name} had {right} confirmed, {short} short, {wrong} wrong and {none} no call.")
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="492" height="630" viewBox="0 0 492 630" '
           'role="img" aria-labelledby="title desc" font-family="Arial,sans-serif">',
           '<title id="title">Predicted gains of at least three hours in 14 station comparisons</title>',
           '<desc id="desc">Six readings per hour, sustained speed at or below 9 mph. '
           + " ".join(descriptions) + '</desc>',
           '<rect width="492" height="630" fill="#fbfbf7"/>']

    def text(x, y, value, size=16, weight=400, color=ink, anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                   f'font-weight="{weight}" text-anchor="{anchor}">{value}</text>')

    def box(x, y, width, height, color):
        svg.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="{color}"/>')

    text(22, 28, "BAJA   /   NOVEMBER 2026   /   STATION STUDY", 13, 700, "#00675c")
    text(22, 64, "Did the three-hour lead hold?", 27, 700)
    text(22, 91, "Each row covers 14 three-day comparisons.", 17)
    text(22, 114, "Six readings per hour, counting speeds up to 9 mph.", 16, 400, muted)
    for (label, color), x in zip(OUTCOMES, [22, 136, 277, 409], strict=True):
        box(x, 137, 13, 13, color)
        text(x + 18, 149, label, 14, 600)

    for i, (method, label) in enumerate(LABELS.items()):
        y = 206 + i * 58 + (35 if i >= 3 else 0)
        if i in (0, 3):
            text(22, y - 25, "NO LOCAL WIND HISTORY" if i == 0 else "USES LOCAL WIND HISTORY",
                 13, 700, "#00675c")
        text(22, y, label, 17, 600)
        x = 22
        for j, n in enumerate(data[method]):
            if n:
                width = n * 32
                box(x, y + 7, width, 24, OUTCOMES[j][1])
                text(x + width // 2, y + 25, n, 16, 700, "white" if j in (0, 2) else ink, "middle")
                x += width

    text(22, 594, "No call means the forecast gap was under three hours.", 15, 400, muted)
    text(22, 615, "This speed test excludes gusts, travel and setup.", 15, 400, muted)
    return "\n".join(svg + ["</svg>", ""])


if __name__ == "__main__":
    (ROOT / "sampling.svg").write_text(build(), encoding="utf-8", newline="\n")
