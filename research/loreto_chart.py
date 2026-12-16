"""Rebuild the paired hourly error figure from public totals."""
import csv
from pathlib import Path

ROOT = Path(__file__).with_name("summary")


def series():
    with (ROOT/"loreto_errors.csv").open(encoding="utf-8") as source:
        pairs = {(r["issue"], r["pair"]): r for r in csv.DictReader(source)
                 if (r["clock"], r["method"], r["targets"]) == ("scheduled", "hour", "1")}
    result = []
    for issue in ("2026-11-09", "2026-11-16", "2026-11-23", "all"):
        a, b = (pairs[issue, k] for k in ("triple_esma", "triple_ema"))
        if a["n"] != b["n"] or a["reference"] != "shared" or b["reference"] != "shared":
            raise ValueError("Check comparison group")
        result.append((issue, int(a["n"]), float(a["difference"]), float(b["difference"])))
    return result


def figure():
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="800" height="394" viewBox="0 0 800 394" '
           'role="img" aria-labelledby="title description">',
           '<title id="title">Does the hourly La Paz adjustment help in Loreto?</title>',
           '<desc id="description">For each of three weeks, predicting the airport minus station gap '
           'improves against Loreto and worsens against Bahía de Loreto.</desc>',
           '<rect width="800" height="394" fill="#fbfaf5"/>',
           '<g font-family="Arial, sans-serif" fill="#163636">']

    def text(x, y, s, size=15, weight=400, anchor="start", color="#163636"):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}" fill="{color}">{s}</text>')

    green, red = "#006b65", "#a4451d"
    text(26, 36, "Changing the station reverses the result", 26, 700)
    text(26, 64, "Change in mean absolute error versus predicting a tie, in mph. Each row uses the same hours.", 16)
    text(26, 107, "Week of", 14, 700)
    text(152, 107, "Hours", 14, 700, "end")
    text(342, 107, "Lower error · Loreto", 16, 700, "middle", green)
    text(627, 107, "Higher error · Bahía de Loreto", 16, 700, "middle", red)
    out.append('<rect x="14" y="275" width="772" height="58" rx="7" fill="#e8eee9"/>')
    for tick in (-1, -.5, 0, .5, 1):
        x = 494+190*tick
        color = "#546d65" if not tick else "#cdd7cf"
        out.append(f'<path d="M{x} 122V333" stroke="{color}"/>')
        text(x, 353, f"{tick:+g}" if tick else "0", 14, 400, "middle")
    for i, (issue, n, a, b) in enumerate(series()):
        y = 149 + 51*i
        weight = 700 if issue == "all" else 400
        text(26, y+5, "All weeks" if issue == "all" else "Nov "+str(int(issue[-2:])), 16, weight)
        text(152, y+5, n, 16, weight, "end")
        for d, color in ((a, green), (b, red)):
            end = 494 + d*190
            out.append(f'<rect x="{min(494,end):.2f}" y="{y-8}" width="{abs(190*d):.2f}" '
                       f'height="16" fill="{color}"/>')
            text(round(end)+(-9 if d < 0 else 9), y+5, f"{d:+.2f}", 15, 700,
                 "end" if d < 0 else "start", color)
    text(26, 380, "November 2026   /   Airport minus station speed   /   Values pooled by hour", 14)
    return "\n".join(out+["</g></svg>", ""])


if __name__ == "__main__":
    (ROOT/"loreto.svg").write_text(figure(), encoding="utf-8", newline="")
