"""Plot two different tests of the same geographic features from the public summaries."""
import argparse
import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent/"summary"
OUTPUT = ROOT/"bearing_control.svg"


def turns(table):
    with (ROOT/("bearing_"+table+".csv")).open(encoding="utf8",newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["issue"]=="tuesday" and r["donors"]=="all"
                and r["turn_deg"] and not r["method"].startswith(("hill_","sea_"))]
    if len(rows)!=16 or any(float(r["turn_deg"])!=i*22.5 for i,r in enumerate(rows)):
        raise ValueError("Incomplete joint rotation")
    return rows


def render():
    scores,drives = turns("scores"),turns("drives")
    ink,muted,teal,rust = "#143b40","#435e63","#006b66","#9b4318"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 668" role="img" aria-labelledby="t d">',
           '<title id="t">Similar forecast errors, different decisions</title>',
           '<desc id="d">Two adjacent map rotations had almost identical error on Tuesday. '
           'Their decisions produced very different amounts of calm time after travel. '
           'The bars show uncertainty from missing observations.</desc>',
           '<rect width="960" height="668" rx="14" fill="#f6f9f6"/>','<g font-family="Arial, sans-serif">']

    def label(x,y,text,size=16,color=ink,bold=False,anchor="start"):
        out.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{700 if bold else 400}" '
                   f'text-anchor="{anchor}">{escape(str(text))}</text>')

    def line(x,y,u,v,color,width=1):
        out.append(f'<line x1="{x}" y1="{y:.2f}" x2="{u}" y2="{v:.2f}" stroke="{color}" stroke-width="{width}"/>')

    def top(v):
        return 134+(.65-v)*510

    def bottom(v):
        return 470-34*v

    def color(i):
        return teal if i==8 else rust if i==9 else muted

    label(30,42,"Nearly the same forecast error, very different drives",29,bold=True)
    label(30,73,"Tuesday updates   /   All training stations   /   Four pairs over five weeks   /   Both map features",17,muted)
    label(30,114,"Error in the predicted advantage",19,bold=True)
    label(928,114,"Mean squared error  ·  Lower is better",16,muted,anchor="end")
    label(30,350,"Calm hours gained per start after travel",19,bold=True)
    label(928,350,"Compared with staying  ·  Higher is better",16,muted,anchor="end")
    for i in (8,9):
        for y,h in ((127,172),(367,196)):
            out.append(f'<rect x="{72+54*i}" y="{y}" width="40" height="{h}" rx="5" '
                       f'fill="{color(i)}" fill-opacity=".09"/>')
    for v in (.65,.55,.45,.35):
        y = top(v)
        label(57,round(y)+5,f"{v:.2f}",15,muted,anchor="end")
        line(70,y,924,y,"#ccd9d7")
    for v in (2,1,0,-1,-2):
        y = bottom(v)
        label(57,y+5,("+" if v>0 else "")+str(v),15,muted,anchor="end")
        line(70,y,924,y,muted if not v else "#ccd9d7",1.7 if not v else 1)
    for i in range(1,len(scores)):
        x = 92+54*i
        line(x-54,top(float(scores[i-1]["mse"])),x,top(float(scores[i]["mse"])),"#8ba3a2",2)
    for i,(s,d) in enumerate(zip(scores,drives,strict=True)):
        x = 92+54*i
        v = float(s["mse"])
        lo,hi = float(d["low"]),float(d["high"])
        if s["method"]!=d["method"] or not .35<=v<=.65 or not -2.7<=lo<=hi<=3:
            raise ValueError("Check the figure scale or bearing")
        out.append(f'<circle cx="{x}" cy="{top(v):.2f}" r="6" fill="{color(i)}"/>')
        a,b = bottom(lo),bottom(hi)
        line(x,a,x,b,color(i),5)
        for y in (a,b):
            line(x-7,y,x+7,y,color(i),2.5)
        label(x,586,f"{i*22.5:g}°",14,color(i),i in (0,8,9),"middle")
        if i in (8,9):
            label(x+(-4 if i==8 else 4),round(top(v))-15,f"{v:.4f}",14,color(i),True,"middle")
            label(x,round(b)-11,f"{lo:.2f}–{hi:.2f}",15,color(i),True,"middle")
    label(30,620,"Map rotation clockwise from the forecast wind source. 0° looks upwind. 180° looks downwind.",16,bold=True)
    label(30,647,"Bars span the possible results of missing reports across 40 starts. These are historical station comparisons.",16,muted)
    return "\n".join([*out,"</g></svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    body = render()
    if args.verify:
        if OUTPUT.read_text(encoding="utf8")!=body:
            raise ValueError("Bearing figure changed")
    else:
        OUTPUT.write_text(body,encoding="utf8",newline="")
