"""Replay hypothetical parking exclusions against frozen campsite forecasts only."""
import argparse
from datetime import datetime, timedelta
from functools import lru_cache
import json
from math import isclose
import subprocess

from atlas_map import encode
from beach_change import eligible
from collect import require
from evaluate import distance
from offer_study import compare
from outlook import digest
from paired_errors import table
import repeat_study as repeat
import shore_pair
import sites
from stability import save

HERE = repeat.HERE
PLAN = "7ddb8dba3d349f3cb9f92078b12cb27800e932b25a25bad94b9ef299e6561291"
PAIR = "a8ef099172f165a40924fa5945df68cd84a73fc3d6bd97862ac10041cba1cbf5"
SCOPES = ("beach", "free", "beach_all")


def screens(roster, pairs):
    out = dict(area=[], both=[], either=[])
    require({s["id"] for s in roster} == set(pairs), "Pair coverage")
    for s in roster:
        k = s["id"]
        entry = pairs[k]
        require(entry["pin"] == [s["lat"], s["lon"]], "Changed pin")
        if not eligible(s):
            continue
        sides = entry["globalLand"], entry["localLand"]
        if not all(sides):
            out["either"].append(k)
            if s["precision"] == "area":
                out["area"].append(k)
        if not any(sides):
            out["both"].append(k)
    return out


def inputs():
    require(digest((HERE/"parking_design.md").read_text(encoding="utf8").encode()) == PLAN, "Design")
    source, manifest = repeat.inputs()
    doc = json.loads((sites.ROOT/shore_pair.FILE).read_bytes())
    require(doc["sha256"] == digest(encode(doc["data"])) == PAIR, "Changed shoreline pair")
    exclusions = screens(source["sites"], shore_pair.validate(doc["data"]))
    require([len(exclusions[k]) for k in ("area", "both", "either")] == [3, 1, 5], "Screen membership")
    return dict(sites=source["sites"], runs=source["runs"], screens=exclusions), manifest


def check(rows, source):
    """Regenerate every local date, drive, ranking and veto without browser scores."""
    pool = {s["id"]: s for s in source["sites"] if eligible(s)}
    free = {k for k,s in pool.items() if s["fee_status"] in ("free_reported", "free_verified")}
    coast = {k for k,s in pool.items() if s["shore"] == "beach"}
    groups = dict(free=free, beach=coast & free, beach_all=coast)
    runs = source["runs"]
    exclusions = source["screens"]
    starts = [(i,k) for i,f in enumerate(runs) if f for k in pool]
    require(len(starts) == 16*32, "Check starts")
    expected = {(i,k,g,x) for i,k in starts for g in SCOPES for x in exclusions}
    coords = {k:(s["lat"], s["lon"]) for k,s in pool.items()}

    @lru_cache(None)
    def days(i, k, start):
        return repeat.days(runs[i], pool[k], start)

    def point(i, k):
        item = runs[i]["data"][k]
        return item["lat"], item["lon"]

    @lru_cache(None)
    def candidates(i, a, group):
        receipt = repeat.stamp(runs[i]["fetched"])
        start = (receipt-repeat.offset(pool[a])).date()+timedelta(days=1)
        dates = [start+timedelta(days=j) for j in range(5)]
        options = {}
        for b in groups[group]:
            km = distance(coords[a], coords[b])
            if km<=100 and point(i,a)!=point(i,b) and days(i,b,start):
                options[b] = compare(days(i,a,start), days(i,b,start), km)
        order = sorted(options, key=lambda k:(not options[k]["wind"], -options[k]["rank"],
                                             k not in free, options[k]["km"], k))
        return dates, options, order

    for r in rows:
        index = tuple(r[k] for k in ("index", "origin", "scope", "screen"))
        require(index in expected, "Missing or duplicate key")
        expected.remove(index)
        i, a, group, screen = index
        dates, options, order = candidates(i,a,group)
        require([datetime.strptime(d,"%b %d, %Y").date() for d in r["dates"]]==dates,
                "Different local period")
        passing = [k for k in order if options[k]["wind"]]
        require(passing == r["passing"], "Changed qualifying drives")
        kept = [k for k in order if k not in exclusions[screen]]
        for selection,kind,target,n,h,g in (
                (order,"kind","first","before","hours","gain"),
                (kept,"after","target","remaining","newHours","newGain")):
            best = selection[0] if selection else None
            move = best and options[best]["wind"]
            verdict = "move" if move else "stay" if selection else "watch"
            require((r[kind],r[target],r[n]) == (verdict,best if move else a,len(selection)),
                    "Replay differs from independent ranking")
            if move:
                require(r[h] == options[best]["hours"] and isclose(r[g],options[best]["gain"],abs_tol=1e-8),
                        "Changed comfort")
        if r["after"]=="move":
            require(r["kind"]=="move" and r["noon"]==options[r["target"]]["noon"], "Noon outcome")
        if r["kind"]=="move":
            r["same_cell"] = r["after"]=="move" and point(i,r["first"])==point(i,r["target"])
            r["other_cells"] = len({point(i,k) for k in passing}-{point(i,r["first"])})
    require(not expected, "Incomplete replay")


