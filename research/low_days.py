"""Do five-day leaders have a date with no hours at 80? Private, offline replay."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
import json
from math import floor
import subprocess

from atlas_map import encode
from beach_change import eligible
from collect import require
from evaluate import distance
from outlook import digest
from paired_errors import table
from pick_distance import cards
from repeat_study import HERE, HOUR, days, offset, stamp
from stability import save
import stay

DESIGN = "f2e6fd26b3c647accc92eec5a08a99d61317deb80f9907977549465d66dd1086"
FROZEN = "cb1bd41cee7ef5ebf4b67c1b6156362f8f07878743cde190afb1b8b9f9740b52"
ROOT = stay.sites.DATA/"experiments"/"low-days-v1"
SCOPES = ("beach","all")
DAY = timedelta(days=1)


def point(grid):
    return grid["lat"],grid["lon"]


def samples(run,k,start):
    g = run["data"][k]
    lead = (start-stamp(run["init"]))//HOUR
    require(0<=lead<=run["hours"]-8 and stamp(run["init"])+lead*HOUR==start,"Wrong target time")
    triples = [(g["speed"][j],g["gust"][j],g["direction"][j]) for j in range(lead,lead+8)]
    scores = [100-min(75,5*max(0,u/1.609344-5))-min(25,max(0,v/1.609344-15)) for u,v,_ in triples]
    return dict(values=triples,maximum=max(scores),peak=lead+max(range(8),key=lambda j:triples[j][1]))


def leaders(source):
    pool = {s["id"]:s for s in source["sites"] if eligible(s)}
    require(len(pool)==32,"Study roster changed")
    xy = {k:(s["lat"],s["lon"]) for k,s in pool.items()}
    nearby = {a:{b:s for b,s in pool.items() if distance(xy[a],xy[b])<=100} for a in pool}
    cases = []
    for i,run in enumerate(source["runs"]):
        if not run:
            continue
        first_dates = {(stamp(run["fetched"])-offset(s)).date()+DAY for s in pool.values()}
        require(len(first_dates)==1,"Mixed local dates")
        first = first_dates.pop()
        cells = {k:point(run["data"][k]) for k in pool}
        scores = {k:days(run,s,first) for k,s in pool.items()}
        require(all(scores.values()),"Incomplete dates")
        for origin,rows in nearby.items():
            for scope in SCOPES:
                picks = cards(rows,scores,cells,scope)
                result = dict(i=i,origin=origin,scope=scope,first=None,score=None,low=[])
                if picks:
                    k = picks[0]
                    start = datetime.combine(first,datetime.min.time())+offset(pool[k])+9*HOUR
                    records = [samples(run,k,start+j*DAY) for j in range(5)]
                    low = [[j+1,d["peak"]] for j,d in enumerate(records) if d["maximum"]<80]
                    require([j+1 for j,d in enumerate(scores[k]) if not d[2]]==[n for n,_ in low],"Day mismatch")
                    mean = sum(d[0] for d in scores[k])/5
                    result.update(first=k,cell=cells[k],start=start.isoformat(),mean=mean,
                                  score=floor(mean+.5),low=low)
                cases.append(result)
    app = json.loads(subprocess.check_output(["node",str(HERE/"check_low_days.js"),"--replay"],input=encode(source)))
    fields = ("i","origin","scope","first","score","low")
    require([{k:r[k] for k in fields} for r in cases]==app,"Rank, note or gust sample differs from atlas")
    return cases


def totals(cases,scope):
    rows = [r for r in cases if r["scope"]==scope]
    picks = [r for r in rows if r["first"] is not None]
    marked = [r for r in picks if r["low"]]
    return dict(scope=scope,searches=len(rows),empty=len(rows)-len(picks),leaders=len(picks),
                flagged=len(marked),multiple=sum(len(r["low"])>1 for r in marked),
                first_later=sum(r["low"][0][0]>1 for r in marked),
                display80=sum(r["score"]>=80 for r in picks),display80_flag=sum(r["score"]>=80 for r in marked),
                raw80_flag=sum(r["mean"]>=80 for r in marked),issues=len({r["i"] for r in marked}),
                points=len({r["cell"] for r in marked}))


def next_status(runs,i,start):
    if i+1==len(runs):
        return "outside"
    other = runs[i+1]
    if not other:
        return "missing"
    require(stamp(other["init"])-stamp(runs[i]["init"])==12*HOUR,"Wrong adjacent issue")
    receipt = stamp(other["fetched"])
    if receipt<=stamp(runs[i]["fetched"]):
        return "disordered"
    return "late" if receipt>=start else "timely"


def follow(runs,cases,scope):
    found = {}
    for r in cases:
        if r["scope"]!=scope or not r["first"]:
            continue
        i,k = r["i"],r["first"]
        for j in range(5):
            start = datetime.fromisoformat(r["start"])+j*DAY
            before = samples(runs[i],k,start)
            status = next_status(runs,i,start)
            later = None
            if status=="timely":
                if point(runs[i+1]["data"][k])!=r["cell"]:
                    status = "changed"
                else:
                    later = samples(runs[i+1],k,start)
            key = i,r["cell"],start
            state = dict(i=i,cell=r["cell"],start=start.isoformat(),maximum=before["maximum"],
                         status=status,next_max=later["maximum"] if later else None)
            entry = (state,before["values"],later and later["values"])
            require(found.setdefault(key,entry)==entry,"Conflicting duplicate point-day")
    return [row for row,_,_ in found.values()]


def outcomes(scope,group,rows):
    selected = [r for r in rows if {"flag":r["maximum"]<80,"below75":r["maximum"]<75,
                                    "near":75<=r["maximum"]<80,"clear":r["maximum"]>=80}[group]]
    reasons = Counter(r["status"] for r in selected)
    matched = [r for r in selected if r["status"]=="timely"]
    return dict(scope=scope,initial=group,distinct=len(selected),
                **{key:reasons[key] for key in ("outside","missing","late","disordered","changed","timely")},
                next_flag=sum(r["next_max"]<80 for r in matched),
                issues=len({r["i"] for r in matched}),points=len({r["cell"] for r in matched}))


def initial():
    require(digest((HERE/"low_days_design.md").read_text(encoding="utf8").encode())==DESIGN,"Design changed")
    source,manifest = stay.inputs()
    cases = leaders(source)
    return source,manifest,cases


def run():
    source,manifest,cases = initial()
    require(digest(encode(cases))==FROZEN,"Original search choices changed")
    first = [totals(cases,scope) for scope in SCOPES]
    unique = {s:follow(source["runs"],cases,s) for s in SCOPES}
    later = [outcomes(s,g,unique[s]) for s in SCOPES for g in ("flag","below75","near","clear")]
    files = {k:digest((HERE/k).read_bytes()) for k in
             ("low_days.py","check_low_days.js","stay.py","pick_distance.py","repeat_study.py","wind.js","planner.js")}
    return dict(design=DESIGN,original=FROZEN,files=files,manifest=manifest,
                receipts=[r and (r["init"],r["fetched"]) for r in source["runs"]],
                cases=cases,distinct=unique,first=first,later=later)


def artifacts(record):
    return {"low_days.csv":table(record["first"]),"low_days_follow.csv":table(record["later"])}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--verify",action="store_true")
    p.add_argument("--save",action="store_true",help="Write a private case record")
    args = p.parse_args()
    report = run()
    for name,data in artifacts(report).items():
        if args.verify:
            require((HERE/"summary"/name).read_text(encoding="utf8")==data,"Changed table "+name)
        print(data,end="")
    if args.save:
        ROOT.mkdir(parents=True,exist_ok=True)
        save(ROOT,report)


if __name__=="__main__":
    main()
