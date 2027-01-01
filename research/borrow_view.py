"""Build the public history comparison using only published aggregate tables."""
import argparse
import csv
from html import escape
import json
from math import isfinite

from afternoon_view import CASES, PAGE, ROOT, RUNS
from borrow_wind import MAIN, SINGLE, SHIFTS

OUTPUT = ROOT/"borrow.svg"
SAMPLES = {**CASES,**{f"site{i+1}":n for i,n in enumerate((20,20,30,30,20))}}
DISPLAY = ("all","north","south")


def check(valid):
    if not valid:
        raise ValueError("Inconsistent wind history comparison")


def read(name):
    out = {}
    with (ROOT/("borrow_"+name+".csv")).open(encoding="utf8",newline="") as f:
        for r in csv.DictReader(f):
            group = r["sector"] if r["omit"]=="none" else r["omit"]
            key = group,r["issue"],r["method"],r.get("reference","")
            check(key not in out and (r["omit"]=="none" or r["sector"]=="all"))
            check(int(r["starts"])==SAMPLES[group] and r["issue"] in RUNS)
            out[key] = r
    return out


def counts(r,n):
    x,h,u,bad = (int(r[k]) for k in ("moves","hits","open_hits","losses"))
    check(min(x,h,u,bad)>=0 and h+u+bad<=x<=n)
    return x,h,bad,u


def hours(r,net):
    a,b,c,d = [int(r[k]) for k in ("low6","high6","charged_low6","charged_high6")]
    check(a<=b)
    if "reference" not in r:
        check(0<=net<=int(r["starts"]) and -240*net<=a and b<=222*net)
    check(c==a-30*net and d==b-30*net)
    return a,b


def paired(r,after,before):
    a,b = int(r["added"]),int(r["cancelled"])
    check(0<=a<=after[0] and 0<=b<=before[0] and a-b==after[0]-before[0])
    check(after[0]+b<=int(r["starts"]))
    for i,s in enumerate(("hits","losses"),1):
        up,down = int(r["add_"+s]),int(r["drop_"+s])
        check(0<=up<=min(a,after[i]) and 0<=down<=min(b,before[i]) and up-down==after[i]-before[i])
    lo,hi = hours(r,a-b)
    check(-240*a-222*b<=lo<=hi<=222*a+240*b)
    for k in ("trip","afternoon"):
        p,q = float(r[k+"_low"]),float(r[k+"_high"])
        check(isfinite(p) and isfinite(q) and p<=q)
    return [a,b,lo,hi]


def build(full=False):
    calls,errors,changes,controls = (read(name) for name in ("calls","errors","changes","controls"))
    out = {}
    for group,n in SAMPLES.items():
        for issue in RUNS:
            main = (*MAIN,*SINGLE) if group in ("north","south") else MAIN
            totals,data = {},{}
            for method in main:
                key = group,issue,method,""
                r,e = calls.pop(key),errors.pop(key)
                v = counts(r,n)
                bounds = hours(r,v[0])
                complete = int(e["complete"])
                check(0<complete<=37*n and 0<=float(e["brier"])<=1)
                if method=="speed":
                    check(all(e[k]=="" for k in ("mae","start_flips","end_flips")))
                    mae = None
                else:
                    mae = float(e["mae"])
                    check(isfinite(mae) and mae>=0 and 0<=int(e["start_flips"])<=40*n
                          and 0<=int(e["end_flips"])<=37*n)
                totals[method] = v,bounds
                hits = int(r["missed"])+v[1]
                check(v[1]<=hits<=n-v[0]+v[1])
                if method=="raw":
                    sample = dict(starts=n,complete=complete,hits=hits)
                check(complete==sample["complete"] and hits==sample["hits"])
                data[method] = dict(counts=v,mae=mae)
                if method!="raw":
                    refs = ("raw","start") if method in ("copy","split","local_offset") else ("raw",)
                    for ref in refs:
                        change = changes.pop((group,issue,method,ref))
                        before,(lo,hi) = totals[ref]
                        diff = paired(change,v,before)
                        check(bounds[0]-hi<=diff[2]<=diff[3]<=bounds[1]-lo)
                        if ref=="raw":
                            data[method]["change"] = diff
            for method in (*SHIFTS,"reverse"):
                for ref in ("raw","third"):
                    r = controls.pop((group,issue,method,ref))
                    v = counts(r,n)
                    diff = paired(r,v,totals[ref][0])
                    if ref=="raw":
                        control = v
                        if method=="reverse":
                            data[method] = dict(counts=v,change=diff,mae=None)
                    check(control==v)
            if full or group in DISPLAY:
                out[group+"_"+issue] = dict(**sample,methods={m:data[m] for m in (*MAIN,"reverse")})
    check(not any((calls,errors,changes,controls)))
    return out


