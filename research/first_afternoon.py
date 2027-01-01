"""First afternoon versus the whole drive. Frozen autumn forecasts, local evaluation only."""
import argparse
from collections import Counter
from contextlib import closing
import csv
from hashlib import sha256
import json
from math import fsum, isclose
import platform
import sqlite3

import better_days as earlier
from better_days import HERE, HOME, lh, locations, prior, read_reports, require, save, size, source, table, two, wm

DESIGN = "d2fe60085c84f06f5a415145dec720542a4bd984c6afdb8b056d48abae8a78f2"
FROZEN = "ca8d91e7c36390a24dd1e163b7de4748323a8e84a889281cfa29ce9f5e5d1e43"
ROOT = source.ROOT.parent/"first-afternoon-v1"
SUMMARY = HERE/"summary"
METHODS = (*lh.METHODS,"planner")
PARTS = ("morning","afternoon","first","full","later","trip")
SCORED = ("afternoon","first","trip")
RUNS = ("monday","tuesday")
TOL = 1e-10


def windows(origin,target):
    """Map parts of a stay to shared station-hour keys and their signs."""
    require(set(origin)==set(target)=={(d,h) for d in range(1,6) for h in range(9,17)},
            "Incomplete stay")
    weights = {k:{} for k in PARTS}
    for (day,hour),home in origin.items():
        away = target[day,hour]
        require(home[0]!=away[0] and home[1]==away[1],"Mismatched station time")
        for site,sign in ((home,-1),(away,1)):
            for key,use in (
                ("morning",day==1 and hour<12 and sign<0),
                ("afternoon",day==1 and hour>=12),
                ("first",day==1 and (sign<0 or hour>=12)),
                ("full",day==1),
                ("later",day>1),
                ("trip",day>1 or sign<0 or hour>=12)):
                if use:
                    weights[key][site] = sign
    require([len(weights[k]) for k in PARTS]==[3,10,13,16,64,77],"Repeated slot")
    require(weights["morning"]|weights["afternoon"]==weights["first"] and
            weights["first"]|weights["later"]==weights["trip"],"Lost a travel slot")
    return weights


