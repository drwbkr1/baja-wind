"""Rebuild the two-sided wind comparison from public counts alone."""
import argparse
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "summary"
LABELS = {"tie": "Predict a tie", "usual": "Always pick the usual side",
          "hour": "Site mean by hour", "raw": "Raw IFS", "offset": "IFS + site correction",
          "clock": "Transfer with speed and time", "vector": "Transfer adding direction"}


def series(rows, history):
    pairs = {(r["a"], r["b"]): r["usual"] for r in history}
    if len(pairs) != 4 or set(pairs.values()) != {"B"}:
        raise ValueError("Review usual side and airport set")
    groups = {}
    for method in LABELS:
        group = [r for r in rows if r["issue"] == "all" and r["minutes"] == "5" and r["method"] == method]
        if len(group) != 4 or {(r["a"], r["b"]) for r in group} != pairs.keys():
            raise ValueError("Missing or repeated pair")
        for r in group:
            for s in ("a", "b"):
                hits, calls, actual, false = [int(r[s+"_"+v]) for v in ("hits", "calls", "large", "false")]
                if not (0 <= hits <= min(calls, actual) and calls == hits+false):
                    raise ValueError("Check counts")
        def total(field):
            return sum(int(r[field]) for r in group)
        if (total("matched"), total("a_large"), total("b_large")) != (299, 86, 127):
            raise ValueError("Review chart denominators")
        groups[method] = total("a_hits"), total("b_hits"), total("a_false")+total("b_false")
    return groups


def render():
    def read(name):
        with (ROOT / f"airport_{name}.csv").open(encoding="utf8", newline="") as f:
            return list(csv.DictReader(f))
    groups = series(read("turns"), read("history"))
    ink, muted, teal, rust = "#173d42", "#465e60", "#0c7062", "#a44728"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 536" role="img" aria-labelledby="t d">',
           '<title id="t">Which large wind differences did the forecasts catch?</title>',
           '<desc id="d">A site correction caught 91 usual and 32 reversed differences. '
           'Raw IFS caught 41 usual and 40 reversed differences. Counts pool four airport pairs.</desc>',
           '<rect width="920" height="536" rx="12" fill="#f6f9f7"/>', '<g font-family="Arial, sans-serif">']

    def text(x, y, label, size=16, color=ink, weight=400):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'fill="{color}">{escape(str(label))}</text>')

    text(24, 39, "Can the forecast catch a change in the usual order?", 26, weight=700)
    text(24, 69, "A hit requires the right windier airport and a predicted gap of at least 2 mph.", 17, muted)
    text(24, 115, "Prediction", 17, weight=700)
    text(284, 115, "Usual order", 17, teal, 700)
    text(284, 137, "Hits out of 127", 15, muted)
    text(554, 115, "Reversed order", 17, rust, 700)
    text(554, 137, "Hits out of 86", 15, muted)
    text(806, 115, "False calls", 16, weight=700)
    text(806, 137, "Either side", 15, muted)
    for i, (key, label) in enumerate(LABELS.items()):
        reverse, usual, false = groups[key]
        y = 174 + i*39
        text(24, y, label, weight=700 if key in ("raw", "offset") else 400)
        for x, n, d, color in ((284, usual, 127, teal), (554, reverse, 86, rust)):
            for width, fill in ((172, "#dce6e3"), (172*n/d, color)):
                out.append(f'<rect x="{x}" y="{y-14}" width="{width:.3f}" height="15" fill="{fill}"/>')
            text(x+182, y, n, 17, color, 700)
        text(824, y, false)
    text(24, 453, "Bar lengths show the fraction caught. False calls include smaller gaps and the wrong windier airport.", 16, muted)
    text(24, 481, "The usual side had more large gaps in October. November reports matched within five minutes.", 16, muted)
    text(24, 509, "299 paired hours across four airport pairs in 2026. Shared stations and weather limit generalization.", 16, muted)
    return "\n".join([*out, "</g></svg>", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    path = ROOT / "airport_turns.svg"
    body = render()
    if args.verify:
        if body != path.read_text(encoding="utf8"):
            raise ValueError("Chart changed")
    else:
        path.write_text(body, encoding="utf8", newline="")
