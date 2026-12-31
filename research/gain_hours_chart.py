"""Build the hourly overlap figure from the public five-day counts."""
import argparse
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "summary"
OUTPUT = ROOT/"gain_hours.svg"


def render():
    with (ROOT/"gain_persistence.csv").open(encoding="utf8",newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["scope"]=="free" and r["first_day"]=="1"]
    if [int(r["setup"]) for r in rows]!=[9,12,15] or any(int(r["comparable"])!=21 for r in rows):
        raise ValueError("Review five-day comparisons")
    ink,muted,green,rust,blue = "#173d42","#435f61","#11675c","#ffcf9c","#afd6f0"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 510" role="img" aria-labelledby="t d">',
           '<title id="t">Which extra hours still favor moving?</title>',
           '<desc id="d">Across 21 five-day comparisons, most extra hours returned in the next forecast. '
           'The orange portion dropped out. The blue portion appeared only in the update.</desc>',
           '<rect width="900" height="510" rx="12" fill="#f6f9f7"/>','<g font-family="Arial, sans-serif">']

    def text(x,y,label,size=16,color=ink,weight=400,anchor="start"):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}" fill="{color}">{escape(str(label))}</text>')

    def rect(x,y,w,h,color):
        out.append(f'<rect x="{x:.2f}" y="{y}" width="{w:.2f}" height="{h}" fill="{color}"/>')

    text(26,39,"Which extra hours still favor moving?",27,weight=700)
    text(26,68,"21 five-day comparisons   /   Free camps   /   December 2026 forecast receipts",17,muted)
    for x,label,color in ((26,"Both forecasts",green),(249,"Saved forecast only",rust),(509,"Next forecast only",blue)):
        rect(x,94,18,18,color)
        text(x+27,109,label)
    for x,label in ((26,"Setup"),(126,"Forecast"),(220,"Comfortable hours available only by moving"),(800,"Total")):
        text(x,152,label,16,weight=700)
    for i,r in enumerate(rows):
        kept,gone,new = (int(r[k]) for k in ("kept","gone","new"))
        if kept+gone!=int(r["original"]) or not 0<kept<=400-max(gone,new):
            raise ValueError("Check hour counts")
        y = 186+i*87
        text(26,y+17,("9 AM","Noon","3 PM")[i],18,weight=700)
        for j,(key,n,color) in enumerate((("Saved",gone,rust),("Next",new,blue))):
            base = y+32*j
            text(126,base+5,key)
            rect(220,base-13,1.4*kept,26,green)
            rect(220+1.4*kept,base-13,1.4*n,26,color)
            text(220+.7*kept,base+5,kept,16,"white",700,"middle")
            text(220+1.4*kept+.7*n,base+5,n,16,ink,700,"middle")
            text(822,base+5,kept+n,17,ink,700,"middle")
    text(26,449,"Compare one setup time at a time. The same forecasts and routes appear in all three rows.",16,muted)
    text(26,477,"These totals count only gains. Subtract hours that favor staying to find the net benefit.",16,ink,700)
    return "\n".join([*out,"</g></svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    body = render()
    if args.verify:
        if OUTPUT.read_text(encoding="utf8")!=body:
            raise ValueError("Gain figure changed")
    else:
        OUTPUT.write_text(body,encoding="utf8",newline="")
