"""Compare days with uninterrupted hours at home and after first-day travel."""
import argparse
import csv
from datetime import timedelta
import json
from math import isfinite
import subprocess

import stay_time as prior
from stay_time import HERE, LENGTHS, SUMMARY, archive, cards, digest, require, table

DESIGN = "5f5fdd284e25f6a167a19aaee60d320402a8df38428b9d72aed12a3b4d34a0ec"
OUTPUT = SUMMARY/"outing_days.csv"
DURATIONS = (2,3,4)
SETUPS = range(9,18)


def count(days, ready):
    """Test every possible start on each date. Never bridge dates or gaps."""
    require(len(days) in LENGTHS and type(ready) is int and ready in SETUPS, "Invalid period")
    result = [0,0,0]
    split = [0,0,0]
    hours = 0
    for i,scores in enumerate(days):
        require(len(scores)==8 and all(isfinite(s) and 0<=s<=100 for s in scores), "Bad local day")
        good = {h for h,s in enumerate(scores,9) if s>=80 and (i or h>=ready)}
        hours += len(good)
        for k,n in enumerate(DURATIONS):
            if any(good.issuperset(range(h,h+n)) for h in good):
                result[k] += 1
            elif len(good)>=n:
                split[k] += 1
    return dict(hour=ready,days=result,split=split,hours=hours)


def summarize(rows, n, k):
    """One comparison per paired search. The same trip can contribute to multiple scenarios."""
    enough = [(a,b,r) for a,b,r in rows if b["hours"]-a["hours"]>=n]
    delta = [b["days"][k]-a["days"][k] for a,b,_ in enough]
    def missed(a,b):
        def total(x):
            return x["days"][k]+x["split"][k]
        return total(b)>total(a) and b["days"][k]<=a["days"][k]
    return dict(pairs=len(rows),enough=len(enough),
                more=sum(x>0 for x in delta),same=delta.count(0),fewer=sum(x<0 for x in delta),
                split_stay=sum(a["split"][k]>0 for a,_,_ in enough),
                split_move=sum(b["split"][k]>0 for _,b,_ in enough),
                lost_edge=sum(missed(a,b) for a,b,_ in enough),
                dates=len({r["start"] for _,_,r in enough}),
                routes=len({(r["origin"],r["ranked"][0]["target"]) for _,_,r in enough}),
                cells=len({r["ranked"][0]["cells"] for _,_,r in enough}))


def run():
    require(digest((HERE/"outing_days_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed outing design")
    baseline = prior.prepare()
    prior.original(baseline)
    source,_ = archive.inputs()
    raw = subprocess.check_output(["node","check_outing_days.js","--replay"],cwd=HERE,
                                  input=json.dumps(source).encode(),timeout=180)
    rows = json.loads(raw)
    actual = {(r["index"],r["origin"],r["days"]):r for r in rows}
    require(len(actual)==len(rows)==len(baseline)==3840,"Repeated or missing search")
    sites = {s["id"]:s for s in source["sites"]}
    cache = {}
    matched = []
    for r in baseline:
        i,a,n = r["index"],r["origin"],r["days"]
        js = actual.pop((i,a,n))
        require(js["kind"]==r["kind"],"Decision changed")
        if r["kind"]=="watch":
            require(js["view"] is None and js["target"] is None,"Unexpected drive")
            continue
        best = r["ranked"][0]
        b = best["target"]
        require(js["target"]==b,"Alternative changed")
        start = r["start"]
        def scores(key):
            if (i,key,start) not in cache:
                run = source["runs"][i]
                require((archive.stamp(run["fetched"])-archive.offset(sites[key])).date()+
                        timedelta(days=1)==start,"Local start changed")
                cache[i,key,start] = [[archive.score(run,sites[key],start+timedelta(days=j),h)
                                       for h in range(9,17)] for j in range(7)]
            return cache[i,key,start][:n]
        home,away = scores(a),scores(b)
        stay = count(home,9)
        move = [count(away,h) for h in SETUPS]
        label = f"{cards.MONTH[start.month-1]} {start.day}, {start.year}"
        require(js["view"]==dict(date=label,length=n,stay=stay,move=move),"Different outing days")
        require([v["hours"]-stay["hours"] for v in move]==best["gains"],"Changed travel hours")
        matched.append((stay,move,r))
    require(not actual,"Extra preview")
    with (SUMMARY/"travel_day.csv").open(encoding="utf8",newline="") as f:
        reference = list(csv.DictReader(f))
    output = []
    for old in reference:
        n,first,h = (int(old[k]) for k in ("days","first","setup"))
        sample = [(a,b[h-9],r) for a,b,r in matched if r["days"]==n and r["kind"]==old["kind"]
                  and (not first or r["first"])]
        for k,duration in enumerate(DURATIONS):
            counts = summarize(sample,n,k)
            require(counts["pairs"]==int(old["comparisons"]) and
                    counts["enough"]==int(old["enough"]),"Different travel sample")
            output.append(dict(days=n,first=first,kind=old["kind"],setup=h,duration=duration,**counts))
    require(len({tuple(row[k] for k in ("days","first","kind","setup","duration"))
                 for row in output})==len(output)==648,"Incomplete scenarios")
    return output


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    results = run()
    if args.verify or args.save and OUTPUT.exists():
        require(OUTPUT.read_text(encoding="utf8")==table(results),"Outing counts changed")
    elif args.save:
        with OUTPUT.open("x",encoding="utf8",newline="") as f:
            f.write(table(results))
    print(table([r for r in results if r["days"]==5 and r["setup"]==12]),end="")
