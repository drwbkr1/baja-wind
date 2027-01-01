"""Public, offline comparison of station decisions with and without the majority test."""
import argparse
import csv
import json
from html import escape
from math import isfinite

from gain_size_view import DAYS, HERE, METHODS, PAGE, check

OUTPUT = HERE/"summary/better_days.svg"
RULES = ("stay","hours","half","majority","mean","largest","relaxed","planner",*METHODS)
REFS = {"planner":("relaxed","hours"),"majority":("hours","half","mean","largest")}
OMIT = {**{f"week{i}":32 for i in range(1,6)},**{f"pair{i}":30 for i in range(1,5)}}


def read(kind,fields):
    data = {}
    with (HERE/"summary"/f"better_{kind}.csv").open(encoding="utf8",newline="") as f:
        for row in csv.DictReader(f):
            key = tuple(row[k] for k in ("issue","days","sector","omit",*fields))
            check(key not in data)
            data[key] = row
    return data


def reports(row,n,cost):
    """Represent net hours as signed counts of ten-minute reports, including cost."""
    def value(k):
        a = float(row[k])*n*6
        check(isfinite(a) and abs(a-round(a))<.001)
        return round(a)
    lo,hi = value("low"),value("high")
    check(lo<=hi)
    if cost is not None:
        check(value("cost_low")==lo-30*cost and value("cost_high")==hi-30*cost)
    return [lo,hi]


def stats(row,n,days,totals=False):
    m,hit,short,open_,loss = [int(row[k]) for k in ("moves","met","short","unresolved","loss")]
    check(n==int(row["starts"]) and 0<=loss<=short and min(hit,open_)>=0 and
          hit+short+open_==m<=n)
    lo,hi = reports(row,1 if totals else n,None if totals else m)
    check(-48*days*m<=lo<=hi<=(48*days-18)*m)
    return dict(moves=m,hit=hit,loss=loss,open=open_,lo=lo,hi=hi)


def build():
    rules = read("days",("rule",))
    effects = read("effects",("rule","reference"))
    vetoes = read("veto",("group",))
    data = {}
    for issue in DAYS:
        for days in range(2,6):
            groups = dict(all=40,north=10,south=30)
            if (issue,days)==("monday",4):
                groups.update(OMIT)
            for group,n in groups.items():
                sector,omit = ("all",group) if group in OMIT else (group,"none")
                key = issue,str(days),sector,omit
                rows = {k:rules.pop((*key,k)) for k in RULES}
                policies = {k:stats(r,n,days) for k,r in rows.items()}
                possible = int(rows["stay"]["missed"])
                check(policies["stay"]["moves"]==0 and 0<=possible<=n)
                for k,r in rows.items():
                    check(0<=int(r["missed"])==possible-policies[k]["hit"])
                raw = {k:vetoes.pop((*key,k)) for k in ("alone","all","tie","earlier")}
                veto = {k:stats(v,n,days,True) for k,v in raw.items()}
                for k,r in raw.items():
                    m = veto[k]["moves"]
                    check(int(bool(m))<=int(r["pairs"])<=min(4,m))
                    check(int(bool(m))<=int(r["weeks"])<=min(5,m))
                check(veto["tie"]["moves"]<=veto["alone"]["moves"]<=veto["all"]["moves"])
                check(veto["earlier"]["moves"]<=veto["alone"]["moves"])
                check(days%2==0 or veto["tie"]["moves"]==0)
                item = dict(n=n,ties=veto["tie"]["moves"],earlier=veto["earlier"]["moves"])
                for rule,ref in REFS.items():
                    for baseline in ref:
                        row = effects.pop((*key,rule,baseline))
                        a,b = policies[rule],policies[baseline]
                        added,dropped = int(row["added"]),int(row["dropped"])
                        check(int(row["starts"])==n and 0<=added<=a["moves"] and 0<=dropped<=b["moves"])
                        check(added-dropped==a["moves"]-b["moves"])
                        lo,hi = reports(row,n,added-dropped)
                        check(a["lo"]-b["hi"]<=lo<=hi<=a["hi"]-b["lo"])
                        if baseline!=ref[0]:
                            continue
                        v = "alone" if rule=="planner" else "all"
                        drop = veto[v]
                        check(added==0 and [lo,hi]==[-drop["hi"],-drop["lo"]])
                        check(all(b[k]-a[k]==drop[k] for k in ("moves","hit","loss","open")))
                        item[rule] = dict(on=a,off=b,lo=lo,hi=hi,pairs=int(raw[v]["pairs"]),
                                          weeks=int(raw[v]["weeks"]))
                data[f"{issue}_{days}_{group}"] = item
    check(not rules and not effects and not vetoes)
    return data


def populated():
    before,left,tail = PAGE.read_text(encoding="utf8").partition("/*BETTER*/")
    _,right,after = tail.partition("/*BETTER_END*/")
    check(left and right)
    return before+left+json.dumps(build(),separators=(",",":"),allow_nan=False)+right+after


def chart():
    data = build()
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 454" width="920" height="454" role="img" aria-labelledby="title desc">',
           '<title id="title">What did requiring three better days out of four change?</title>',
           '<desc id="desc">The extra check reduced average time in light wind. Omitting the second station pair reversed that finding. Each mark spans the range allowed by missing readings.</desc>',
           '<rect width="920" height="454" fill="#f8f7ef"/><g font-family="Arial,sans-serif" fill="#193e3d">']
    def label(x,y,value,size=16,weight=400,anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(value)}</text>')
    label(28,40,"What did requiring three better days out of four change?",27,700)
    label(28,72,"Hours of light wind per start with the extra check minus hours without it. All other planner tests stay on.")
    x = lambda v: 580+390*v
    for t in (-.75,-.5,-.25,0,.25):
        label(x(t),113,"No change" if not t else f"{t:+.2f}",14,700,"middle")
        svg.append(f'<path d="M{x(t)} 125v205" stroke="{("#587872" if t==0 else "#ccd9d0")}"/>')
    for i,group in enumerate(["all","pair1","pair2","pair3","pair4"]):
        r = data["monday_4_"+group]
        p = r["planner"]
        y = 146+i*41
        a,b = [p[k]/(6*r["n"]) for k in ("lo","hi")]
        check(-.8<=a<=b<=.25)
        label(28,y+5,"All four pairs" if not i else f"Leave out pair {i}",17,700 if not i else 400)
        label(247,y+5,str(r["n"])+" starts",14,400,"end")
        color = "#a44929" if b<0 else "#0a7261" if a>0 else "#695d45"
        svg.append(f'<path d="M{x(a):.2f} {y}H{x(b):.2f}" stroke="{color}" stroke-width="9" stroke-linecap="round"/>')
        label(890,y+5,f"{a:+.2f} h" if a==b else f"{a:+.2f} to {b:+.2f} h",17,700,"end")
    label(28,363,"Each line spans the possible values for missing wind reports. The same station pairs appear in several rows.")
    label(28,393,"Monday forecast · Tuesday start · Noon setup · Sustained wind at or below 9 mph · No extra travel charge")
    label(28,428,"November–December 2026   /   SMN, CONAGUA   /   Modified ECMWF IFS via Open-Meteo, CC BY 4.0",14)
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
