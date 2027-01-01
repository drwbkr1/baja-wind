"""Identify missed road endpoints on fixed stays without changing recommendations."""
import argparse
from collections import Counter
import csv
from datetime import timedelta
import json
import subprocess

import card_roads as old
from card_roads import HERE, archive, cards, digest, require, table, weekly
import road_ends as ends

DESIGN = "45138d3e503256109f5f6312cb620e39f52b8b774355a6d69eaa70b00b318901"
SIDES = ("start","destination","both","other")
RESULTS = ("within","mixed","over","unmatched","incomplete")


def identify(start, destination, fits):
    absent = [p["vertex"]!="near" for p in (start,destination)]
    side = ("both" if all(absent) else "start" if absent[0] else "destination" if absent[1] else "other")
    if side=="other":
        return side,"incomplete"
    if "outside" in (start["vertex"],destination["vertex"]):
        require(fits==[None,None],"Wider estimates require both pins")
        return side,"unmatched"
    state = "incomplete" if None in fits else "within" if all(fits) else "mixed" if any(fits) else "over"
    return side,state


def noon_pass(f,here,away,n):
    dates = []
    for site in (here,away):
        today = (archive.stamp(f["fetched"])-archive.offset(site)).date()
        days = [today+timedelta(days=i) for i in range(1,n+1)]
        dates.append(cards.scores(f,site,days))
    stay,move = dates
    hours = sum(len(a[2])-len(h[2]) for h,a in zip(stay,move,strict=True))
    require(hours>=n,"Not a qualifying wind move")
    return hours-sum(h<12 for h in move[0][2])>=n


def verify(source,response):
    matched = old.reconcile(source,response["rows"])
    cases = {(r["index"],r["days"],r["origin"]):r for r in response["details"]}
    require(len(cases)==len(response["details"]),"Duplicate endpoint result")
    pool = {s["id"]:s for s in source["sites"]}
    pins = source["layers"]["roadEnds"]
    data = []
    for row in matched:
        if row["kind"]!="move":
            continue
        a,b = row["origin"],row["target"]
        drive = row["drives"][b]
        if drive["road"]!="missing":
            continue
        i,n = row["index"],row["days"]
        fits = drive["fits"][2:]
        side,outcome = identify(pins[a],pins[b],fits)
        noon = noon_pass(source["runs"][i],pool[a],pool[b],n)
        trials = [None if value is None else value and noon for value in fits]
        expected = dict(index=i,days=n,origin=a,target=b,side=side,outcome=outcome,noon=noon,trials=trials)
        require(cases.pop((i,n,a),None)==expected,"Check endpoint or noon result for issue "+str(i))
        data.append(expected)
    require(not cases,"Extra endpoints")
    with (HERE/"summary/card_roads.csv").open(encoding="utf8",newline="") as file:
        prior = list(csv.DictReader(file))
    for n in old.DAYS:
        rows = [r for r in matched if r["days"]==n]
        for view in old.VIEWS:
            original, = [r for r in prior if r["days"]==str(n) and r["view"]==view]
            counts,_ = old.tally(rows,view)
            require(all(int(original[k])==v for k,v in counts.items()),"Earlier counts changed")
    return matched,data


def tally(starts,cases,pins,areas):
    counts = Counter(dict.fromkeys([*SIDES,*RESULTS,"noon","noon_both","noon_one"],0))
    uses = Counter()
    missed_from,missed_to = set(),set()
    for row in cases:
        counts[row["side"]] += 1
        counts[row["outcome"]] += 1
        counts["noon"] += row["noon"]
        counts["noon_both"] += row["trials"]==[True,True]
        counts["noon_one"] += row["trials"].count(True)==1 and None not in row["trials"]
        for key,locations in (("origin",missed_from),("target",missed_to)):
            k = row[key]
            if pins[k]["vertex"]!="near":
                uses[k] += 1
                locations.add(k)
    maximum = max(uses.values(),default=0)
    require(len(cases)==sum(counts[s] for s in SIDES)==sum(counts[s] for s in RESULTS) and
            counts["noon_both"]<=counts["within"] and counts["noon_one"]<=counts["mixed"] and
            uses.total()==counts["start"]+counts["destination"]+2*counts["both"],"Unbalanced missed pins")
    return dict(starts=len(starts),moves=sum(r["kind"]=="move" for r in starts),cases=len(cases),
                issues=len({r["index"] for r in cases}),origins=len({r["origin"] for r in cases}),
                destinations=len({r["target"] for r in cases}),
                routes=len({(r["origin"],r["target"]) for r in cases}),**counts,
                missed_starts=len(missed_from),missed_destinations=len(missed_to),
                pins=len(uses),area_pins=len(areas.intersection(uses)),uses=uses.total(),
                area_uses=sum(v for k,v in uses.items() if k in areas),
                line_near=sum(pins[k]["line"]=="near" for k in uses),
                max_cases=maximum,tied_max=sum(v==maximum for v in uses.values()))


def summarize(source,matched,cases):
    pins = source["layers"]["roadEnds"]
    areas = {s["id"] for s in source["sites"] if s["precision"]=="area"}
    pin_summary = []
    for vb in ends.BANDS:
        for lb in ends.BANDS:
            keys = {k for k,p in pins.items() if p["vertex"]==vb and p["line"]==lb}
            pin_summary.append(dict(vertex=vb,line=lb,pins=len(keys),area_pins=len(keys & areas)))
    overall,issues = [],[]
    for n in (2,5,7):
        group = [r for r in matched if r["days"]==n]
        subset = [r for r in cases if r["days"]==n]
        overall.append(dict(days=n,**tally(group,subset,pins,areas)))
        if n!=2:
            continue
        for i,(init,f) in enumerate(zip(archive.ISSUES,source["runs"],strict=True)):
            rows = [r for r in group if r["index"]==i]
            found = [r for r in subset if r["index"]==i]
            require(len(rows)==(32 if f else 0),"Incomplete issue")
            counts = tally(rows,found,pins,areas)
            issues.append(dict(init=init.isoformat()+"Z",available=int(f is not None),
                               **(counts if f else dict.fromkeys(counts,""))))
    return dict(road_ends=overall,road_ends_pins=pin_summary,road_ends_issues=issues)


def replay():
    require(digest((HERE/"road_ends_design.md").read_text(encoding="utf8").encode())==DESIGN,
            "Changed comparison design")
    source,_ = archive.inputs()
    profile = weekly.profile(archive.sites.ROOT)
    require(weekly.roster(source["sites"])==profile["sites"] and
            all(weekly.cells(f)==profile["cells"] for f in source["runs"] if f),"Changed roster or points")
    layers = profile["layers"]
    layers["roadEnds"] = ends.read(archive.sites.ROOT,source["sites"],layers)
    source["layers"] = layers
    result = subprocess.run(["node","check_road_ends.js","--replay"],cwd=HERE,
                            input=json.dumps(source).encode(),stdout=subprocess.PIPE,check=True,timeout=120)
    return source,*verify(source,json.loads(result.stdout))


def run():
    return summarize(*replay())


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    report = run()
    paths = {HERE/"summary"/(k+".csv"):table(rows) for k,rows in report.items()}
    if args.save:
        require(not any(p.exists() for p in paths),"Existing tables")
        for p,text in paths.items():
            with p.open("x",encoding="utf8",newline="") as out:
                out.write(text)
    if args.verify:
        for p,text in paths.items():
            require(p.read_text(encoding="utf8")==text,"Check "+p.name)
    print(table(report["road_ends"]),end="")