def populated():
    start,end = "/*BORROW*/","/*BORROW_END*/"
    page = PAGE.read_text(encoding="utf8")
    check(page.count(start)==page.count(end)==1)
    return (page.split(start)[0]+start+json.dumps(build(),separators=(",",":"),allow_nan=False)+
            end+page.split(end)[1])


def chart():
    data = build(True)
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="title desc" width="940" height="460" viewBox="0 0 940 460">',
             '<title id="title">What if neither station has a wind history?</title>',
             '<desc id="desc">The Monday gain for a borrowed wind correction is concentrated in the south. Leaving one endpoint out changes the sign.</desc>',
             '<rect width="940" height="460" fill="#f8f7ef"/><g font-family="Arial,sans-serif" fill="#163e3c">']
    def label(x,y,t,size=16,bold=False,anchor="start",color="#163e3c"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" text-anchor="{anchor}" fill="{color}">{escape(str(t))}</text>')
    label(26,41,"Would borrowing a wind correction help?",29,True)
    label(26,74,"Change from raw IFS in five-day light-wind hours per start. Monday forecast, noon setup.")
    def x(h):
        return 460+h*148
    for v in (-1,-.5,0,.5,1,1.5):
        px = x(v)
        color = "#92aba0" if v==0 else "#d2ded6"
        parts.append(f'<path d="M{px} 119V362" stroke="{color}" stroke-width="{2 if v==0 else 1}"/>')
        label(px,110,"0" if v==0 else f"{v:+g}".replace("-","−"),14,anchor="middle")
    label(26,110,"Borrow from a third station",16,True)
    label(905,110,"Hours per start",16,True,"end")
    for i,(key,name) in enumerate((("all","All pairs"),("north","North"),("south","South"),
                                    ("pair1","Leave out pair 1"),("site2","Leave out endpoint 2"))):
        r = data[key+"_monday"]
        n = r["starts"]
        a,b = [v/(6*n) for v in r["methods"]["third"]["change"][2:]]
        color = "#137359" if a>0 else "#a24522" if b<0 else "#42618a"
        y = 146+i*48
        label(26,y+6,f"{name} · {n} starts",17,i==0)
        parts.append(f'<path d="M{x(0)} {y}H{x((a+b)/2)}" stroke="{color}" opacity=".2" stroke-width="16"/>')
        parts.append(f'<path d="M{x(a)} {y}H{x(b)}" stroke="{color}" stroke-width="9" stroke-linecap="round"/>')
        def signed(value):
            return f"{value:+.2f}".replace("-","−") if value else "0.00"
        label(905,y+6,signed(a) if a==b else signed(a)+" to "+signed(b),17,True,"end",color)
    label(26,394,"Dark marks show the range allowed by missing reports. A stay contributes zero. The north has one pair.",16)
    label(26,435,"Baja Wind  /  November–December 2026  /  SMN, CONAGUA  /  Modified ECMWF IFS via Open-Meteo, CC BY 4.0",14)
    return "\n".join([*parts,"</g></svg>",""])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    for path,text in ((PAGE,populated()),(OUTPUT,chart())):
        if args.verify:
            check(path.read_text(encoding="utf8")==text)
        else:
            path.write_text(text,encoding="utf8",newline="")
