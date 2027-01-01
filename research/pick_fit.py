"""Audit the exact preview destination on three views of the same wind picks."""
import argparse
from collections import Counter
from datetime import timedelta
import json
from math import floor
import subprocess

from collect import require
from evaluate import distance
import gain_hours as archive
from offer_study import compare
from outlook import digest
from paired_errors import table
from pick_distance import MONTH, eligible, free

HERE = archive.HERE
PLAN = "1f280bcbc9c14dc5e4549caa7f02e6296520b603722e297efce8889c2f633b0d"
DAYS = (5, 2, 7)
METRICS = ("daytime", "general")
VIEWS = ("wide", "near", "near_free")
FIRST = "empty home scope radius shared short alternative target".split()
POSITIONS = "one two three peer hidden".split()


def scores(run, site, dates):
    result = []
    for d in dates:
        hourly = [archive.score(run, site, d, h) for h in range(24)]
        day = sum(hourly[9:17])/8
        general = .75*day + .25*sum(hourly[:9]+hourly[17:])/16
        result.append((day, general, [h for h in range(9,17) if hourly[h]>=80]))
    return result


def order(pool, daily, metric):
    column = METRICS.index(metric)

    def key(k):
        s = pool[k]
        value = sum(d[column] for d in daily[k])/len(daily[k])
        return (-floor(value+.5), not (free(s) and s["shore"]=="beach"),
                not free(s), s["precision"]!="site", k)
    return sorted(pool, key=key)


def first_miss(here, away, test):
    n = len(here)
    changes = [b[0]-a[0] for a,b in zip(here,away,strict=True)]
    checks = (
        ("already-comfortable", sum(d[0] for d in here)/n>=80),
        ("destination", sum(d[0] for d in away)/n<60),
        ("daytime", test["gain"]<15+.05*test["km"]),
        ("general", test["general"]<10),
        ("hours", test["hours"]<n),
        ("consistency", sum(v>=10 for v in changes)<=n/2),
        ("worse-day", min(changes)<-10),
    )
    miss = next((name for name,fail in checks if fail), None)
    require(test["wind"] == (miss is None), "Travel tests disagree")
    return miss


def decision(pool, daily, cells, a, km):
    roles, tests = {a:"home"}, {}
    for k,s in pool.items():
        if k == a:
            continue
        if not free(s):
            roles[k] = "scope"
        elif km[k]>100:
            roles[k] = "radius"
        elif cells[a]==cells[k]:
            roles[k] = "shared-grid"
        else:
            tests[k] = compare(daily[a],daily[k],km[k])
            roles[k] = first_miss(daily[a],daily[k],tests[k]) or "alternative"
    passing = [k for k,v in tests.items() if v["wind"]]
    if not passing:
        return ("stay" if tests else "watch"), a, roles
    target = min(passing,key=lambda k:(-tests[k]["rank"],km[k],k))
    roles[target] = "target"
    return "move", target, roles


def view_of(view, ranked, pool, cells, km, roles):
    points = {}
    for k in ranked:
        if view!="wide" and km[k]>100:
            continue
        if view=="near_free" and not free(pool[k]):
            continue
        points.setdefault(cells[k],k)
        if len(points)==3:
            break
    picks = list(points.values())
    return dict(cards=[[k,roles[k]] for k in picks],
                all_far=len(picks)>1 and all(km[k]>100 for k in picks))


def position(cards, target, cells):
    picks = [k for k,_ in cards]
    if target in picks:
        return POSITIONS[picks.index(target)]
    return "peer" if any(cells[k]==cells[target] for k in picks) else "hidden"


def reconcile(source, rows):
    actual = {(r["index"],r["days"],r["origin"],r["metric"]):r for r in rows}
    require(len(rows)==len(actual), "Duplicate search")
    pool = {s["id"]:s for s in source["sites"] if eligible(s)}
    require(len(pool)==32, "Unexpected starts")
    xy = {k:(s["lat"],s["lon"]) for k,s in pool.items()}
    radii = {a:{b:distance(xy[a],xy[b]) for b in pool} for a in pool}
    matched = []
    for i,run in enumerate(source["runs"]):
        if run is None:
            continue
        starts = {(archive.stamp(run["fetched"])-archive.offset(s)).date() for s in pool.values()}
        require(len(starts)==1, "Different local calendars")
        today = starts.pop()
        dates = [today+timedelta(days=h) for h in range(1,8)]
        labels = [f"{MONTH[d.month-1]} {d.day}, {d.year}" for d in dates]
        cells = {k:(g["lat"],g["lon"]) for k,g in run["data"].items()}
        week = {k:scores(run,s,dates) for k,s in pool.items()}
        for n in DAYS:
            daily = {k:days[:n] for k,days in week.items()}
            orders = {m:order(pool,daily,m) for m in METRICS}
            for a,km in radii.items():
                kind,target,roles = decision(pool,daily,cells,a,km)
                for metric,ranked in orders.items():
                    views = {v:view_of(v,ranked,pool,cells,km,roles) for v in VIEWS}
                    expected = dict(index=i,days=n,origin=a,metric=metric,kind=kind,target=target,
                                    dates=labels[:n],views=views)
                    row = actual.pop((i,n,a,metric),None)
                    require(row is not None, "Missing search")
                    require(row==expected, f"Issue {i}, {n} days, {metric}, check "+
                            str([k for k in expected if row.get(k)!=expected[k]]))
                    if kind=="move":
                        for view in views.values():
                            view["position"] = position(view["cards"],target,cells)
                    matched.append(expected)
    require(not actual, "Unexpected search")
    return matched


