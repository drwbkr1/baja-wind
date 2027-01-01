"""Compare hourly counts and Daytime averages on the fixed December stay previews."""
import argparse
from collections import Counter
import csv
from datetime import timedelta
import json
from math import isclose, isfinite
import subprocess

import stay_time as prior
from stay_time import HERE, LENGTHS, SUMMARY, archive, digest, require, table

DESIGN = "884a90bf767f562facd368412d8ca39e4153277db0a265b1c9eadbb91b4f8654"
OUTPUT = SUMMARY/"hour_counts.csv"


def measure(home, away):
    """All scores in date and local hour order. Both camps include the first morning."""
    n, extra = divmod(len(home), 8)
    require(not extra and n in LENGTHS and len(away)==len(home), "Incomplete local days")
    for scores in (home,away):
        require(all(isfinite(s) and 0<=s<=100 for s in scores), "Invalid hourly score")
    counts = [[sum(x>=k for x in scores) for scores in (home,away)] for k in (75,80,85)]
    low, usual, high = [b-a for a,b in counts]
    return dict(counts=counts,averages=[sum(s)/len(s) for s in (home,away)],
                gain=usual,noon=usual-sum(x>=80 for x in away[:3]),
                loose=usual>=n>low,strict=usual>=n>high)


def summarize(records):
    totals = []
    for n in LENGTHS:
        for first in (0,1):
            group = [r for r in records if r["days"]==n and (not first or r["first"])]
            types = Counter(r["kind"] for r in group)
            more = [r for r in group if r["kind"]=="stay" and r["gain"]>0]
            shown = [r for r in more if "daytime" in r["misses"]]
            shifts = [r["averages"][1]-r["averages"][0] for r in shown]
            totals.append(dict(days=n,first=first,searches=len(group),watch=types["watch"],
                move=types["move"],stay=types["stay"],positive=len(more),explained=len(shown),
                alone=sum(len(r["misses"])==1 for r in shown),flat_or_lower=sum(x<=0 for x in shifts),
                small=sum(0<x<5 for x in shifts),enough=sum(r["gain"]>=n for r in shown),
                loss75=sum(r["loose"] for r in shown),loss85=sum(r["strict"] for r in shown),
                either=sum(r["loose"] or r["strict"] for r in shown),
                noon=sum(r["noon"]>=n for r in shown),
                dates=len({r["start"] for r in shown}),routes=len({r["route"] for r in shown}),
                cells=len({r["cells"] for r in shown})))
    return totals


def run():
    require(digest((HERE/"hour_counts_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed comparison design")
    baseline = prior.prepare()
    prior.original(baseline)
    source,_ = archive.inputs()
    js = subprocess.check_output(["node","check_hour_counts.js","--replay"],cwd=HERE,
                                 input=json.dumps(source).encode(),timeout=180)
    trials = json.loads(js)
    by_key = {(r["index"],r["origin"],r["days"]):r for r in trials}
    require(len(by_key)==len(trials)==len(baseline)==3840,"Unexpected search coverage")
    sites = {s["id"]:s for s in source["sites"]}
    cache = {}
    records = []
    for r in baseline:
        i,origin,n = r["index"],r["origin"],r["days"]
        js_row = by_key.pop((i,origin,n))
        require(js_row["kind"]==r["kind"],"Recommendation changed")
        ui = js_row["counts"]
        if r["kind"]!="stay":
            expected = r["ranked"][0]["target"] if r["ranked"] else None
            require(ui is None and js_row["target"]==expected,"Changed decision or misplaced explanation")
            records.append(r)
            continue
        lead = r["ranked"][0]
        target = lead["target"]
        require(js_row["target"]==target,"Destination changed")
        def hours(k):
            key = i,k,r["start"]
            if key not in cache:
                cache[key] = [archive.score(source["runs"][i],sites[k],r["start"]+timedelta(days=j),h)
                              for j in range(7) for h in range(9,17)]
            return cache[key][:8*n]
        values = measure(hours(origin),hours(target))
        require(values["gain"]==lead["gains"][0] and values["noon"]==lead["gains"][3],
                "Travel hours changed")
        shown = "daytime" in lead["misses"] and values["gain"]>0
        require((ui is not None)==shown,"Different display population")
        if shown:
            require(ui["counts"]==values["counts"] and ui["hours"]==8*n,"Different hour counts")
            require(all(isclose(x,y,rel_tol=0,abs_tol=1e-10) for x,y in
                        zip(ui["averages"],values["averages"],strict=True)),"Different averages")
            sensitive = 75 if values["loose"] else 85 if values["strict"] else None
            require(ui["sensitive"]==sensitive,"Different sensitivity example")
        records.append(dict(**r,**values,misses=lead["misses"],route=(origin,target),cells=lead["cells"]))
    require(not by_key,"Extra searches")
    result = summarize(records)
    with (SUMMARY/"travel_day.csv").open(encoding="utf8",newline="") as f:
        old = {(int(x["days"]),int(x["first"]),int(x["setup"])):x for x in csv.DictReader(f)
               if x["kind"]=="stay"}
    for row in result:
        n,first = row["days"],row["first"]
        before = old[n,first,9]
        require(row["searches"]==(384 if first else 640) and row["stay"]==int(before["comparisons"])
                and row["positive"]==int(before["positive"]),"Previous totals changed")
        sample = [r for r in records if r["days"]==n and r["kind"]=="stay" and (r["first"] or not first)]
        for hour,key in ((9,"gain"),(12,"noon")):
            require(sum(r[key]>=n for r in sample)==int(old[n,first,hour]["enough"]),"Changed threshold totals")
    return result


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--save",action="store_true")
    group.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    results = run()
    if args.verify or args.save and OUTPUT.exists():
        require(OUTPUT.read_text(encoding="utf8")==table(results),"Counts changed")
    elif args.save:
        with OUTPUT.open("x",encoding="utf8",newline="") as f:
            f.write(table(results))
    print(table(results),end="")
