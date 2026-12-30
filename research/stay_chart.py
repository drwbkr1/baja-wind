"""Draw the public five-day summary using only grouped counts."""
import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent/"summary"
LABELS = {"daytime":"Daytime gain vs distance","destination":"Destination below 60",
          "already-comfortable":"Current camp already at 80+","worse-day":"One day loses over 10 points",
          "consistency":"Too few gains of 10+ points","hours":"Too few extra hours",
          "general":"General gain below 10"}


def draw(rows):
    data = {r["reason"]:(int(r["stays"]),int(r["five_after_noon"])) for r in rows if r["radius"]=="100"}
    if set(data)!=set(LABELS) or not all(0<=k<=n for n,k in data.values()):
        raise ValueError("Check reason coverage")
    total = sum(n for n,k in data.values())
    extra = sum(k for n,k in data.values())
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="876" height="462" viewBox="0 0 876 462" '
           'font-family="Arial,sans-serif" role="img" aria-labelledby="heading detail">',
           '<title id="heading">Why did the five-day planner favor staying?</title>',
           f'<desc id="detail">In {extra} of {total} stays, the alternative offered at least five extra '
           'comfortable hours with a noon setup. The chart groups stays by the first failed check.</desc>',
           '<rect width="876" height="462" fill="#f7f9f6" rx="12"/>']

    def text(x,y,s,size=16,weight=400,align="start",ink="#143e37"):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{align}" '
                   f'font-weight="{weight}" fill="{ink}">{s}</text>')

    text(22,38,"Why did the five-day planner favor staying?",27,700)
    text(22,67,f"In {extra} of {total} stays, the leading alternative offered five or more extra hours after noon setup.",18)
    text(22,111,"First failed check",16,700)
    for x,c,words in [(295,"#b3cbc6","All stays"),(464,"#14665d","Of those, 5+ extra hours")]:
        out.append(f'<rect x="{x}" y="96" width="16" height="16" rx="2" fill="{c}"/>')
        text(x+24,110,words,16,700)
    text(843,111,"5+ / all",16,700,"end")
    for i,(reason,label) in enumerate(LABELS.items()):
        y = 140+i*37
        n,k = data[reason]
        text(22,y+6,label)
        for value,color in [(n,"#b3cbc6"),(k,"#14665d")]:
            out.append(f'<rect x="295" y="{y-11}" width="{value*3.3:.1f}" height="22" fill="{color}"/>')
        text(843,y+6,f"{k} / {n}" if n else "No cases",16,700,"end")
    text(22,409,"32 starting camps · 18 forecasts · Free alternatives within 100 km in a straight line",16)
    text(22,438,"Each stay counts once. The extra hours are forecast differences. The replay did not measure actual travel.",15)
    return "\n".join(out+["</svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    args = parser.parse_args()
    with (ROOT/"stay_reasons.csv").open(encoding="utf8") as f:
        figure = draw(csv.DictReader(f))
    path = ROOT/"stay.svg"
    if args.write:
        path.write_text(figure,encoding="utf8",newline="\n")
    elif path.read_text(encoding="utf8")!=figure:
        raise ValueError("Stay chart changed")
    print("Stay chart matches public counts.")
