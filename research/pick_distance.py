"""Compare the first numbered wind pick with a five-day drive, offline."""
import argparse
from collections import Counter
from datetime import timedelta
import json
from math import floor
import subprocess

from beach_change import eligible
from collect import require
from evaluate import distance
from offer_study import compare
from outlook import digest
from paired_errors import table
from repeat_study import HERE, SLOTS, days, gulf, inputs, offset, stamp
from sites import DATA
from stability import save

PLAN = "ab4b1767e793357ef16fd82c4428e75fbd44568d45d1424ac3174d9eda60f335"
SCOPES = ("all", "free", "beach")
TYPES = ("empty", "home", "fee", "shared", "short", "qualifies")
MONTH = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def free(s):
    return s["fee_status"] in ("free_verified", "free_reported")


def cards(pool, scores, cells, scope):
    """One pin per point. Break ties on the displayed score, before travel."""
    def order(k):
        s = pool[k]
        beach = free(s) and s["shore"] == "beach"
        score = floor(sum(day[0] for day in scores[k])/5+.5)
        return -score, not beach, not free(s), s["precision"] != "site", k
    keys = [k for k,s in pool.items() if scope == "all" or
            (free(s) and (scope == "free" or s["shore"] == "beach"))]
    chosen = {}
    for k in sorted(keys, key=order):
        chosen.setdefault(cells[k], k)
    return list(chosen.values())[:3]


def classify(home, lead, allowed, cells, passing):
    if lead is None:
        return "empty"
    if lead == home:
        return "home"
    if lead not in allowed:
        return "fee"
    if cells[home] == cells[lead]:
        return "shared"
    return "qualifies" if lead in passing else "short"


def decisions(source):
    pool = {s["id"]:s for s in source["sites"] if eligible(s)}
    require(len(pool) == 32, "Unexpected roster")
    xy = {k:(s["lat"],s["lon"]) for k,s in pool.items()}
    radii = {a:{b:distance(xy[a],xy[b]) for b in pool} for a in pool}
    for i,run in enumerate(source["runs"]):
        if not run:
            continue
        dates = {(stamp(run["fetched"])-offset(s)).date()+timedelta(days=1) for s in pool.values()}
        require(len(dates) == 1, "Incompatible local dates in issue "+run["init"])
        first = dates.pop()
        # The atlas uses an English month and an unpadded local date.
        labels = [f"{MONTH[d.month-1]} {d.day}, {d.year}"
                  for d in (first+timedelta(days=n) for n in range(5))]
        cells = {k:(g["lat"],g["lon"]) for k,g in run["data"].items()}
        scores = {k:days(run,s,first) for k,s in pool.items()}
        require(all(scores.values()), "Incomplete stay")
        for scope in SCOPES:
            wide = cards(pool,scores,cells,scope)
            for a,km in radii.items():
                close = {k:s for k,s in pool.items() if km[k] <= 100}
                local = cards(close,scores,cells,scope)
                lead = local[0] if local else None
                allowed = {k for k,s in close.items() if free(s) and
                           (scope != "beach" or s["shore"] == "beach")}
                tests = {k:compare(scores[a],scores[k],km[k]) for k in allowed if cells[k] != cells[a]}
                passing = sorted(k for k,v in tests.items() if v["wind"])
                target = min(passing,key=lambda k:(-tests[k]["rank"],km[k],k),default=a)
                kind = "move" if passing else "stay" if tests else "watch"
                case = dict(index=i,origin=a,scope=scope,wide=wide,local=local,kind=kind,
                            target=target,dates=labels,passing=passing,
                            noon=lead in passing and tests[lead]["noon"])
                if lead:
                    gain = sum(len(y[2])-len(x[2]) for x,y in zip(scores[a],scores[lead],strict=True))
                    lost = 0 if lead == a else sum(h < 12 for h in scores[lead][0][2])
                    case.update(gain=gain,afterSetup=gain-lost)
                yield case, dict(group=classify(a,lead,allowed,cells,passing),
                                 far=bool(wide and km[wide[0]]>100),
                                 all_far=bool(wide and all(km[k]>100 for k in wide)))


def reconcile(source, rows):
    actual = {(r["index"],r["scope"],r["origin"]):r for r in rows}
    require(len(actual) == len(rows), "Duplicated decision")
    result = []
    for expected, extra in decisions(source):
        key = expected["index"],expected["scope"],expected["origin"]
        row = actual.pop(key,None)
        require(row is not None, "Decision missing")
        require(row == expected, "Check issue "+str(key[0])+" fields "+
                str([k for k in expected if row.get(k) != expected[k]]))
        result.append(dict(row,**extra))
    require(not actual, "Unexpected decision")
    return result


def tally(rows):
    c = Counter(dict.fromkeys(("starts far all_far "+' '.join(TYPES)+
        " fewer fewer_noon qualifies_noon watch stay move named").split(),0))
    routes = set()
    for r in rows:
        c["starts"] += 1
        for key in ("far","all_far"):
            c[key] += r[key]
        c[r["group"]] += 1
        c[r["kind"]] += 1
        c["qualifies_noon"] += r["noon"]
        c["fewer"] += r.get("gain",0) < 0
        c["fewer_noon"] += r.get("afterSetup",0) < 0
        if r["kind"] == "move":
            routes.add((r["origin"],r["target"]))
            c["named"] += r["local"][:1] == [r["target"]]
    require(c["starts"] == sum(c[k] for k in TYPES) == c["stay"]+c["watch"]+c["move"]
            and c["named"] <= c["qualifies"] <= c["move"]
            and c["qualifies_noon"] <= c["qualifies"] and c["fewer"] <= c["fewer_noon"]
            and c["all_far"] <= c["far"] <= c["starts"], "Unbalanced choices")
    return dict(c,drives=len(routes))


def run():
    require(digest((HERE/"pick_distance_design.md").read_text(encoding="utf8").encode()) == PLAN,
            "Check the comparison design")
    source, manifest = inputs()
    proc = subprocess.run(["node","check_pick_distance.js","--replay"],cwd=HERE,
                          input=json.dumps(source).encode(),stdout=subprocess.PIPE,check=True,timeout=90)
    cases = reconcile(source,json.loads(proc.stdout))
    runs = source["runs"]
    groups = [("all",cases)] + [(r["init"],[x for x in cases if x["index"] == i])
                               for i,r in enumerate(runs) if r]
    summary = [dict(issue=issue,scope=scope,**tally(r for r in group if r["scope"] == scope))
               for issue,group in groups for scope in SCOPES]
    return dict(plan=PLAN,roster=gulf.NEW[0],files=manifest,
                slots=[dict(init=t.isoformat()+"Z",fetched=r and r["fetched"])
                       for t,r in zip(SLOTS,runs,strict=True)],summary=summary,cases=cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    parser.add_argument("--csv",action="store_true")
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    report = run()
    rows = report["summary"]
    if args.verify:
        require((HERE/"summary/pick_distance.csv").read_text(encoding="utf8") == table(rows),
                "Counts changed")
    if args.save:
        folder = DATA/"experiments"/"pick-distance-v1"
        folder.mkdir(exist_ok=True,parents=True)
        save(folder,report)
    if not args.csv:
        print(len(report["files"]),"issues of",len(report["slots"]),len(report["cases"]),"matched searches")
    print(table(rows if args.csv else rows[:3]),end="")
