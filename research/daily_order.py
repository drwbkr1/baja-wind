"""Daily ranking of two stations, on the fixed autumn development calendar."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import timedelta
from hashlib import sha256
import json
from math import fsum, isfinite
import platform
import sqlite3

import gain_evidence as source
from gain_evidence import HERE, HOME, lh, parent, require, table, two

ROOT = source.ROOT.parent/"daily-order-v1"
DESIGN = "e77278181708b22e6d059bb239b84839c80af21251641e8d66ab9fb7e584174d"
FROZEN = "20821488f8272d5cfbc6e5885fe4c2308db29283e30c417fddb745d9e4f9300b"
EPS = 1e-9
RULES = {"main":(4,6), "complete":(6,8), "nominal":(1,6)}
METHODS = ("tuesday","monday","sunday","october","corrected")
GROUPS = ("agree","switch","tie")
HOUR = timedelta(hours=1)


def mean(values):
    seq = list(values)
    return fsum(seq)/len(seq) if seq else None


def sign(x):
    require(isfinite(x),"Invalid difference")
    return 0 if abs(x)<EPS else 1 if x>0 else -1


def labels(monday,tuesday):
    product = sign(monday)*sign(tuesday)
    group = {1:"agree",-1:"switch",0:"tie"}[product]
    trend = {-1:"smaller",0:"same",1:"larger"}[sign(abs(tuesday)-abs(monday))] if product==1 else None
    return group,trend,"small" if abs(tuesday)<2 else "large"


def observed(blocks,rule):
    """Pair minutes first. An hour with five records carries the same weight as one with six."""
    need,hours = RULES[rule]
    require(len(blocks)==8,"Eight local hours required")
    gaps = []
    matched = 0
    for left,right in blocks:
        require(len(left)==len(right)==6,"Six scheduled minutes required")
        minutes = range(1 if rule=="nominal" else 6)
        diffs = [left[i]-right[i] for i in minutes if left[i] is not None and right[i] is not None]
        matched+=len(diffs)
        if len(diffs)>=need:
            gaps.append(mean(diffs))
    return dict(matched=matched,hours=len(gaps),gap=mean(gaps) if len(gaps)>=hours else None)


def reference_times(init,sector):
    require(init in two.TEST and sector in lh.CLOCKS,"Unexpected week or clock")
    times = [init-parent.DAY+(h+(8 if sector=="north" else 7))*HOUR for h in lh.HOURS]
    require(init.weekday()==0 and len(times)==8 and times[-1]+HOUR<=init+parent.DAY,
            "Sunday must finish before Tuesday initialization")
    return times


def history(pilot,models):
    _,train,_,_,receipts,_,_ = lh.prepare()
    require(receipts==pilot and two.projection(train,"station valid n passed speed angle x mean")==two.TRAINING,
            "October data changed")
    fixed = {}
    for k,sector in lh.SECTORS.items():
        rows = [r for r in train if r["station"]==k and r["n"]==6]
        require(all(r["init"] in lh.TRAIN and r["valid"]<min(two.TEST) for r in rows),"Bad history cutoff")
        hourly = [mean(r["mean"] for r in rows if r["hour"]==h) for h in lh.HOURS]
        offset = mean(r["mean"]-r["speed"] for r in rows)
        require(offset==models[k]["offset"] and None not in hourly,"Changed October fit")
        fixed[k] = (mean(hourly),offset)
    return fixed


def sundays(pilot,targets):
    previous = {}
    for k,sector in lh.SECTORS.items():
        times = {t for init in two.TEST for t in reference_times(init,sector)}
        minutes = {t+m for t in times for m in source.MINUTES}
        require(len(minutes)==240 and not minutes.intersection(targets),"Sunday overlaps targets")
        path = lh.study.PILOT/(k+".csv")
        require(lh.sha(path)==pilot[path.name]["sha256"],"Sunday report changed")
        with path.open(encoding="utf-8-sig",newline="") as f:
            speeds = lh.read_minutes(f,minutes)
        for t in times:
            previous[k,t] = tuple(speeds.get(t+m) for m in source.MINUTES)
    return previous


def predictions(original,updated,meta):
    _,pilot,_,pairs = lh.sources()
    require(meta["pilot"]==pilot and len(pairs)==4,"Changed pair selection")
    history_by_site = history(pilot,meta["models"]["six"]["local"])
    previous = sundays(pilot,{r["valid"]+m for r in original for m in source.MINUTES})
    def index(rows):
        require(len(rows)==1200 and not any({"n","mean","passed","y"}&r.keys() for r in rows),
                "Unexpected predictors or observations")
        lookup = {(r["init"],r["station"],r["day"],r["hour"]):r for r in rows}
        require(len(lookup)==len(rows),"Repeated forecast")
        return lookup
    old,new = index(original),index(updated)
    result = []
    for week,init in enumerate(two.TEST,1):
        for pair,(a,b,km) in enumerate(pairs,1):
            sector = lh.SECTORS[a]
            require(0<km<=200 and lh.SECTORS[b]==sector,"Unexpected station pair")
            sunday = observed([(previous[a,t],previous[b,t]) for t in reference_times(init,sector)],"main")
            for day in range(1,6):
                times = []
                daily = defaultdict(list)
                for d,h,t in lh.targets(init,sector):
                    if d!=day:
                        continue
                    times.append(t)
                    for k in (a,b):
                        x,y = old[init,k,d,h],new[init,k,d,h]
                        require(x["valid"]==y["valid"]==t and y["wind_init"]==init+parent.DAY<t,
                                "Wrong valid time or issue")
                        daily[k,"monday"].append(x["speed"])
                        daily[k,"tuesday"].append(y["speed"])
                        daily[k,"corrected"].append(max(0,y["speed"]+history_by_site[k][1]))
                require(len(times)==8 and len(set(times))==8,"Incomplete forecast date")
                scores = {m:mean(daily[a,m])-mean(daily[b,m]) for m in ("monday","tuesday","corrected")}
                scores.update(sunday=sunday["gap"],october=history_by_site[a][0]-history_by_site[b][0])
                group,trend,band = labels(scores["monday"],scores["tuesday"])
                result.append(dict(week=week,pair=pair,sector=sector,sites=[a,b],day=day,times=times,
                                   scores=scores,sunday=sunday,group=group,trend=trend,band=band))
    require(len(result)==len({(r["pair"],t) for r in result for t in r["times"]})//8==100,
            "Missing or repeated pair dates")
    return result


def prepare():
    require(sha256((HERE/"daily_order_design.md").read_text(encoding="utf8").encode()).hexdigest()==DESIGN,
            "Design changed")
    with closing(sqlite3.connect((HOME/"wind.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        original,updated,cases,meta = parent.prepare(db)
    require(two.digest([original,updated,cases])==parent.FROZEN,"Previous forecast replay changed")
    rows = predictions(original,updated,meta)
    require(two.digest(rows)==FROZEN,"Daily predictions changed")
    return rows,original,updated,meta


def outcomes(prepared):
    rows,original,updated,meta = prepared
    require(two.digest(rows)==FROZEN,"Freeze forecasts before scoring")
    evidence = parent.matched_hours(original,updated,meta)
    earlier = parent.ROOT/("replay-"+source.PREVIOUS[:20]+".json")
    require(lh.sha(earlier)==source.PREVIOUS and
            two.digest(evidence)==two.digest(json.loads(earlier.read_bytes())["hours"]),
            "Earlier observations changed")
    reports = source.read_reports(evidence,meta["pilot"])
    matched = []
    for row in rows:
        a,b = row["sites"]
        blocks = [(reports[a,t],reports[b,t]) for t in row["times"]]
        matched.append(dict(**row,observations={rule:observed(blocks,rule) for rule in RULES}))
    require(two.digest(rows)==FROZEN,"Forecasts changed during scoring")
    return matched


def grade(pick,actual):
    product = sign(pick)*sign(actual)
    hit = int(product==1)
    return dict(hit=hit,wrong=int(product==-1),tie=int(product==0),
                smaller=int(hit and sign(abs(pick)-abs(actual))>0),
                adverse=int(product==-1 and abs(actual)>=2),error=abs(pick-actual),
                excess=0.0 if hit else abs(actual) if product==-1 else abs(actual)/2)


def scores(rows,rule,method):
    results = Counter()
    for r in rows:
        gap = r["observations"][rule]["gap"]
        if gap is None:
            continue
        picked = grade(r["scores"][method],gap)
        latest = grade(r["scores"]["tuesday"],gap)
        results.update(picked)
        results["fixed"]+=int(latest["hit"]>picked["hit"])
        results["lost"]+=int(latest["hit"]<picked["hit"])
    n = sum(results[k] for k in ("hit","wrong","tie"))
    counts = {k:results[k] for k in ("hit","wrong","tie","smaller","adverse","fixed","lost")}
    # Avoid publishing single-day wind magnitudes.
    return dict(n=n,**counts,mae=results["error"]/n if n>=3 else None,
                excess=results["excess"]/n if n>=3 else None)


def strata(rows):
    yield "all",rows
    for key,values in (("band",("small","large")),("sector",("north","south")),
                       ("pair",range(1,5)),("week",range(1,6)),("trend",("smaller","same","larger"))):
        for value in values:
            yield f"{key}_{value}",[r for r in rows if r[key]==value]
    yield "early",[r for r in rows if r["day"]<=3]
    yield "late",[r for r in rows if r["day"]>3]
    for i in range(1,6):
        yield f"omit_week_{i}",[r for r in rows if r["week"]!=i]
    for i,s in enumerate(sorted({k for r in rows for k in r["sites"]}),1):
        yield f"omit_station_{i}",[r for r in rows if s not in r["sites"]]


def subset(rows,group):
    return [r for r in rows if group=="all" or r["group"]==group]


def counts(rows):
    for rule in RULES:
        for name,batch in strata(rows):
            if rule!="main" and name!="all":
                continue
            for group in (("agree",) if name.startswith("trend_") else ("all",*GROUPS)):
                chosen = subset(batch,group)
                observations = [r["observations"][rule] for r in chosen]
                yield dict(rule=rule,slice=name,group=group,scheduled=len(chosen),
                           minutes=len(chosen)*(8 if rule=="nominal" else 48),
                           matched=sum(o["matched"] for o in observations),
                           hours=sum(o["hours"] for o in observations),
                           **scores(chosen,rule,"tuesday"))


def methods(rows):
    for group in ("all",*GROUPS):
        original = subset(rows,group)
        common = [r for r in original if r["scores"]["sunday"] is not None]
        for method in METHODS:
            yield dict(group=group,method=method,eligible=len(common),**scores(common,"main",method))
        missing = [r for r in original if r["scores"]["sunday"] is None]
        for method in ("monday","tuesday"):
            yield dict(group=group,method=method+"_missing",eligible=len(missing),**scores(missing,"main",method))


def balance(rows,by_band):
    cells = defaultdict(list)
    for r in rows:
        cells[r["pair"],r["band"] if by_band else "all"].append(r)
    retained = []
    for part in cells.values():
        a,b = (scores(subset(part,g),"main","tuesday") for g in ("agree","switch"))
        if a["n"] and b["n"]:
            retained.append((a,b))
    def rate(i):
        return mean(pair[i]["hit"]/pair[i]["n"] for pair in retained)
    return dict(match="pair_band" if by_band else "pair",possible=8 if by_band else 4,used=len(retained),
                agreements=sum(a["n"] for a,b in retained),switches=sum(b["n"] for a,b in retained),
                agree_rate=rate(0),switch_rate=rate(1),
                difference=rate(0)-rate(1) if retained else None)


FOLLOWUP = "e414106da58afd8484cc8e2fe26f0769ca2b0a1729db786e5ae874c07aa888eb"


def correction(rows):
    views = [(name,part) for name,part in strata(rows) if name.startswith(("all","pair_","sector_","omit_"))]
    views.extend((f"omit_pair_{i}",[r for r in rows if r["pair"]!=i]) for i in range(1,5))
    for name,part in views:
        items = [r for r in part if r["observations"]["main"]["gap"] is not None]
        for method in ("tuesday","october","corrected"):
            totals = scores(items,"main",method)
            changes = Counter()
            for r in items:
                actual = r["observations"]["main"]["gap"]
                current = grade(r["scores"][method],actual)["hit"]
                updated = grade(r["scores"]["corrected"],actual)["hit"]
                changes[updated-current]+=1
            yield dict(slice=name,method=method,n=totals["n"],hit=totals["hit"],mae=totals["mae"],
                       excess=totals["excess"],fixes=changes[1],losses=changes[-1])


def shifts(rows):
    # Move one entire week of forecasts at once. Never discard a forecast
    # just because its own target week has a reporting gap.
    for name,part in strata(rows):
        if not name.startswith(("all","pair_","sector_","omit_week_")):
            continue
        index = {(r["week"],r["pair"],r["day"]):r["scores"] for r in part}
        weeks = sorted({r["week"] for r in part})
        assignments = parent.wm.derangements(weeks)
        require(len(index)==len(part) and len(assignments)=={4:9,5:44}[len(weeks)],"Week support changed")
        items = [r for r in part if r["observations"]["main"]["gap"] is not None]
        for method in ("tuesday","october","corrected"):
            def evaluate(order):
                other = dict(zip(weeks,order,strict=True))
                calls = [grade(index[other[r["week"]],r["pair"],r["day"]][method],
                               r["observations"]["main"]["gap"]) for r in items]
                return sum(v["hit"] for v in calls),mean(v["excess"] for v in calls)
            hit,excess = evaluate(weeks)
            swapped = [evaluate(order) for order in assignments]
            if method=="october":
                require(set(swapped)=={(hit,excess)},"Static preference changed with the calendar")
            yield dict(slice=name,method=method,n=len(items),swaps=len(swapped),hit=hit,
                       swapped_hit=mean(x for x,y in swapped),excess=excess,
                       swapped_excess=mean(y for x,y in swapped))


def summarize(rows):
    return dict(daily_order=list(counts(rows)),daily_methods=list(methods(rows)),
                daily_balance=[balance(rows,b) for b in (False,True)],
                daily_correction=list(correction(rows)),daily_shifts=list(shifts(rows)))


def run():
    require(sha256((HERE/"daily_order_followup.md").read_text(encoding="utf8").encode()).hexdigest()==FOLLOWUP,
            "Follow-up design changed")
    return outcomes(prepare())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    rows = run()
    tables = summarize(rows)
    outputs = {HERE/"summary"/(key+".csv"):table(items) for key,items in tables.items()}
    for path,text in outputs.items():
        if args.verify or args.save and path.exists():
            require(text==path.read_text(encoding="utf8"),"Changed "+path.name)
    if args.save:
        import numpy
        ROOT.mkdir(parents=True,exist_ok=True)
        files = ("daily_order.py","gain_evidence.py","drive_update.py","local_hours.py","sampling.py","week_match.py")
        source.save(ROOT,dict(design=DESIGN,followup=FOLLOWUP,frozen=FROZEN,previous=source.PREVIOUS,
                             code={k:lh.sha(HERE/k) for k in files},python=platform.python_version(),
                             numpy=numpy.__version__,rows=json.loads(json.dumps(rows,default=two.encode)),**tables))
        for path,text in outputs.items():
            if not path.exists():
                with path.open("x",encoding="utf8",newline="") as f:
                    f.write(text)
    print(table([r for r in tables["daily_order"] if r["rule"]=="main" and r["slice"]=="all"]),end="")
    print(table([r for r in tables["daily_methods"] if r["group"]=="all" and r["eligible"]]),end="")


if __name__=="__main__":
    main()