def tally(rows, view):
    fields = (["searches","all_far","watch","stay","move"]+
              ["first_"+v for v in FIRST]+POSITIONS+["exact","drives","paired","gained","lost"])
    counts = Counter(dict.fromkeys(fields,0))
    drives = set()
    previous = VIEWS[VIEWS.index(view)-1] if view!="wide" else None
    for row in rows:
        counts["searches"] += 1
        counts[row["kind"]] += 1
        item = row["views"][view]
        counts["all_far"] += item["all_far"]
        role = item["cards"][0][1] if item["cards"] else "empty"
        if role=="shared-grid":
            role = "shared"
        counts["first_"+(role if role in FIRST else "short")] += 1
        if row["kind"]!="move":
            continue
        drives.add((row["origin"],row["target"]))
        counts[item["position"]] += 1
        exact = item["position"] in POSITIONS[:3]
        counts["exact"] += exact
        if previous:
            before = row["views"][previous]["position"] in POSITIONS[:3]
            counts["paired"] += 1
            counts["gained"] += exact and not before
            counts["lost"] += before and not exact
    counts["drives"] = len(drives)
    require(counts["searches"]==sum(counts["first_"+v] for v in FIRST)
            ==counts["watch"]+counts["stay"]+counts["move"]
            and counts["move"]==sum(counts[k] for k in POSITIONS)
            and counts["one"]==counts["first_target"]
            and counts["exact"]==sum(counts[k] for k in POSITIONS[:3]), "Unbalanced counts")
    return dict(counts)


def summarize(matched, runs):
    totals, issues = [], []
    for n in DAYS:
        for metric in METRICS:
            group = [r for r in matched if r["days"]==n and r["metric"]==metric]
            count = sum(f is not None for f in runs)
            require(len(group)==count*32, "Missing starts")
            for view in VIEWS:
                result = tally(group,view)
                if view!="wide":
                    require(result["paired"]==result["move"]==totals[-1]["move"]
                            and result["exact"]==totals[-1]["exact"]+result["gained"]-result["lost"],
                            "Unbalanced pairs")
                totals.append(dict(days=n,metric=metric,view=view,issues=count,missing=len(runs)-count,**result))
            if (n,metric)==(5,"daytime"):
                for i,(init,f) in enumerate(zip(archive.ISSUES,runs,strict=True)):
                    subset = [r for r in group if r["index"]==i]
                    require(len(subset)==(32 if f else 0), "Unexpected starts")
                    for view in VIEWS:
                        result = tally(subset,view)
                        issues.append(dict(init=init.isoformat()+"Z",available=int(f is not None),view=view,
                                           **(result if f else dict.fromkeys(result,""))))
    return {"pick_fit":totals,"pick_fit_issues":issues}


def run():
    note = (HERE/"pick_fit_design.md").read_text(encoding="utf8")
    require(digest(note.encode())==PLAN, "Changed design")
    source,_ = archive.inputs()
    proc = subprocess.run(["node","check_pick_fit.js","--replay"],cwd=HERE,
                          input=json.dumps(source).encode(),stdout=subprocess.PIPE,check=True,timeout=120)
    return summarize(reconcile(source,json.loads(proc.stdout)),source["runs"])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    report = run()
    paths = {HERE/"summary"/(k+".csv"):table(rows) for k,rows in report.items()}
    if args.save:
        require(not any(p.exists() for p in paths), "Existing tables")
        for p,text in paths.items():
            with p.open("x",encoding="utf8",newline="") as out:
                out.write(text)
    if args.verify:
        for p,text in paths.items():
            require(p.read_text(encoding="utf8")==text,"Check "+p.name)
    print(table(report["pick_fit"]),end="")
