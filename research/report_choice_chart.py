"""Plot the selection scenarios using only the public aggregate rates."""
import argparse
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "summary"
OUTPUT = ROOT / "report_choice.svg"
LABELS = {"available": "All matched hours", "uniform": "Half at random",
          "calm": "Calm at home", "windy": "Windy at home", "forecast": "Windy forecast"}


def render():
    with (ROOT / "choice_rates.csv").open(encoding="utf8", newline="") as src:
        rows = list(csv.DictReader(src))
    if [r["rule"] for r in rows] != list(LABELS):
        raise ValueError("Check selection rules")
    ink, muted, teal, rust = "#173d42", "#435f61", "#12675c", "#9c462a"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 488" role="img" aria-labelledby="t d">',
           '<title id="t">The same airport hours can tell opposite stories</title>',
           '<desc id="d">Recording windy conditions more often favors moving. '
           'Recording calm conditions more often favors staying. These are simulated rates.</desc>',
           '<rect width="900" height="488" rx="12" fill="#f6f9f7"/>', '<g font-family="Arial, sans-serif">']

    def text(x, y, label, size=16, color=ink, weight=400, anchor="start"):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}" fill="{color}">{escape(str(label))}</text>')

    text(24, 40, "Would moving look worthwhile?", 28, weight=700)
    text(24, 70, "Same 299 matched airport hours  /  12 five-day comparisons  /  November 2026", 17, muted)
    text(24, 117, "Reporting rule", 16, weight=700)
    text(447, 117, "Extra calm hours at the destination per 40", 16, weight=700, anchor="middle")
    text(798, 117, "At least +5", 16, weight=700, anchor="middle")
    for tick in range(-10,11,5):
        x = 447 + 23*tick
        text(x, 147, f"{tick:+}" if tick else "0", 15, muted, anchor="middle")
        out.append(f'<path d="M{x} 157v222" stroke="{muted if not tick else "#cbd9d7"}"/>')
    for i, r in enumerate(rows):
        if (r["paired"], r["windows"], r["supported"]) != ("299","12","0"):
            raise ValueError("Recheck chart description")
        value = float(r["mean_gain40"])
        if not -10 <= value <= 10 or not 0 <= int(r["above"]) <= 12:
            raise ValueError("Recheck scale")
        y = 180 + 45*i
        color = teal if value >= 0 else rust
        x = 447 + 23*value
        text(24, y+6, LABELS[r["rule"]], 17)
        out.append(f'<rect x="{min(447, x):.2f}" y="{y-11}" width="{abs(23*value):.2f}" '
                   f'height="22" rx="2" fill="{color}"/>')
        inside = abs(value) >= 5
        place_right = (value >= 0) != inside
        text(round(x)+(9 if place_right else -9), y+6, f"{value:+.1f}", 17,
             "white" if inside else color, 700, "start" if place_right else "end")
        text(798, y+6, r["above"]+" of 12", 17, weight=700, anchor="middle")
    text(24, 414, "The last three rules make a report four times as likely when the condition holds.", 16, muted)
    text(24, 441, "Each comparison gets equal weight. Calm means wind at or below 9 mph.", 16, muted)
    text(24, 468, "No comparison guaranteed five extra calm hours once missing hours were included.", 16, ink, 700)
    return "\n".join([*out, "</g></svg>", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    body = render()
    if args.verify:
        if OUTPUT.read_text(encoding="utf8") != body:
            raise ValueError("Selection chart changed")
    else:
        OUTPUT.write_text(body, encoding="utf8", newline="")
