"""Show six-hour coverage after station downloads, keeping unresolved cases visible."""
import argparse
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent/"summary"
OUTPUT = ROOT/"report_lag.svg"


def render():
    with (ROOT/"report_lag_windows.csv").open(encoding="utf8",newline="") as f:
        rows = {r["result"]:r for r in csv.DictReader(f) if r["sample"]=="all" and r["rule"]=="over_6h"}
    if int(rows["unknown"]["downloads"]):
        raise ValueError("Show missing clocks separately")
    ink,muted,teal,rust,amber = "#143d42","#405f63","#006b60","#a54324","#945b05"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 416" role="img" aria-labelledby="t d">',
           '<title id="t">What happened in the next six hours?</title>',
           '<desc id="d">Three delayed downloads preceded empty windows. One had no follow-up. '
           'The other files preceded 31 full and two partial windows, with five unresolved.</desc>',
           '<rect width="900" height="416" rx="12" fill="#f4f8f6"/><g font-family="Arial, sans-serif">']

    def text(x,y,value,size=16,color=ink,bold=False):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                   f'font-weight="{700 if bold else 400}">{escape(str(value))}</text>')

    text(28,43,"What happened in the next six hours?",30,bold=True)
    text(28,76,"Each mark is one station download. A later file lets us check whether wind reports arrived.",18,muted)
    for x,heading in [(28,"Report age at download"),(296,"No hours"),(433,"1–5 hours"),(586,"All six"),(747,"Unresolved")]:
        text(x,123,heading,17,bold=True)
    for i,(key,title) in enumerate((("signal","Over 6 hours"),("quiet","6 hours or less"))):
        row = rows[key]
        counts = tuple(int(row[name]) for name in ("empty","partial","full","unresolved"))
        if counts!=[(3,0,0,1),(0,2,31,5)][i] or sum(counts)!=int(row["downloads"]):
            raise ValueError("Review caption and layout")
        y = 161+70*i
        text(28,y,title,19,bold=True)
        text(28,y+23,row["downloads"]+" downloads",16,muted)
        for x,color,n in zip([296,433,586,747],[rust,amber,teal,muted],counts,strict=True):
            text(x,y,n,20,color,True)
            for j in range(n):
                cx,cy = x+6+17*(j%8),y+20+17*(j//8)
                if color==muted:
                    out.append(f'<circle cx="{cx}" cy="{cy}" r="5" stroke="{color}" stroke-width="2" fill="none"/>')
                else:
                    out.append(f'<circle cx="{cx}" cy="{cy}" r="6" fill="{color}"/>')
    out.append('<path d="M28 325H872" stroke="#bbcfc9"/>')
    text(28,354,"All four delayed files came from one station during the same gap.",19,bold=True)
    text(28,380,"An hour counts if it contains a usable speed. A report can arrive days after the weather occurred.",16,muted)
    text(28,402,"Six core stations, December 14–20, 2026. Follow-up closes December 21 at 00 UTC.",16,muted)
    return "\n".join([*out,"</g></svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    figure = render()
    if args.verify:
        if figure!=OUTPUT.read_text(encoding="utf8"):
            raise ValueError("Changed report lag figure")
    else:
        OUTPUT.write_text(figure,encoding="utf8",newline="")