def freeze():
    """Verify forecast-only provenance and select calls before touching evaluation readings."""
    require(sha256((HERE/"first_afternoon_design.md").read_text(encoding="utf8").encode()).hexdigest()
            ==DESIGN,"Design changed")
    with closing(sqlite3.connect((HOME/"wind.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        xy = locations(db)
        original,updated,cases,meta = prior.prepare(db)
    require(two.digest([original,updated,cases])==prior.FROZEN,"Original predictions changed")
    grids,receipt = source.load(xy,meta["pilot"])
    choices = earlier.forecast(xy,grids,original,updated,cases)
    fixed = {(r["week"],r["route"],r["issue"]):r for r in choices if r["days"]==5}
    require(len(fixed)==80 and receipt==source.RECEIPTS,"Missing five-day comparisons")
    index = {}
    by_run = {}
    for issue,inputs in zip(RUNS,(original,updated),strict=True):
        forecasts = {}
        for r in inputs:
            w,k,d,h,t = (r[v] for v in ("init","station","day","hour","valid"))
            key = k,t
            require(key not in forecasts and not {"passed","n","y","mean"}.intersection(r),
                    "Repeated slot or outcome in forecast")
            origin = w if issue=="monday" else w+prior.DAY
            lead = (t-origin)//prior.HOUR
            grid = grids[origin][k]
            slots = earlier.daily(grid,lead-h)[2]
            require(h in lh.HOURS and t==origin+prior.HOUR*lead and grid["wind_speed_10m"][lead]/lh.KMH==r["speed"],
                    "Wind or time changed")
            forecasts[key] = dict(**r["prob"],planner=int(h in slots))
            hours = index.setdefault((w,k),{})
            require(hours.setdefault((d,h),key)==key,"Issue alignment changed")
        require(len(forecasts)==1200,"Missing forecasts")
        by_run[issue] = forecasts
    rows = []
    for c in cases:
        w,a,b = c["init"],c["origin"],c["target"]
        coef = windows(index[w,a],index[w,b])
        calls,estimates = {},{}
        for issue,f in by_run.items():
            ref = fixed.pop((w,(a,b),issue))
            calls[issue],estimates[issue] = {},{}
            for m in METHODS:
                vals = {part:fsum(sign*f[k][m] for k,sign in block.items()) for part,block in coef.items()}
                expected = ref["gain"] if m=="planner" else c[issue]["prob"][m]
                require(abs(vals["trip"]-expected)<TOL and
                        (m=="planner" or ref["calls"][m]==(vals["trip"]>=5-TOL)),"Original gain changed")
                estimates[issue][m] = vals
                calls[issue][m] = (ref["calls"][m],ref["calls"][m] and vals["afternoon"]>=1-TOL)
        rows.append(dict(week=w,route=(a,b),sector=c["sector"],calls=calls,forecast=estimates,weights=coef))
    require(not fixed and len(rows)==40,"Missing drives")
    return rows,(original,updated,cases,meta)


def fingerprint(rows):
    def serial(row):
        keys = {k:sorted((t,sign) for t,sign in v.items()) for k,v in row["weights"].items()}
        return dict(row,weights=keys)
    return two.digest([serial(r) for r in rows])


def observed(rows,inputs):
    original,updated,cases,meta = inputs
    require(fingerprint(rows)==FROZEN,"Forecast windows or selections changed")
    hours = prior.matched_hours(original,updated,meta)
    before = prior.ROOT/("replay-"+size.PREVIOUS[:20]+".json")
    require(lh.sha(before)==size.PREVIOUS,"Earlier drive replay changed")
    old = json.loads(before.read_bytes())
    require(two.digest(hours)==two.digest(old["hours"]) and two.digest(cases)==two.digest(old["cases"]),
            "Prior reports changed")
    reports = read_reports(hours,meta["pilot"])
    full,values = size.evidence(hours,reports,cases)
    for r in rows:
        require(r["weights"]["trip"]==full[r["week"],r["route"]],"Setup time changed")
        # A second count uses the actual ten-minute reports on each endpoint's clock.
        w = r["week"]
        signed = dict(zip(r["route"],(-1,1),strict=True))
        counts = {k:[0,0] for k in PARTS}
        for h in hours:
            if h["init"]!=w or h["station"] not in signed:
                continue
            sign = signed[h["station"]]
            morning = h["hour"]<12
            parts = ["later","trip"] if h["day"]>1 else ["full"]
            if h["day"]==1 and (sign==-1 or not morning):
                parts.extend(["morning" if morning else "afternoon","first","trip"])
            for speed in reports[h["station"],h["valid"]]:
                for part in parts:
                    if speed is None:
                        counts[part][int(sign>0)] += sign
                    elif speed<=9:
                        for i in (0,1):
                            counts[part][i] += sign
        require(all(tuple(counts[k])==wm.bounds(r["weights"][k],values) for k in PARTS),
                "Scheduled readings disagree")
    return values


def combined(rows,part,values):
    coef = Counter()
    for r in rows:
        coef.update(r["weights"][part])
    return wm.bounds(coef,values)


def measurements(rows,part,values):
    xs = [wm.bounds(r["weights"][part],values) for r in rows]
    low,high = combined(rows,part,values)
    up = sum(lo>0 for lo,hi in xs)
    down = sum(hi<0 for lo,hi in xs)
    ties = xs.count((0,0))
    return dict(better=up,worse=down,tied=ties,unclear=len(xs)-up-down-ties,low6=low,high6=high)


def joint(rows,values):
    counts = Counter()
    for r in rows:
        v = {k:wm.bounds(w,values) for k,w in r["weights"].items()}
        if v["first"][1]<0:
            counts["calmer_but_behind"] += v["afternoon"][0]>0
            counts["setup_flip"] += v["full"][0]>0
            counts["hit_after_loss"] += v["trip"][0]>=30
        counts["hit"] += v["trip"][0]>=30
        counts["open_hit"] += v["trip"][0]<30<=v["trip"][1]
        counts["loss"] += v["trip"][1]<0
    return {k:counts[k] for k in ("hit","open_hit","loss","calmer_but_behind","setup_flip","hit_after_loss")}


def mse_change(rows,values,part,test,base):
    """Paired MSE difference. A report reused as origin and destination gets one value."""
    if not rows:
        return "",""
    const = []
    terms = {}
    for r in rows:
        a,b = (r["forecast"][issue][method][part] for issue,method in (test,base))
        const.append((a-b)*(a+b))
        for k,sign in r["weights"][part].items():
            terms.setdefault(k,[]).append(-2*(a-b)*sign/6)
    coef = {k:fsum(v) for k,v in terms.items()}
    def endpoint(upper):
        values_at = {k:values[k][0]+(values[k][1] if (weight>0)==upper else 0)
                     for k,weight in coef.items()}
        calculated = fsum([*const,*(v*values_at[k] for k,v in coef.items())])/len(rows)
        direct = []
        for r in rows:
            truth = sum(values_at[k]*sign for k,sign in r["weights"][part].items())/6
            a,b = (r["forecast"][issue][method][part] for issue,method in (test,base))
            direct.append((a-truth)**2-(b-truth)**2)
        require(isclose(calculated,fsum(direct)/len(rows),abs_tol=1e-9),"Paired errors disagree")
        return calculated
    return endpoint(False),endpoint(True)


def contrasts():
    for m in lh.METHODS:
        yield ("tuesday",m),("monday",m)
    for issue in RUNS:
        for m in lh.METHODS:
            if m!="raw":
                yield (issue,m),(issue,"raw")
        for base in ("direction","reverse","local_rate"):
            yield (issue,"geography"),(issue,base)


def skill(sample,values,tag):
    for label,group in (("all",sample),("fixed",[r for r in sample if r["calls"]["monday"]["raw"][0]])):
        for part in SCORED:
            for test,base in contrasts():
                low,high = mse_change(group,values,part,test,base)
                yield dict(**tag,sample=label,part=part,n=len(group),
                           issue=test[0],method=test[1],ref_issue=base[0],reference=base[1],
                           mse_low=low,mse_high=high)


def summarize(rows,values):
    hours,calls,effects,scores = [],[],[],[]
    for sector,omit,sample in size.subsets(rows,True):
        tag = dict(sector=sector,omit=omit,starts=len(sample))
        scores.extend(skill(sample,values,tag))
        for issue in RUNS:
            for m in METHODS:
                if omit!="none" and (issue,m)!=("monday","raw"):
                    continue
                key = dict(**tag,issue=issue,method=m)
                selected,kept = [[r for r in sample if r["calls"][issue][m][j]] for j in (0,1)]
                dropped = [r for r in selected if not r["calls"][issue][m][1]]
                require(len(selected)==len(kept)+len(dropped),"Inconsistent calls")
                for screen,group in (("original",selected),("plus_one",kept)):
                    info = dict(**key,screen=screen,moves=len(group))
                    calls.append(dict(**info,**joint(group,values)))
                    for part in PARTS:
                        forecast = fsum(r["forecast"][issue][m][part] for r in group)/len(group) if group else ""
                        hours.append(dict(**info,part=part,predicted=forecast,**measurements(group,part,values)))
                loss = joint(dropped,values)
                for part in SCORED:
                    lo,hi = combined(dropped,part,values)
                    effects.append(dict(**key,part=part,dropped=len(dropped),hits_lost=loss["hit"],
                                        open_lost=loss["open_hit"],losses_avoided=loss["loss"],
                                        change_low6=-hi,change_high6=-lo))
    return dict(afternoon_hours=hours,afternoon_calls=calls,afternoon_effects=effects,afternoon_skill=scores)


def crosscheck(tables):
    with (SUMMARY/"better_days.csv").open(encoding="utf8",newline="") as f:
        reference = {(r["sector"],r["issue"],r["rule"]):r for r in csv.DictReader(f)
                     if r["days"]=="5" and r["omit"]=="none" and r["rule"] in METHODS}
    current = [r for r in tables["afternoon_calls"] if r["screen"]=="original" and r["omit"]=="none"]
    trips = [r for r in tables["afternoon_hours"] if r["screen"]=="original" and
             r["omit"]=="none" and r["part"]=="trip"]
    for row,t in zip(current,trips,strict=True):
        old = reference.pop((row["sector"],row["issue"],row["method"]))
        for a,b in (("starts","starts"),("moves","moves"),("hit","met"),("open_hit","unresolved"),("loss","loss")):
            require(row[a]==int(old[b]),"Earlier five-day counts changed")
        for k in ("low","high"):
            require(old[k]==format(t[k+"6"]/(6*t["starts"]),".6f"),"Earlier five-day bounds changed")
    require(not reference,"Incomplete policy coverage")


def run():
    import numpy
    rows,inputs = freeze()
    values = observed(rows,inputs)
    tables = summarize(rows,values)
    crosscheck(tables)
    require(fingerprint(rows)==FROZEN,"Predictions changed after evaluation")
    scripts = ("first_afternoon.py","better_days.py","better_forecasts.py","check_better_days.js",
               "wind.js","planner.js","drive_update.py","week_match.py","gain_size.py",
               "gain_evidence.py","two_hours.py","local_hours.py")
    return dict(design=DESIGN,selection=FROZEN,previous=size.PREVIOUS,receipts=source.RECEIPTS,
                code={k:lh.sha(HERE/k) for k in scripts},python=platform.python_version(),
                numpy=numpy.__version__,tables=tables)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    report = run()
    outputs = {SUMMARY/(k+".csv"):table(rows) for k,rows in report["tables"].items()}
    for path,text in outputs.items():
        if args.verify or args.save and path.exists():
            require(path.read_text(encoding="utf8")==text,"Changed table "+path.name)
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        save(ROOT,report)
        for path,text in outputs.items():
            if not path.exists():
                with path.open("x",encoding="utf8",newline="") as f:
                    f.write(text)
    for key,rows in report["tables"].items():
        print(key,len(rows))
        print(table([r for r in rows if (r["sector"],r["omit"],r["method"])==("all","none","raw")
                     and r["issue"]==("tuesday" if "sample" in r else "monday")]),end="")
