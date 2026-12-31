"""Compare the same shorter-drive cases across four national road tests."""
import argparse
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent/"summary"
OUTPUT = ROOT/"road_gaps.svg"


def render():
    with (ROOT/"road_gaps_trips.csv").open(encoding="utf8",newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["sample"]=="shorter"]
    counts = {(r["example"],r["category"]):int(r["cases"]) for r in rows}
    ink,muted,green,rust = "#123e44","#416065","#006c63","#a94422"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 407" role="img" aria-labelledby="t d">',
           '<title id="t">Could a shorter drive work on the map?</title>',
           '<desc id="d">All four road tests fit one of seven moves with calmer wind here, none of ten with '
           'stronger wind there and two of nine with wind changes at both camps.</desc>',
           '<rect width="920" height="407" rx="12" fill="#f5f9f7"/>','<g font-family="Arial, sans-serif">']

    def text(x,y,t,size=16,color=ink,bold=False):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" '
                   f'fill="{color}">{escape(str(t))}</text>')

    text(25,43,"Could a shorter drive work on the map?",29,bold=True)
    text(25,76,"Each mark represents a proposal that could qualify again if the drive were short enough.",18,muted)
    text(25,120,"Wind example",17,bold=True)
    text(282,120,"All four road tests within the limit",17,bold=True)
    text(679,120,"All four over",17,bold=True)
    for i,(key,label) in enumerate((("calmer","2 mph calmer here"),("windier","2 mph windier there"),
                                    ("split","1 mph change at each"))):
        n,ok,over = [counts[key,k] for k in ("all","within","over")]
        if not 0<n<=10 or n!=ok+over or counts[key,"missing"] or counts[key,"mixed"]:
            raise ValueError("Update graphic for incomplete or mixed results")
        y = 163+60*i
        text(25,y+5,label,18)
        text(282,y+5,f"{ok} of {n}",19,green,True)
        text(680,y+5,f"{over} of {n}",19,rust,True)
        for j in range(n):
            x = 379+27*j
            if j<ok:
                out.append(f'<circle cx="{x}" cy="{y}" r="10" fill="{green}"/>')
            else:
                out.append(f'<rect x="{x-9}" y="{y-9}" width="18" height="18" rx="2" fill="{rust}"/>')
    text(25,342,"Dots fit. Squares exceed the one-way wind limit even when unpaved roads are allowed.",17,ink)
    text(25,368,"Both approaches count as straight lines. A match cannot confirm a drivable route.",16,muted)
    text(25,391,"Noon setup. The examples overlap. Fuente: INEGI, Red Nacional de Caminos 2026.",15,muted)
    return "\n".join([*out,"</g></svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    figure = render()
    if args.verify:
        if figure!=OUTPUT.read_text(encoding="utf8"):
            raise ValueError("Changed road comparison")
    else:
        OUTPUT.write_text(figure,encoding="utf8",newline="")
