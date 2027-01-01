"""Are forecasts of better wind on most days worth an additional veto?"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import csv
import json
from math import fsum
import platform
import sqlite3
import subprocess

import better_forecasts as source
import gain_size as size
from gain_size import HERE, HOME, lh, prior, read_reports, require, save, table, two, wm
from evaluate import distance
from prospective import locations

LENGTHS = (2,3,4,5)
RULES = ("stay","hours","half","majority","mean","largest","relaxed","planner",*lh.METHODS)
PAIRS = (("planner","relaxed"),("majority","hours"),("majority","half"),
         ("majority","mean"),("majority","largest"),("planner","hours"))
PRIMARY = ("monday",4)


def daily(grid,start):
    """Keep full dates for scoring. Remove travel slots only from net hours."""
    require(1<=start<=144,"Incomplete local date or initial gust")
    score = []
    for i in range(start,start+24):
        wind,gust = (grid[k][i]/lh.KMH for k in ("wind_speed_10m","wind_gusts_10m"))
        score.append(100-min(75,5*max(0,wind-5))-min(25,max(0,gust-15)))
    day = sum(score[9:17])/8
    other = sum(score[:9]+score[17:])/16
    return day,(75*day+25*other)/100,[h for h in lh.HOURS if score[h]>=80]


def decide(here,there,km):
    n = len(here)
    require(n in LENGTHS and len(there)==n and 0<km<=200,"Check pair and dates")
    avg = lambda s,i: sum(x[i] for x in s)/n
    home,away = avg(here,0),avg(there,0)
    delta = [b[0]-a[0] for a,b in zip(here,there,strict=True)]
    wins = sum(d>=10 for d in delta)
    gain = sum(len(x[2]) for x in there)-sum(h<12 for h in there[0][2])-sum(len(x[2]) for x in here)
    other = (home<80 and away>=60 and away-home>=15+.05*km and
             avg(there,1)-avg(here,1)>=10 and min(delta)>=-10)
    return dict(gain=gain,wins=wins,mean=away-home>=10,relaxed=other and gain>=n,
                planner=other and gain>=n and wins>n/2)


def select(rows):
    """The quota uses predicted trips in each week and sector, never observations."""
    groups = defaultdict(list)
    for r in rows:
        n = r["days"]
        hours = r["gain"]>=n
        calls = dict(stay=False,hours=hours,half=hours and r["wins"]*2>=n,
                     majority=hours and r["wins"]*2>n,mean=hours and r["mean"],largest=False,
                     relaxed=r["relaxed"],planner=r["planner"])
        require(calls["planner"]==(calls["relaxed"] and calls["majority"]),"Inconsistent majority")
        r["calls"] = dict(**calls,**{m:g>=n-size.TOL for m,g in r["predicted"].items()})
        if hours:
            groups[r["week"],r["sector"],r["issue"],n].append(r)
    for group in groups.values():
        quota = sum(r["calls"]["majority"] for r in group)
        for r in sorted(group,key=lambda x:(-x["gain"],x["km"],x["route"]))[:quota]:
            r["calls"]["largest"] = True


def forecast(xy,grids,original,updated,cases):
    """Build every model and trip-length decision before joining evaluation readings."""
    sites = [dict(id=k,lat=x,lon=y,name=k,state=lh.CLOCKS[lh.SECTORS[k]],
                  kind="dispersed",review="check_local",fee_status="free_reported",coast="Inland")
             for k,(x,y) in xy.items()]
    indices = {w:i for i,w in enumerate(sorted(grids))}
    runs = []
    for init in sorted(grids):
        first = init+prior.DAY if init in two.TEST else init
        runs.append(dict(init=init.isoformat()+"Z",first=first.date().isoformat(),series=grids[init]))
    tests,expected,rows = [],[],[]
    for day,inputs in zip(size.DAYS,(original,updated),strict=True):
        times = defaultdict(dict)
        calendar = {}
        for r in inputs:
            w,k,t = r["init"],r["station"],r["valid"]
            label = (r["day"],r["hour"])
            issue = w if day=="monday" else w+prior.DAY
            lead = (t-issue)//prior.HOUR
            g = grids[issue][k]
            require(0<lead<168 and not {"passed","y","n","mean"}.intersection(r) and label not in times[w,k] and
                    r.get("wind_init",w)==issue and g["time"][lead]==t.isoformat(timespec="minutes") and
                    g["wind_speed_10m"][lead]/lh.KMH==r["speed"] and
                    g["wind_direction_10m"][lead]==r["angle"],"Forecast time or wind mismatch")
            times[w,k][label] = r["prob"]
            if r["hour"]==9:
                calendar[w,k,r["day"]] = daily(g,lead-9)
        require(len(inputs)==1200 and len(calendar)==150,"Expected five dates per station and week")
        for c in cases:
            w,a,b = c["init"],c["origin"],c["target"]
            km = distance(xy[a],xy[b])
            j = indices[w if day=="monday" else w+prior.DAY]
            full = False
            for n in LENGTHS:
                data = [[calendar[w,k,d] for d in range(1,n+1)] for k in (a,b)]
                verdict = decide(*data,km)
                tags = dict(run=j,origin=a,target=b,days=n)
                tests.append(tags)
                expected.append(dict(**tags,**verdict))
                def total(k,m):
                    return fsum(v[m] for (d,h),v in times[w,k].items()
                                if d<=n and (k==a or d>1 or h>=12))
                gains = {m:total(b,m)-total(a,m) for m in lh.METHODS}
                if n==5:
                    require(gains==c[day]["prob"],"Five-day model changed")
                rows.append(dict(week=w,route=(a,b),sector=c["sector"],issue=day,days=n,km=km,
                                 predicted=gains,previous=full,**verdict))
                full = verdict["planner"]
    js = subprocess.check_output(["node","check_better_days.js","--replay"],cwd=HERE,
                                 input=json.dumps(dict(sites=sites,runs=runs,tests=tests)).encode(),
                                 timeout=120)
    require(len(rows)==320 and json.loads(js)==expected,"Atlas and Python forecasts disagree")
    select(rows)
    return rows


def outcomes(rows,hours,values,original):
    clock = {(h["init"],h["station"],h["day"],h["hour"]):h["valid"] for h in hours}
    require(len(clock)==1200,"Repeated hourly report")
    weights = {}
    measured = []
    for r in rows:
        w,(a,b),n = r["week"],r["route"],r["days"]
        index = w,(a,b),n
        if index not in weights:
            coeff = {}
            for d in range(1,n+1):
                for h in lh.HOURS:
                    t = clock[w,a,d,h]
                    require(t==clock[w,b,d,h],"Different local clocks at the two stations")
                    coeff[a,t] = -1
                    if d>1 or h>=12:
                        coeff[b,t] = 1
            require(len(coeff)==16*n-3 and (n!=5 or coeff==original[w,(a,b)]),"Travel slots changed")
            weights[index] = coeff
        lo,hi = wm.bounds(weights[index],values)
        measured.append(dict(**r,index=index,low=lo,high=hi))
    return measured,weights


def classify(rows):
    """Bounds are counts of six scheduled readings per equivalent light-wind hour."""
    return dict(moves=len(rows),met=sum(r["low"]>=r["days"]*6 for r in rows),
                short=sum(r["high"]<r["days"]*6 for r in rows),
                unresolved=sum(r["low"]<r["days"]*6<=r["high"] for r in rows),
                loss=sum(r["high"]<0 for r in rows))


def weights_for(rows,weights):
    result = Counter()
    for r in rows:
        result.update(weights[r["index"]])
    return result


def change(yes,no,weights,values,n):
    """Subtract before assigning unknown observations to either end of the range."""
    sums = weights_for(yes,weights)
    sums.subtract(weights_for(no,weights))
    lo,hi = wm.bounds(sums,values)
    cost = 5*(len(yes)-len(no))/n
    return dict(low=lo/(6*n),high=hi/(6*n),cost_low=lo/(6*n)-cost,cost_high=hi/(6*n)-cost)


def summarize(rows,weights,values):
    results,contrasts,reason = [],[],[]
    for day in size.DAYS:
        for n in LENGTHS:
            specific = [r for r in rows if r["issue"]==day and r["days"]==n]
            for sector,omit,group in size.subsets(specific,(day,n)==PRIMARY):
                count = len(group)
                tag = dict(issue=day,days=n,sector=sector,omit=omit,starts=count)
                selected = {k:[r for r in group if r["calls"][k]] for k in RULES}
                if omit=="none":
                    require(len(selected["majority"])==len(selected["largest"]),"Quota mismatch")
                possible = classify(group)["met"]
                for rule,part in selected.items():
                    stat = classify(part)
                    require(stat["moves"]==stat["met"]+stat["short"]+stat["unresolved"],"Lost trip")
                    results.append(dict(**tag,rule=rule,**stat,missed=possible-stat["met"],
                                        **change(part,[],weights,values,count)))
                for a,b in PAIRS:
                    add = [r for r in selected[a] if not r["calls"][b]]
                    drop = [r for r in selected[b] if not r["calls"][a]]
                    effect = change(add,drop,weights,values,count)
                    require(effect==change(selected[a],selected[b],weights,values,count),"Unpaired change")
                    contrasts.append(dict(**tag,rule=a,reference=b,added=len(add),dropped=len(drop),**effect))
                rejected = [r for r in selected["hours"] if not r["calls"]["majority"]]
                only = [r for r in rejected if r["relaxed"]]
                for kind,part in (("all",rejected),("alone",only),
                                  ("tie",[r for r in only if 2*r["wins"]==n]),
                                  ("earlier",[r for r in only if r["previous"]])):
                    lo,hi = wm.bounds(weights_for(part,weights),values)
                    reason.append(dict(**tag,group=kind,**classify(part),weeks=len({r["week"] for r in part}),
                                       pairs=len({tuple(sorted(r["route"])) for r in part}),
                                       low=lo/6,high=hi/6))
    return dict(better_days=results,better_effects=contrasts,better_veto=reason)


def five_day_check(rows):
    with (HERE/"summary/gain_minimum.csv").open(encoding="utf8",newline="") as f:
        original = {(r["day"],r["sector"],r["method"]):r for r in csv.DictReader(f)
                    if r["minimum"]=="5" and r["omit"]=="none"}
    for r in rows:
        if r["days"]!=5 or r["rule"] not in lh.METHODS:
            continue
        ref = original.pop((r["issue"],r["sector"],r["rule"]))
        for k in ("starts","moves","met","short","unresolved","loss","missed","low","high","cost_low","cost_high"):
            v = r[k]
            require(ref[k]==(str(v) if type(v)==int else f"{v:.6f}"),"Earlier station benchmark changed")
    require(not original,"Unverified model")


def run():
    import numpy
    source.check_design()
    with closing(sqlite3.connect((HOME/"wind.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        xy = locations(db)
        original,updated,cases,meta = prior.prepare(db)
    require(two.digest([original,updated,cases])==prior.FROZEN,"Original forecasts changed")
    grids,receipt = source.load(xy,meta["pilot"])
    predictions = forecast(xy,grids,original,updated,cases)
    selected = two.digest(predictions)
    hours = prior.matched_hours(original,updated,meta)
    before = prior.ROOT/("replay-"+size.PREVIOUS[:20]+".json")
    require(lh.sha(before)==size.PREVIOUS,"Earlier replay changed")
    old = json.loads(before.read_bytes())
    require(two.digest(hours)==two.digest(old["hours"]) and two.digest(cases)==two.digest(old["cases"]),
            "Earlier evidence changed")
    full,values = size.evidence(hours,read_reports(hours,meta["pilot"]),cases)
    measured,weights = outcomes(predictions,hours,values,full)
    results = summarize(measured,weights,values)
    five_day_check(results["better_days"])
    require(selected==two.digest(predictions) and two.digest([original,updated,cases])==prior.FROZEN,
            "Decision changed after joining measurements")
    scripts = ("better_days.py","better_forecasts.py","check_better_days.js","planner.js","wind.js",
               "gain_size.py","gain_evidence.py","drive_update.py","local_hours.py","week_match.py")
    return dict(design=source.DESIGN,selection=selected,previous=size.PREVIOUS,receipts=receipt,
                code={k:lh.sha(HERE/k) for k in scripts},python=platform.python_version(),
                numpy=numpy.__version__,tables=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify",action="store_true")
    mode.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    outputs = {HERE/"summary"/(k+".csv"):table(rows) for k,rows in report["tables"].items()}
    for path,text in outputs.items():
        if args.verify or args.save and path.exists():
            require(path.read_text(encoding="utf8")==text,"Changed public counts")
    if args.save:
        save(source.ROOT,report)
        for path,text in outputs.items():
            if not path.exists():
                with path.open("x",encoding="utf8",newline="") as f:
                    f.write(text)
    for rows in report["tables"].values():
        print(table([r for r in rows if (r["issue"],r["days"])==PRIMARY and
                     r["sector"]=="all" and r["omit"]=="none"]),end="")


if __name__=="__main__":
    main()
