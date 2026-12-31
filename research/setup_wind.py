"""Setup time and wind changes, with separate campsite and autumn station checks."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime
import json
from math import isfinite
import platform
import sqlite3
import subprocess

import drive_update as study
import gain_hours as atlas
from gain_hours import HERE, HOUR, digest, require, save, table
from drive_update import lh, two, wm

ROOT = atlas.ROOT.parent/"setup-wind-v1"
DESIGN = "f1bfd8dfb9b8cc5110c2a4d05bd96a368f293bcde3357c3c12f216276411ee83"
ATLAS = "4bcff38eb50408192e415d880ca27a1c9365bbdd36649fcd6a49d1fbbe638e1f"
DRIVES = "423c85ee20e4294fc79512bd5a72b5eff0622f0b9be650c7655b2a1095049919"
SHIFTS = {"forecast":(0,0),"calmer":(-2,0),"windier":(0,2),"split":(-1,1)}
TIMES = ((12,15),(12,13),(9,12))
SETUPS = range(9,18)
TABLES = ("atlas","stations")


def original(root,sha):
    data = (root/("replay-"+sha[:20]+".json")).read_bytes()
    require(digest(data)==sha,"Prior record changed")
    return json.loads(data)


def classify(base,example,early,late):
    require(early in SETUPS and late in SETUPS and early<late,"Expected a delay")
    require(all(h is None or h in SETUPS for h in (base,example)),"Invalid setup time")
    if base is None or base<early:
        return "not_proposed"
    wind = example is None or example<early
    if base<late:
        return "either" if wind else "delay"
    if wind:
        return "wind"
    return "combined" if example<late else "retained"


def counts(rows,key,early,late):
    groups = defaultdict(list)
    for r in rows:
        limits = r["limits"]
        groups[classify(limits["forecast"],limits[key],early,late)].append(r)
    def tallies(label):
        limits = [r["limits"][label] for r in rows]
        return sum(t is None for t in limits),sum(t is not None and t<17 for t in limits)
    none,timed = tallies(key)
    joint = groups["combined"]
    return dict(example=key,early=early,late=late,starts=len(rows),
                proposed=len(rows)-len(groups["not_proposed"]),base_timed=tallies("forecast")[1],
                never=none,timed=timed,**{k:len(groups[k]) for k in ("wind","delay","either","combined","retained")},
                routes=len({(r["origin"],r["target"]) for r in joint}),
                issues=len({r["index"] for r in joint})),joint


def daily(f,site,first,delta):
    """All 120 hours on the original five local dates, in mph."""
    start = datetime.combine(first,datetime.min.time())+atlas.offset(site)
    k = (start-atlas.stamp(f["init"]))//HOUR
    require(atlas.stamp(f["fetched"])<start and 0<=k<=f["hours"]-120,"Bad trip window")
    grid = f["data"][site["id"]]
    result = []
    for i in range(k,k+120,24):
        scores = []
        for j in range(i,i+24):
            speeds = (grid["speed"][j],grid["gust"][j])
            require(all(isfinite(v) and v>=0 for v in speeds),"Invalid wind")
            speed,gust = [max(0,v/1.609344+delta) for v in speeds]
            scores.append(100-min(75,5*max(0,speed-5))-min(25,max(0,gust-15)))
        day = sum(scores[9:17])/8
        general = (75*day+25*sum(scores[:9]+scores[17:])/16)/100
        result.append((day,general,[h for h in lh.HOURS if scores[h]>=80]))
    return result


def audit_trial(here,away,km,opening,trials):
    comp = atlas.repeat.compare(here,away,km)
    nets = [comp["hours"]-sum(t<h for t in away[0][2]) for h in SETUPS]
    limit = max((h for h,n in zip(SETUPS,nets) if n>=5 and comp["wind"]),default=None)
    require((opening["limit"],opening["low"],opening["high"])==(limit,nets[-1],nets[0]),
            "Wind test range or setup limit changed")
    possible = ("passes","conditional","travel")
    require((opening["result"] in possible)==comp["wind"],"Wrong travel eligibility")
    if limit:
        require(opening["result"]==("passes" if limit==17 else "conditional"),"Wrong setup label")
    for h,trial,net in zip(SETUPS,trials,nets,strict=True):
        if trial:
            require((trial["limit"],trial["low"],trial["high"])==(limit,net,net) and
                    trial["result"]==(("passes" if h<=limit else "travel") if limit else opening["result"]),
                    "Wrong timed scenario")
    return limit


def campsite():
    source,manifest = atlas.inputs()
    prior = original(atlas.ROOT,ATLAS)
    require(prior["files"]==manifest and prior["design"]==atlas.DESIGN,"Campsite archive changed")
    atlas.verify(source,prior["rows"])
    replay = subprocess.run(["node","setup_wind.js"],cwd=HERE,input=json.dumps(source).encode(),
                            stdout=subprocess.PIPE,check=True,timeout=120)
    rows = json.loads(replay.stdout)
    pool = {s["id"]:s for s in source["sites"]}
    moves = []
    for r,old in zip(rows,prior["rows"],strict=True):
        require(all(r[k]==old[k] for k in ("index","origin","target","scope","wait","dates","kind")),
                "Original proposal changed")
        if r["kind"]!="move":
            continue
        f = source["runs"][r["index"]]
        a,b = pool[r["origin"]],pool[r["target"]]
        first = datetime.strptime(r["dates"][0],"%b %d, %Y").date()
        km = atlas.distance((a["lat"],a["lon"]),(b["lat"],b["lon"]))
        limits = {}
        for key,(x,y) in SHIFTS.items():
            here,away = daily(f,a,first,x),daily(f,b,first,y)
            limits[key] = audit_trial(here,away,km,r["opening"][key],[v and v[key] for v in r["trials"]])
        require(all((v is not None)==(h<=limits["forecast"]) for h,v in zip(SETUPS,r["trials"],strict=True)),
                "Different setup coverage")
        moves.append(dict(**r,limits=limits))
    require(len(rows)==2432 and len(moves)==181,"Unexpected opening proposals")
    summary = []
    for scope in ("free","beach_all"):
        for wait in (False,True):
            group = [r for r in moves if r["scope"]==scope and r["wait"]==wait]
            for early,late in TIMES:
                for key in ("calmer","windier","split"):
                    row,_ = counts(group,key,early,late)
                    summary.append(dict(scope=scope,first_day=1+wait,**row))
    return moves,summary


def station_limits(here,away):
    """Forecast only. Keep all origin hours and discard destination hours before setup."""
    slots = {(d,h) for d in range(1,6) for h in lh.HOURS}
    require(set(here)==set(away)==slots and lh.LIMIT==9,"Wrong station calendar")
    require(all(isfinite(v) and v>=0 for p in (here,away) for v in p.values()),"Invalid speed")
    def count(points,delta,setup):
        return sum(max(0,v+delta)<=9 for (d,h),v in points.items() if d>1 or h>=setup)
    return {key:max((h for h in SETUPS if count(away,y,h)-count(here,x,9)>=5),default=None)
            for key,(x,y) in SHIFTS.items()}


def station_calls(rows,cases,issue):
    points = defaultdict(dict)
    for r in rows:
        require(r["init"] in two.TEST and not {"y","passed","n","mean"}.intersection(r),
                "Unexpected outcomes or date")
        group = points[r["init"],r["station"]]
        slot = r["day"],r["hour"]
        require(slot not in group,"Duplicate station slot")
        group[slot] = r["speed"]
    require(len(rows)==1200 and len(cases)==40,"Original study size changed")
    starts = []
    for c in cases:
        w,a,b = c["init"],c["origin"],c["target"]
        limits = station_limits(points[w,a],points[w,b])
        require(((limits["forecast"] or 0)>=12)==(c[issue]["prob"]["raw"]>=5),"Noon forecast changed")
        starts.append(dict(index=w,origin=a,target=b,limits=limits))
    return starts


def staying(selected,hours,late,starts):
    """Compare staying with driving on the delayed schedule. Every repeated mark has one value."""
    blocks = {(r["init"],r["station"],r["day"],r["hour"]):(r["passed"],6-r["n"]) for r in hours}
    require(len(blocks)==len(hours) and all(0<=n<=n+m<=6 for n,m in blocks.values()),"Bad reports")
    avoided = Counter()
    category = Counter()
    for trip in selected:
        coeffs = {}
        for d in range(1,6):
            for h in lh.HOURS:
                coeffs[trip["index"],trip["origin"],d,h] = -1
                if d>1 or h>=late:
                    coeffs[trip["index"],trip["target"],d,h] = 1
        low,high = wm.bounds(coeffs,blocks)
        category["loss" if high<0 else "gain" if low>=30 else "small" if low>=0 and high<30
                 else "uncertain"] += 1
        avoided.subtract(coeffs)
    lo,hi = wm.bounds(avoided,blocks)
    return dict(**{k:category[k] for k in ("loss","gain","small","uncertain")},
                stay_low=lo/(6*starts),stay_high=hi/(6*starts))


def station():
    with closing(sqlite3.connect((study.collect.HOME/"wind.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        monday,tuesday,cases,meta = study.prepare(db)
    require(two.digest([monday,tuesday,cases])==study.FROZEN,"Forecasts changed")
    selections = {k:station_calls(rows,cases,k) for k,rows in (("monday",monday),("tuesday",tuesday))}
    frozen = two.digest(selections)
    hours = study.matched_hours(monday,tuesday,meta)
    old = original(study.ROOT,DRIVES)
    require(old["updated_digest"]==study.FROZEN and two.digest(hours)==two.digest(old["hours"])
            and two.digest(cases)==two.digest(old["cases"]),"Observation panel changed")
    summary = []
    for issue,group in selections.items():
        for early,late in TIMES:
            for key in ("calmer","windier","split"):
                row,combined = counts(group,key,early,late)
                summary.append(dict(issue=issue,**row,**staying(combined,hours,late,len(group))))
    require(two.digest(selections)==frozen,"Decisions changed during scoring")
    return json.loads(json.dumps(selections,default=two.encode)),summary


def run():
    import numpy
    require(digest((HERE/"setup_wind_design.md").read_text(encoding="utf8").encode())==DESIGN,"Changed design")
    calls,stations = station()
    moves,camps = campsite()
    files = ("setup_wind.py","setup_wind.js","planner.js","wind.js","gain_hours.py","repeat_study.py",
             "offer_study.py","drive_update.py","week_match.py","local_hours.py","paired_errors.py")
    return dict(design=DESIGN,drives=DRIVES,archive=ATLAS,calls=calls,moves=moves,stations=stations,atlas=camps,
                python=platform.python_version(),numpy=numpy.__version__,
                node=subprocess.check_output(["node","-v"],text=True).strip(),
                code={k:lh.sha(HERE/k) for k in files})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    report = run()
    outputs = {HERE/"summary"/("setup_wind_"+k+".csv"):table(report[k]) for k in TABLES}
    for path,text in outputs.items():
        if args.verify or args.save and path.exists():
            require(path.read_text(encoding="utf8")==text,"Changed "+path.name)
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        save(ROOT,report)
        for path,text in outputs.items():
            if not path.exists():
                with path.open("x",encoding="utf8",newline="") as out:
                    out.write(text)
    for k in TABLES:
        print(table([r for r in report[k] if (r["early"],r["late"])==TIMES[0]]),end="")


if __name__=="__main__":
    main()
