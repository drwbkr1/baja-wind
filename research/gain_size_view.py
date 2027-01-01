"""Build the station trip explorer using only public summaries."""
import argparse
import csv
from html import escape
import json
from math import isfinite
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = HERE/"gain_view.html"
OUTPUT = HERE/"summary/gain_size.svg"
METHODS = ("raw","donor_rate","speed","clock","direction","geography","reverse","local_rate","local_offset")
SECTORS = ("all","north","south")
DAYS = ("monday","tuesday")
CUTS = (5,8,12)


def check(value):
    if not value:
        raise ValueError("Inconsistent station comparison")


def read(name,field):
    data = {}
    with (HERE/"summary"/("gain_"+name+".csv")).open(encoding="utf8",newline="") as f:
        for r in csv.DictReader(f):
            if r["omit"]!="none":
                continue
            k = (r["day"],r["method"],r["sector"],r[field])
            check(k not in data)
            data[k] = r
    return data


def build():
    sizes = read("size","band")
    policies = read("minimum","minimum")
    orders = read("order","sample")
    result = {}
    for day in DAYS:
        for method in METHODS:
            data = {}
            for sector,n in zip(SECTORS,(40,10,30),strict=True):
                key = day,method,sector
                groups = [sizes.pop((*key,g)) for g in ("negative","below","5-7","8-11","12+")]
                check(sum(int(r["n"]) for r in groups)==n)
                for g in groups:
                    size = int(g["n"])
                    check(size>=0 and size==sum(int(g[k]) for k in ("met","short","unresolved")))
                    check(all(isfinite(float(g[k])) if size else g[k]=="" for k in ("low","high","predicted")))
                    if size:
                        check(-40<=float(g["low"])<=float(g["high"])<=37 and -40<=float(g["predicted"])<=37)
                stats = {}
                for i,cut in enumerate(CUTS):
                    r = policies.pop((*key,str(cut)))
                    kept = groups[i+2:]
                    count = int(r["moves"])
                    check(int(r["starts"])==n and count==sum(int(g["n"]) for g in kept))
                    checks = ("met","short","unresolved","loss")
                    check(all(int(r[k])==sum(int(g[k]) for g in kept) for k in checks))
                    check(int(r["missed"])==sum(int(g["met"]) for g in groups[:i+2]))
                    pred = sum(int(g["n"])*float(g["predicted"] or 0) for g in kept)
                    # Recover the integer net count of passing ten-minute readings from each bound.
                    def reports(field):
                        value = float(r[field])*n*6
                        check(abs(value-round(value))<0.001)
                        return round(value)
                    low,high = reports("low"), reports("high")
                    check(-240*count<=low<=high<=222*count)
                    check(not count or cut-1e-6<=pred/count<=37)
                    delta = [reports(k) for k in ("change_low","change_high")]
                    check(delta[0]<=delta[1] and (cut!=5 or delta==[0,0]))
                    baseline = count if cut==5 else stats[5]["moves"]
                    check(count<=baseline and (not count or
                          max(abs(low),abs(high))<=25*6*count and pred<=25*count))
                    for k in ("low","high","change_low","change_high"):
                        cost = k.replace("low","cost_low").replace("high","cost_high")
                        moves = count-baseline if k.startswith("change") else count
                        check(reports(cost)==reports(k)-30*moves)
                    stats[cut] = dict(moves=count, met=int(r["met"]), lost=int(r["loss"]),
                                      unknown=int(r["unresolved"]), missed=int(r["missed"]),
                                      forecast=round(pred/count,6) if count else None,
                                      lo=low, hi=high, delta=delta)
                if method=="raw" and day=="monday" and sector=="all":
                    check(stats[12]["moves"]==7 and stats[12]["met"]==3 and stats[12]["lost"]==3)
                data[sector] = dict(n=n, choices=stats)
                for name in ("all","both5"):
                    r = orders.pop((*key,name))
                    results = [int(r[k]) for k in ("right","wrong","no_choice","tie","uncertain")]
                    check(sum(results)==int(r["comparisons"]) and min(results)>=0 and
                          int(r["starts"])==(n if name=="all" else stats[5]["moves"]))
                    data[sector][name] = results
            for cut in CUTS:
                a,b,c = [data[k]["choices"][cut] for k in SECTORS]
                for k in ("moves","met","lost","unknown","missed","lo","hi"):
                    check(a[k]==b[k]+c[k])
            result[day+"_"+method] = data
    check(not sizes and not policies and not orders)
    return result


def populated():
    before,left,tail = PAGE.read_text(encoding="utf8").partition("/*COUNTS*/")
    _,right,after = tail.partition("/*END*/")
    check(left and right)
    return before+left+json.dumps(build(),separators=(",",":"),allow_nan=False)+right+after


def chart():
    data = build()["monday_raw"]
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 464" width="920" height="464" role="img" aria-labelledby="title desc">',
           '<title id="title">When the forecast promised at least twelve extra hours</title>',
           '<desc id="desc">On average, the four northern drives gained hours of light wind. The three southern drives lost hours. Lines span the limits from missing reports.</desc>',
           '<rect width="920" height="464" fill="#f8f7ef"/><g font-family="Arial, sans-serif" fill="#153e3c">']
    def label(x,y,value,size=16,weight=400,anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(value)}</text>')
    def x(value):
        return round(436+11*value,2)
    label(28,46,"When a drive promised at least 12 extra hours",31,700)
    label(28,78,"Five days of light wind  /  Monday forecast  /  Mean gain over staying after noon setup",18)
    label(28,120,"Station pairs",16,700)
    label(436,120,"Hours gained or lost",16,700,"middle")
    label(890,120,"Forecast  /  Reports",16,700,"end")
    for h in (-20,-10,0,10,20):
        color = "#81958f" if h==0 else "#d2ded9"
        svg.append(f'<path d="M{x(h)} 160V352" stroke="{color}"/>')
        label(x(h),150,format(h,"+d") if h else "0",15,400,"middle")
    for i,(k,title) in enumerate((("north","North"),("south","South"),("all","Combined"))):
        row = data[k]["choices"][12]
        y = 192+64*i
        count = row["moves"]
        a,b = row["lo"]/(6*count),row["hi"]/(6*count)
        forecast = row["forecast"]
        label(28,y-1,title,20,700)
        label(28,y+19,f"{count} drives")
        color = "#a44929" if b<0 else "#0a7261"
        svg.append(f'<path d="M{x(forecast)-7} {y-10}l7 -7 7 7 -7 7z" fill="#325e95"/>')
        svg.append(f'<path d="M{x(a)} {y+11}H{x(b)}" stroke="{color}" stroke-width="7" stroke-linecap="round"/>')
        label(890,y-4,f"{forecast:+.1f} h",17,400,"end")
        text = f"{a:+.1f} h" if a==b else f"{a:+.1f} to {b:+.1f} h"
        label(890,y+19,text,17,700,"end")
    label(28,387,"Blue diamonds show forecasts. Green and rust marks span the range allowed by missing readings.")
    label(28,414,"Six reports at or below 9 mph count as one hour. One northern pair and three southern pairs were eligible.")
    label(28,443,"November–December 2026   /   SMN, CONAGUA   /   Modified ECMWF IFS via Open-Meteo, CC BY 4.0",14)
    return "\n".join([*svg,"</g></svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    for path,content in ((PAGE,populated()),(OUTPUT,chart())):
        if args.verify:
            if path.read_text(encoding="utf8")!=content:
                raise ValueError("Refresh "+path.name)
        else:
            path.write_text(content,encoding="utf8",newline="")
