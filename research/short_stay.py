"""How sensitive is the same drive to taking fewer days at the destination?"""
import argparse
from collections import Counter
from datetime import timedelta
import json
import subprocess

import drive_retention as prior
from drive_retention import HERE, cards, digest, map_drive, require, table

DESIGN = "a794fbe4048d0b13c99ce60a8cb9196ce41bcf7e1c34ca5fa891c1d6285c85ce"
DAYS = (2,3,4,5)
FAIL = ("already-comfortable","destination","daytime","general","hours","consistency","worse-day","travel")


def recount(home,away,km,first):
    n = len(home)
    require(n in DAYS and n==len(away),"Trip dates differ")
    test = cards.compare(home,away,km)
    fail = cards.first_miss(home,away,test)
    trial = map_drive.comparison(home,away,fail or "alternative")
    require(test["noon"]==trial["passes"][3],"Noon test changed")
    return dict(days=n,gains=trial["gains"],passes=trial["passes"],first=first,
                reason=fail or (None if test["noon"] else "travel"))


def check(source,rows):
    pool = {s["id"]:s for s in source["sites"] if cards.eligible(s)}
    xy = {k:(s["lat"],s["lon"]) for k,s in pool.items()}
    cache = {}
    cases,expected = [],[]
    for r in rows:
        i,a,b = r["index"],*r["pair"]
        run = source["runs"][i]
        dates = [r["start"]+timedelta(days=j) for j in range(5)]
        if i not in cache:
            cache[i] = (dates,{k:cards.scores(run,s,dates) for k,s in pool.items()})
        original,week = cache[i]
        require(original==dates,"A run spans different local calendars")
        cells = {k:(g["lat"],g["lon"]) for k,g in run["data"].items()}
        km = {k:cards.distance(xy[a],point) for k,point in xy.items()}
        require(km[b]==r["km"],"Distance changed")
        trials = []
        for n in DAYS:
            daily = {k:v[:n] for k,v in week.items()}
            _,leader,roles = cards.decision(pool,daily,cells,a,km)
            require(roles[b] in (*map_drive.PASS,*FAIL),"Trip no longer comparable")
            trials.append(recount(daily[a],daily[b],km[b],leader==b))
        require(trials[-1]["passes"][3] and trials[-1]["gains"][3]==r["gain"],"Lost original")
        ids = dict(index=i,origin=a,target=b)
        cases.append(dict(**ids,dates=[f"{cards.MONTH[d.month-1]} {d.day}, {d.year}" for d in dates]))
        expected.append(dict(**ids,tests=trials))
        r["trials"] = trials
    js = subprocess.check_output(["node","check_short_stay.js","--replay"],cwd=HERE,timeout=120,
                                 input=json.dumps(dict(**source,cases=cases)).encode())
    require(json.loads(js)==expected,"Trip outcomes differ from atlas")


def count(rows,j):
    n = DAYS[j]
    sample = [r["trials"][j] for r in rows]
    reasons = Counter(t["reason"] for t in sample)
    passed = sum(t["passes"][3] for t in sample)
    positive = sum(t["gains"][3]>0 for t in sample)
    minimum = sum(t["gains"][3]>=n for t in sample)
    require(passed==reasons[None] and passed<=minimum<=positive<=len(rows) and
            sum(reasons[k] for k in FAIL)+passed==len(rows),"Unbalanced decisions")
    starts = {r["start"] for r in rows}
    rates = []
    for start in starts:
        kept = [r["trials"][j]["passes"][3] for r in rows if r["start"]!=start]
        if kept:
            rates.append(sum(kept)/len(kept))
    leaders = [r["trials"][j] for r in rows if r["trials"][-1]["first"]]
    alive = [t for t in leaders if t["passes"][3]]
    return dict(days=n,n=len(rows),positive=positive,minimum=minimum,passed=passed,
                **{k.replace("-","_"):reasons[k] for k in FAIL},
                original_first=len(leaders),first_still_pass=len(alive),
                replaced=sum(not t["first"] for t in alive),starts=len(starts),
                issues=len({r["index"] for r in rows}),routes=len({r["pair"] for r in rows}),
                cells=len({r["cells"] for r in rows}),
                omit_low=min(rates,default=""),omit_high=max(rates,default=""))


def summarize(rows):
    counts,patterns = [],[]
    for first in (0,1):
        group = [r for r in rows if not first or r["first"]]
        counts.extend(dict(first=first,**count(group,j)) for j in range(len(DAYS)))
        paths = Counter(tuple(int(t["passes"][3]) for t in r["trials"]) for r in group)
        for pattern,number in sorted(paths.items()):
            require(len(pattern)==len(DAYS) and pattern[-1]==1,"Invalid original trip")
            patterns.append(dict(first=first,**dict(zip(("two","three","four","five"),pattern)),n=number))
    return dict(short_stay=counts,short_patterns=patterns)


def run():
    require(digest((HERE/"short_stay_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Comparison design changed")
    source,all_rows = prior.read_cases()
    prior.select(all_rows)
    rows = [r for r in all_rows if r["passed"]]
    check(source,rows)
    return {k:table(values) for k,values in summarize(rows).items()}


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    results = {HERE/"summary"/(k+".csv"):v for k,v in run().items()}
    if args.save:
        require(not any(path.exists() for path in results),"Existing results")
        for path,content in results.items():
            with path.open("x",encoding="utf8",newline="") as f:
                f.write(content)
    for path,content in results.items():
        if args.verify:
            require(path.read_text(encoding="utf8")==content,"Published counts changed")
        print(content,end="")
