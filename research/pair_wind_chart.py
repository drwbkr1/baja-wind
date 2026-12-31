"""Render a station error and large-gap comparison from public tables."""
import argparse
import csv
from html import escape
from pathlib import Path

SUMMARY = Path(__file__).resolve().parent/"summary"
LABELS = {"shared":"Shared forecast","constant":"Local average","hour":"Local average by hour",
          "transfer":"Northern model","wind":"Wind and time","ocean":"Add ocean",
          "terrain_ocean":"Add ocean and terrain","three":"Average three directions",
          "opposite":"Opposite direction"}


def series(rows,sides):
    result = {}
    for r in rows:
        if r["group"]!="all":
            continue
        name = r["method"]
        pair = [s for s in sides if s["method"]==name]
        if name in result or len(pair)!=2 or {s["higher"] for s in pair}!={"airport","smn"}:
            raise ValueError("Unexpected methods")
        if any(sum(int(s[k]) for s in pair)!=int(r[k]) for k in ("large","called","hit","persistent","captured")):
            raise ValueError("Unbalanced totals")
        for s in pair:
            if not (0<=int(s["captured"])<=int(s["hit"])<=min(int(s["called"]),int(s["large"]))):
                raise ValueError("Invalid counts")
            if s["higher"]=="smn" and int(s["called"]):
                raise ValueError("Review chart subtitle")
        mae,hit,called = float(r["mae"]),int(r["hit"]),int(r["called"])
        if not (0<=mae<=2.5 and called<=80 and int(r["large"])==79 and int(r["n"])==151):
            raise ValueError("Check chart scale")
        result[name] = mae,hit,called
    if result.keys()!=LABELS.keys():
        raise ValueError("Incomplete results")
    return result


def draw(values):
    ink,muted,teal,rust = "#173d42","#465e60","#107567","#ad492c"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 540" role="img" aria-labelledby="t d">',
           '<title id="t">Wind speed differences in La Paz</title>',
           '<desc id="d">The hourly mean had the lowest mean error. All large gaps predicted the airport would be windier.</desc>',
           '<rect width="900" height="540" rx="12" fill="#f7f9f6"/>','<g font-family="Arial, sans-serif">']
    def label(x,y,value,size=16,color=ink,weight=400):
        out.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}">{escape(value)}</text>')
    def bar(x,y,w,color):
        if w>0:
            out.append(f'<rect x="{x}" y="{y-13}" width="{w:.2f}" height="14" fill="{color}"/>')
    label(25,38,"The models missed 19 hours of stronger winds at SMN",26,weight=700)
    label(25,68,"The airport reported winds at least 2 mph stronger in 60 hours. The SMN station did so in 19.",16,muted)
    label(25,111,"Prediction",17,weight=700)
    label(246,111,"Mean absolute error",17,weight=700)
    label(550,111,"Predicted gaps of at least 2 mph",17,weight=700)
    label(246,137,"0–2.5 mph   /   Lower is better",15,muted)
    bar(550,137,14,teal)
    label(570,137,"Correct",15,teal)
    bar(638,137,14,rust)
    label(658,137,"Other calls",15,rust)
    label(782,137,"Hits / calls",15,muted)
    best = min(m[0] for m in values.values())
    for i,(key,name) in enumerate(LABELS.items()):
        y = 169+36*i
        err,hit,called = values[key]
        label(25,y,name,16,ink,700 if err==best else 400)
        bar(246,y,196,"#dce6e5")
        bar(246,y,196*err/2.5,"#2c607d")
        label(454,y,f"{err:.3f}",16,ink,700 if err==best else 400)
        bar(550,y,called*2.7,rust)
        bar(550,y,hit*2.7,teal)
        label(782,y,f"{hit} / {called}" if called else "No calls")
    out.append('<path d="M25 479H875" stroke="#bbcfc9"/>')
    label(25,504,"All calls picked the airport as windier. A hit required at least 2 mph in the same direction.",16,muted)
    label(25,526,"151 paired daytime reports   /   November 9–29, 2026   /   La Paz, Mexico",15,muted)
    return "\n".join([*out,"</g>","</svg>",""])


def render():
    def read(name):
        with (SUMMARY/name).open(encoding="utf8",newline="") as f:
            return list(csv.DictReader(f))
    return draw(series(read("pair_wind.csv"),read("pair_sides.csv")))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    path = SUMMARY/"pair_wind.svg"
    text = render()
    if args.verify:
        if text!=path.read_text(encoding="utf8"):
            raise ValueError("Changed figure")
    else:
        with path.open("x",encoding="utf8",newline="") as f:
            f.write(text)
