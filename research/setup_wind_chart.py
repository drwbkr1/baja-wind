"""Show how the result of skipping a fragile drive depends on the delayed setup."""
import argparse
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent/"summary"
OUTPUT = ROOT/"setup_wind.svg"


def render():
    with (ROOT/"setup_wind_stations.csv").open(encoding="utf8",newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["early"]=="12"]
    keys = {(r["issue"],r["example"],r["late"]):r for r in rows}
    if len(rows)!=12 or len(keys)!=12:
        raise ValueError("Check station scenarios")
    ink,muted,red,green = "#153c42","#435e62","#a3461f","#00675f"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 938 558" role="img" aria-labelledby="t d">',
           '<title id="t">Would we have gained calm time by skipping these drives?</title>',
           '<desc id="d">Each row compares staying with moving when a change in wind and a delay together '
           'remove the expected gain. A one-hour delay and a three-hour delay can give opposite answers.</desc>',
           '<rect width="938" height="558" rx="12" fill="#f6f9f6"/>','<g font-family="Arial, sans-serif">']

    def text(x,y,t,size=16,color=ink,bold=False,anchor="start"):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" '
                   f'fill="{color}" text-anchor="{anchor}">{escape(str(t))}</text>')

    def line(x,y,u,v,color,width=1):
        out.append(f'<line x1="{x:.3f}" y1="{y}" x2="{u:.3f}" y2="{v}" stroke="{color}" stroke-width="{width}"/>')

    text(26,40,"Would staying have gained calm time?",28,bold=True)
    text(26,71,"Change in minutes per start if we skip drives that fail only when the delay and wind change combine.",17,muted)
    text(26,114,"Wind example",16,bold=True)
    text(26,137,"Same forecast day",15,muted)
    for x,stamp in ((420,"Noon to 1 PM"),(742,"Noon to 3 PM")):
        text(x+20,114,stamp,18,bold=True,anchor="middle")
        for n in (-20,0,20):
            text(x+5*n,139,f"{n:+d}" if n else "0",14,muted,anchor="middle")
            line(x+5*n,145,x+5*n,463,"#829d9a" if not n else "#d4dfdb",1.5 if not n else 1)
        text(x+161,139,"Skips",14,muted,True,"middle")
    for j,issue in enumerate(("monday","tuesday")):
        top = 166+j*164
        text(26,top,issue.title()+" forecast",17,bold=True)
        for i,(kind,name) in enumerate((("calmer","2 mph calmer here"),("windier","2 mph windier there"),
                                         ("split","1 mph change at each"))):
            y = top+30+38*i
            text(26,y+5,name)
            for x,late in ((420,"13"),(742,"15")):
                r = keys[issue,kind,late]
                lo,hi = (60*float(r["stay_"+s]) for s in ("low","high"))
                if not -25<=lo<=hi<=25 or r["starts"]!="40":
                    raise ValueError("Check scale and sample")
                c = red if hi<0 else green if lo>0 else muted
                a,b = x+5*lo,x+5*hi
                if hi==lo:
                    out.append(f'<circle cx="{a:.3f}" cy="{y}" r="5" fill="{c}"/>')
                else:
                    line(a,y,b,y,c,6)
                    for u in (a,b):
                        line(u,y-6,u,y+6,c,2)
                text(x+161,y+5,r["combined"],16,c,True,"middle")
        if not j:
            line(26,300,910,300,"#c7d6d2")
    text(26,493,"− Lost time by staying",16,red,True)
    text(279,493,"+ Gained time by staying",16,green,True)
    text(26,522,"Bars span missing reports. Dots show a single value. Skips count changed decisions out of 40 starts.",16,muted)
    text(26,545,"Each row reuses the same five weeks. Zero skips means both decisions were identical throughout.",15,muted)
    return "\n".join([*out,"</g></svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    figure = render()
    if args.verify:
        if figure!=OUTPUT.read_text(encoding="utf8"):
            raise ValueError("Setup chart changed")
    else:
        OUTPUT.write_text(figure,encoding="utf8",newline="")
