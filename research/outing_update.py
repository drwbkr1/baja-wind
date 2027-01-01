"""Compare the same destination outing starts across timely December IFS updates."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timedelta
import json
from math import isfinite
import subprocess

import outing_days
import stay_time as prior
from drive_retention import cells, timing
from stay_time import HERE, SUMMARY, archive, cards, digest, require, table

DESIGN = "2db9e5a2df33759d700ee380039da4563159b5210053b92a379c64ad76405096"
OUTPUT = SUMMARY/"outing_update.csv"
RECEIPTS = ("missing","late","end","grid","warning","full","morning")
CATEGORIES = ("kept","later","shift","lost","added","none")


def valid_day(day):
    return len(day)==24 and all(isfinite(v) and 0<=v<=100 for v in day)


def warning(before,after):
    """A saved noon arrival is monitored from noon through the last 4 PM slot."""
    require(len(before)==len(after)==5 and all(valid_day(d) for d in before+after),
            "Need five complete score days")
    severe = False
    for i,(old,new) in enumerate(zip(before,after,strict=True)):
        begin = 0 if i else 12
        for h in range(begin,17 if i==4 else 24):
            drop = old[h]-new[h]>=30 and new[h]<40
            if drop and severe:
                return True
            severe = drop
        left,right = (day[max(begin,9):17] for day in (old,new))
        a,b = sum(left)/len(left),sum(right)/len(right)
        if a-b>=20 and b<60:
            return True
    return False


def compare(old,new,first,duration):
    require(type(first) is int and 9<=first<=17 and type(duration) is int
            and duration in (2,3,4) and valid_day(old) and valid_day(new),
            "Invalid comparison")
    def starts(day):
        return [h for h in range(first,18-duration) if min(day[h:h+duration])>=80]
    a,b = starts(old),starts(new)
    common = sorted(set(a)&set(b))
    if a and b:
        state = "kept" if a[0] in b else "later" if common else "shift"
    else:
        state = "lost" if a else "added" if b else "none"
    return {"from":first,"saved":a,"latest":b,"shared":common,"state":state}


def sample(baseline):
    original = [r for r in baseline if r["days"]==5]
    moves = []
    seen = set()
    for r in sorted(original,key=lambda r:(r["index"],r["origin"])):
        if r["kind"]!="move":
            continue
        best = r["ranked"][0]
        require(best["gains"][3]>=5 and not best["misses"],"Unexpected noon decision")
        key = best["cells"],r["start"]
        moves.append(dict(index=r["index"],origin=r["origin"],target=best["target"],start=r["start"],
                          cells=best["cells"],first=r["first"],distinct=key not in seen))
        seen.add(key)
    require(len(original)==640 and len(moves)==33 and sum(r["first"] for r in moves)==21,
            "Changed first-issue selection")
    return moves


def check_original(rows,sites,runs):
    """Recreate every five-day move row at noon before reading the next issue."""
    with (SUMMARY/"outing_days.csv").open(encoding="utf8",newline="") as f:
        history = [r for r in csv.DictReader(f) if (r["kind"],r["setup"],r["days"])==("move","12","5")]
    require({(r["first"],r["duration"]) for r in history}==
            {(f,n) for f in ("0","1") for n in ("2","3","4")} and len(history)==6,
            "Incomplete original comparisons")
    opening = []
    for r in rows:
        def count(key,hour):
            wind = runs[r["index"]]
            return outing_days.count([[archive.score(wind,sites[r[key]],r["start"]+timedelta(days=i),h)
                                       for h in range(9,17)] for i in range(5)],hour)
        opening.append((count("origin",9),count("target",12),dict(**r,ranked=[r])))
    for ref in history:
        group = [x for x in opening if ref["first"]=="0" or x[2]["first"]]
        counts = outing_days.summarize(group,5,int(ref["duration"])-2)
        require(all(str(v)==ref[k] for k,v in counts.items()),"Opening comparison changed")


def update(r,sites,runs):
    i = r["index"]
    if i+1==len(runs):
        return dict(state="end")
    a,b = runs[i:i+2]
    if not b:
        return dict(state="missing")
    ends = r["origin"],r["target"]
    require(cells(a,ends)==r["cells"],"Different original grid")
    if cells(b,ends)!=r["cells"]:
        return dict(state="grid")
    midnight = datetime.combine(r["start"],datetime.min.time())+min(archive.offset(sites[k]) for k in ends)
    state = timing(archive.stamp(b["fetched"]),midnight)
    if state=="late":
        return dict(state=state)
    dates = [r["start"]+timedelta(days=j) for j in range(5)]
    site = sites[r["target"]]
    def scores(f):
        return [[archive.score(f,site,d,h) for h in range(24)] for d in dates]
    before,after = scores(a),scores(b)
    if warning(before,after):
        return dict(state="warning")
    views = []
    for n in (2,3,4):
        views.append([dict(date=f"{cards.MONTH[d.month-1]} {d.day}, {d.year}",
                           **compare(before[j],after[j],9 if j else 12,n)) for j,d in enumerate(dates)])
    return dict(state=state,views=views)


def summarize(rows,group,n):
    observed = [r for r in rows if r["state"] in ("full","morning")]
    receipts = Counter(r["state"] for r in rows)
    trips = [Counter(d["state"] for d in r["views"][n-2]) for r in observed]
    days = sum(trips,Counter())
    require(sum(receipts[k] for k in RECEIPTS)==len(rows) and
            sum(days[k] for k in CATEGORIES)==5*len(observed),"Unclassified update")
    def offered(c):
        return c["kept"]+c["later"]+c["shift"]+c["lost"]
    return dict(sample=group,duration=n,moves=len(rows),**{k:receipts[k] for k in RECEIPTS},
                usable=len(observed),issues=len({r["index"] for r in observed}),
                dates=len({r["start"] for r in observed}),targets=len({r["target"] for r in observed}),
                routes=len({(r["origin"],r["target"]) for r in observed}),cells=len({r["cells"] for r in observed}),
                original=offered(days),latest=offered(days)-days["lost"]+days["added"],
                common=days["kept"]+days["later"],**{k:days[k] for k in CATEGORIES},
                trips_offered=sum(offered(c)>0 for c in trips),
                all_shared=sum(offered(c)>0 and c["lost"]+c["shift"]==0 for c in trips),
                hidden=sum(c["added"]==c["lost"] and c["lost"]+c["shift"]>0 for c in trips))


def run():
    require(digest((HERE/"outing_update_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed update design")
    baseline = prior.prepare()
    prior.original(baseline)
    rows = sample(baseline)
    source,_ = archive.inputs()
    sites = {s["id"]:s for s in source["sites"]}
    check_original(rows,sites,source["runs"])
    raw = subprocess.check_output(["node","check_outing_update.js","--replay"],cwd=HERE,
                                  input=json.dumps(source).encode(),timeout=150)
    trials = json.loads(raw)
    actual = {(r["index"],r["origin"],r["target"]):r for r in trials}
    require(len(rows)==len(actual)==len(trials),"Duplicate or missing move")
    for r in rows:
        r.update(update(r,sites,source["runs"]))
        key = r["index"],r["origin"],r["target"]
        require(actual.pop(key)=={k:r[k] for k in ("index","origin","target","state","views") if k in r},
                "Different update timing or outing starts")
    return [summarize([r for r in rows if kind=="all" or r[kind]],kind,n)
            for kind in ("all","first","distinct") for n in (2,3,4)]


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    results = run()
    if args.verify or args.save and OUTPUT.exists():
        require(OUTPUT.read_text(encoding="utf8")==table(results),"Changed outing updates")
    elif args.save:
        with OUTPUT.open("x",encoding="utf8",newline="") as f:
            f.write(table(results))
    print(table(results),end="")
