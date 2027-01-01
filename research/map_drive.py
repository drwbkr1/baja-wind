"""Audit higher nearby cards against the exact selected drive on December forecasts."""
import argparse
from collections import Counter
from datetime import timedelta
import json
from math import floor
import subprocess

import pick_fit as cards
from pick_fit import HERE, archive, digest, require, table

DESIGN = "ebbe375c4b0e3f00ba0e2bd6db93135522ef7d74c472dda5dd4ac7545fc76930"
CODES = ("scope","shared-grid","already-comfortable","destination","daytime","general",
         "hours","consistency","worse-day","target","alternative")
PASS = ("target","alternative")


def comparison(home, away, code):
    n = len(home)
    require(len(away)==n and code in CODES[2:], "Not a comparable card")
    stay = sum(len(d[2]) for d in home)
    gains = [sum(i>0 or h>=hour for i,d in enumerate(away) for h in d[2])-stay
             for hour in range(9,18)]
    passes = [code in PASS and v>=n for v in gains]

    def last(values):
        return max((h for h,ok in enumerate(values,9) if ok),default=None)

    return dict(gains=gains,last=last(v>0 for v in gains),cutoff=last(passes),passes=passes)


def reconcile(source, original, results):
    by_id = {s["id"]:s for s in source["sites"]}
    actual = {(r["index"],r["origin"],r["days"],r["metric"]):r for r in results}
    require(len(actual)==len(results),"Duplicate map search")
    rows = []
    cache = {}
    for row in original:
        i,a,n,metric = (row[k] for k in ("index","origin","days","metric"))
        run = source["runs"][i]
        base = (archive.stamp(run["fetched"])-archive.offset(by_id[a])).date()
        dates = [base+timedelta(days=j+1) for j in range(n)]
        column = cards.METRICS.index(metric)

        def daily(k):
            key = (i,n,k)
            if key not in cache:
                cache[key] = cards.scores(run,by_id[k],dates)
            return cache[key]

        def displayed(k):
            return floor(sum(d[column] for d in daily(k))/n+.5)

        nearby = row["views"]["near"]["cards"]
        higher = []
        for rank,(b,code) in enumerate(nearby,1):
            if displayed(b)<=displayed(a):
                continue
            require(code in CODES,"Unrecognized reason")
            card = dict(rank=rank,id=b,code=code)
            if code not in ("scope","shared-grid"):
                card.update(comparison(daily(a),daily(b),code))
            higher.append(card)
        expected = dict(index=i,origin=a,days=n,metric=metric,kind=row["kind"],count=len(nearby),higher=higher)
        require(actual.pop((i,a,n,metric),None)==expected, f"Issue {i}, {n} days, {metric} mismatch")
        rows.append(dict(**expected,start=dates[0]))
    require(not actual,"Unexpected search")
    return rows


def summarize(rows,n,metric):
    group = [r for r in rows if r["days"]==n and r["metric"]==metric]
    higher = [(r,c) for r in group for c in r["higher"]]
    first = Counter(r["kind"] for r,c in higher if c["rank"]==1)
    reasons = Counter(c["code"] for r,c in higher)
    valid = [c for r,c in higher if "gains" in c]
    require(len(higher)==sum(reasons[k] for k in CODES) and
            len(valid)==len(higher)-reasons["scope"]-reasons["shared-grid"],"Card count mismatch")
    require(first.total()==sum(bool(r["higher"]) for r in group),"A higher first card is missing")
    return dict(days=n,metric=metric,searches=len(group),cards=sum(r["count"] for r in group),
                higher=len(higher),issues=len({r["index"] for r,c in higher}),
                starts=len({r["start"] for r,c in higher}),pairs=len({(r["origin"],c["id"]) for r,c in higher}),
                first_higher=first.total(),first_stay=first["stay"],first_move=first["move"],first_watch=first["watch"],
                **{k.replace("-","_"):reasons[k] for k in CODES},comparable=len(valid),
                noon_gain=sum(c["gains"][3]>0 for c in valid),noon_minimum=sum(c["gains"][3]>=n for c in valid),
                noon_pass=sum(c["passes"][3] for c in valid),
                small_gain=sum(any(0<v<n for v in c["gains"]) for c in valid),
                earlier_cutoff=sum(c["cutoff"] is not None and c["cutoff"]<c["last"] for c in valid))


def run():
    require(digest((HERE/"map_drive_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed map comparison design")
    source,_ = archive.inputs()
    payload = json.dumps(source).encode()

    def replay(name):
        return json.loads(subprocess.check_output(["node",name,"--replay"],cwd=HERE,input=payload,timeout=150))

    original = cards.reconcile(source,replay("check_pick_fit.js"))
    for key,values in cards.summarize(original,source["runs"]).items():
        require((HERE/"summary"/(key+".csv")).read_text(encoding="utf8")==table(values),"Earlier counts changed")
    rows = reconcile(source,original,replay("check_map_drive.js"))
    return table([summarize(rows,n,m) for m in cards.METRICS for n in (5,2,7)])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    report = run()
    path = HERE/"summary/map_drive.csv"
    if args.save:
        with path.open("x",encoding="utf8",newline="") as f:
            f.write(report)
    if args.verify:
        require(path.read_text(encoding="utf8")==report,"Higher card counts changed")
    print(report,end="")