def counts(rows, closed):
    moves = [r for r in rows if r["kind"]=="move"]
    hits = [r for r in moves if r["first"] in closed]
    backups = [r for r in hits if r["after"]=="move"]
    result = dict(searches=len(rows), moves=len(moves), affected=len(hits),
                  issues=len({r["index"] for r in hits}), origins=len({r["origin"] for r in hits}),
                  destinations=len({r["first"] for r in hits}),
                  drives=len({(r["origin"],r["first"]) for r in hits}),
                  with_other_drive=sum(len(r["passing"])>1 for r in hits),
                  with_other_point=sum(r["other_cells"]>0 for r in hits),
                  replacements=len(backups), shared=sum(r["same_cell"] for r in backups),
                  noon=sum(r["noon"] for r in backups),
                  stay=sum(r["after"]=="stay" for r in hits), watch=sum(r["after"]=="watch" for r in hits))
    require(result["affected"]==result["replacements"]+result["stay"]+result["watch"], "Outcome totals")
    return result


def verify_example(rows, source):
    """Check the reported single case across filters after the exploratory replay."""
    closed = source["screens"]["area"]
    hits = [r for r in rows if r["screen"] == "area" and r["kind"] == "move" and r["first"] in closed]
    require(len(hits) == len(SCOPES) and {r["scope"] for r in hits} == set(SCOPES),
            "Expected one affected move per filter")
    require(len({(r["index"], r["origin"], r["first"], tuple(r["dates"])) for r in hits}) == 1,
            "Not the same move across filters")
    for r in hits:
        require(r["hours"] == 7, "Original hour gain")
        if r["scope"] == "beach_all":
            fees = {s["id"]: s["fee_status"] for s in source["sites"]}
            require(r["after"] == "move" and fees[r["target"]] == "paid" and
                    r["remaining"] == 1 and not r["same_cell"] and r["noon"] and r["newHours"] == 10,
                    "Paid replacement")
        else:
            require(r["after"] == "watch" and not r["remaining"], "Free comparison remained")


def summarize(rows, source):
    for screen,closed in source["screens"].items():
        for scope in SCOPES:
            cases = [r for r in rows if (r["screen"],r["scope"])==(screen,scope)]
            yield dict(screen=screen,scope=scope,issue="all",**counts(cases,closed))
            if (screen,scope)==("area","beach"):
                for i,run in enumerate(source["runs"]):
                    if run:
                        yield dict(screen=screen,scope=scope,issue=run["init"],
                                   **counts([r for r in cases if r["index"]==i],closed))


def run(verify=False):
    source,manifest = inputs()
    result = subprocess.run(["node","parking_study.js"],cwd=HERE,input=json.dumps(source).encode(),
                            stdout=subprocess.PIPE,check=True,timeout=150)
    rows = json.loads(result.stdout)
    check(rows,source)
    if verify:
        verify_example(rows, source)
    return table(list(summarize(rows,source))),dict(design=PLAN,shore=PAIR,roster=repeat.gulf.NEW[0],
                manifest=manifest,screens=source["screens"],rows=rows)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    text,record = run(args.verify)
    if args.verify:
        require((HERE/"summary/parking.csv").read_text(encoding="utf8")==text,"Changed counts")
    if args.save:
        folder = sites.DATA/"experiments/parking-v1"
        folder.mkdir(exist_ok=True,parents=True)
        print("Private evidence",save(folder,record).name)
    print(text,end="")
